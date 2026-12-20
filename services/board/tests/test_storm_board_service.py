"""Snapshots, SSE, small endpoints, cluster reader, host actions, results (TC-B-06 to TC-B-15)."""

import asyncio
import json
import logging
import time
import xml.etree.ElementTree as ET
from types import SimpleNamespace as NS

import boto3
import pytest
from fastapi.testclient import TestClient
from load_profile import event, feed
from moto import mock_aws

KEY = "test-host-key"
HOST = {"X-Host-Key": KEY}  # scripts send the host key in a header (D-056)


def run(coro):
    return asyncio.run(coro)


def client_for(mod, board):
    return TestClient(mod.create_app(board), raise_server_exceptions=False)


# ---- snapshot (T-031) ------------------------------------------------------------------------


def test_snapshot_has_every_contract_field(mod, make_board):
    b = make_board()
    snap = b.build_snapshot(time.time())
    expected = {
        "v", "now", "round", "phase", "time_left", "winner", "banner_ms_left", "breach",
        "breach_seconds", "threshold", "p95", "rps", "players", "humans", "heavy_now", "cost",
        "cost_rate", "hpa", "nodes", "pods", "dots", "leaders", "spark", "peak_pods", "k8s",
        "k8s_error", "redis_error", "feed", "joined", "locked", "announce", "awards", "totals",
        "tally", "incidents",
    }  # fmt: skip
    assert set(snap) == expected
    assert snap["phase"] == "lobby" and snap["time_left"] is None and snap["p95"] is None


def test_snapshot_p95_window_and_rps(make_board):
    b = make_board()
    now = 1000.0
    feed(b, now - 12, [900] * 5)  # older than the 10 s window
    feed(b, now - 1, [100, 110, 120, 130, 140, 150, 160, 170, 180, 190])
    snap = b.build_snapshot(now)
    assert snap["p95"] == 190 and snap["rps"] == 5.0  # 10 events in the last 2 s
    assert len(b.events) == 10  # old ones pruned
    assert b.build_snapshot(now + 20)["p95"] is None  # silence is undefined, not zero


def test_snapshot_dots_capped_and_pod_guess_without_kubernetes(make_board):
    b = make_board()
    now = 1000.0
    for i in range(70):
        b.add_event(event(100, pod=f"pod-{i % 3}", heavy=i == 0), now)
    snap = b.build_snapshot(now)
    assert len(snap["dots"]) == 60 and not b.pending_dots  # the rest is dropped on purpose
    assert [p["name"] for p in snap["pods"]] == ["pod-0", "pod-1", "pod-2"]
    assert snap["nodes"] == [{"name": "local", "short": "local", "ready": True}]
    assert snap["heavy_now"] == 1 and snap["k8s"] is False
    later = b.build_snapshot(now + 6)  # pods unseen for 5 s disappear
    assert later["pods"] == []


def test_unknown_event_version_is_ignored(make_board, caplog):
    b = make_board()
    b.add_event(json.dumps({"v": 2, "ms": 1}), 1.0)
    assert not b.events and not b.pending_dots


def test_fr_g_11_peaks_in_snapshot(make_board):
    b = make_board(GRACE_SECONDS=0)
    b.cluster = {"pods": [], "nodes": [], "hpa": None}
    b.game.start_round(1000.0, 1)
    feed(b, 1000.5, [100] * 40)
    b.build_snapshot(1001.0)
    assert b.latest["rps"] == 20.0 and b.game.peak_rps == 20.0


def test_tc_b_14_snapshot_size_with_18_pods_and_60_dots(mod, make_board):
    b = make_board(K8S_MODE="on")
    b.cluster = {
        "pods": [
            {"name": f"storm-api-7d9c-xk{i:03d}", "node": f"agent-i-0a1b2c3d{i % 3}",
             "state": "ready", "reason": None}
            for i in range(18)
        ],
        "nodes": [{"name": f"agent-i-0a1b2c3d{i}", "short": f"i-0a1b2c3d{i}", "ready": True}
                  for i in range(3)],
        "hpa": {"current": 18, "desired": 18, "min": 2, "max": 10, "cpu": 88},
    }  # fmt: skip
    b.leaders = [{"name": f"Player{i}", "color": "#4dabff", "bot": i % 2 == 0, "score": 9999}
                 for i in range(5)]  # fmt: skip
    for i in range(60):
        b.add_event(event(100, pod=f"storm-api-7d9c-xk{i % 18:03d}"), 1000.0)
    b.spark.extend([640] * 60)
    size = len(json.dumps(b.build_snapshot(1000.0)))
    assert size < 8192, size


# ---- SSE (T-031) -----------------------------------------------------------------------------


def test_nfr_pf_03_snapshot_period_is_250_ms(mod):
    assert mod.SNAPSHOT_S == 0.25  # the cadence test below shortens it, so pin it here


def test_tc_b_08_sse_framing_and_cadence(mod, make_board, monkeypatch):
    monkeypatch.setattr(mod, "SNAPSHOT_S", 0.1)  # plenty of slack on a busy machine
    b = make_board()
    queue = asyncio.Queue(maxsize=mod.QUEUE_SIZE)

    async def scenario():
        b.subscribers.add(queue)
        task = asyncio.create_task(mod.snapshot_loop(b))

        async def never():
            return False

        chunks = []
        start = time.monotonic()
        async for chunk in mod.sse_stream(queue, never):
            chunks.append(chunk)
            if time.monotonic() - start >= 1.1:
                break
        task.cancel()
        return chunks

    chunks = run(scenario())
    assert chunks[0] == b"retry: 2000\n\n"
    data = [c for c in chunks if c.startswith(b"data: ")]
    assert len(data) >= 3  # at least 3 snapshots in a little over one second (4/s in production)
    assert all(c.endswith(b"\n\n") for c in data)
    assert json.loads(data[0][6:])["v"] == 1


def test_tc_b_08_keepalive_comment_when_idle(mod):
    async def scenario():
        queue = asyncio.Queue()

        async def never():
            return False

        stream = mod.sse_stream(queue, never, keepalive=0.05)
        return [await anext(stream), await anext(stream)]

    assert run(scenario()) == [b"retry: 2000\n\n", b": keep-alive\n\n"]


def test_tc_b_08_stream_ends_on_disconnect(mod):
    async def scenario():
        queue = asyncio.Queue()

        async def gone():
            return True

        return [c async for c in mod.sse_stream(queue, gone)]

    assert run(scenario()) == [b"retry: 2000\n\n"]


def test_tc_b_15_slow_client_never_blocks_others(mod, make_board):
    b = make_board()
    slow, fast = asyncio.Queue(maxsize=4), asyncio.Queue(maxsize=4)
    b.subscribers.update({slow, fast})
    received = []
    for i in range(50):
        b.publish({"now": i})
        received.append(json.loads(fast.get_nowait()[6:])["now"])  # the fast client drains each
        assert slow.qsize() <= 4
    assert received == list(range(50))
    assert [json.loads(slow.get_nowait()[6:])["now"] for _ in range(4)] == [46, 47, 48, 49]


def test_events_route_headers_first_frame_and_cleanup(mod, make_board):
    b = make_board()
    b.build_snapshot(time.time())  # a snapshot exists: new clients get it at once
    app = mod.create_app(b)
    route = next(r for r in app.routes if getattr(r, "path", "") == "/events")
    calls = {"n": 0}

    async def disconnected():
        calls["n"] += 1
        return calls["n"] > 1  # connected for the first look, gone for the second

    async def scenario():
        request = NS(
            is_disconnected=disconnected,
            headers={"x-host-key": KEY},  # the stream needs the admin (D-056)
            cookies={},
            query_params={},
            client=None,
        )
        response = await route.endpoint(request)
        assert response.media_type == "text/event-stream"
        assert response.headers["x-accel-buffering"] == "no"
        assert response.headers["cache-control"] == "no-cache"
        assert b.subscribers == set()  # nothing registered until the body starts
        chunks = []
        async for chunk in response.body_iterator:
            chunks.append(chunk)
            assert len(b.subscribers) == 1
        return chunks

    chunks = run(scenario())
    assert chunks[0] == b"retry: 2000\n\n" and chunks[1].startswith(b"data: ")
    assert b.subscribers == set()  # removed once the client is gone


def test_json_error_and_ok_responses_are_not_cached(mod, make_board):
    with client_for(mod, make_board()) as c:
        for resp in (c.get("/lite"), c.get("/nope"), c.post("/host/start")):
            assert resp.headers["cache-control"] == "no-store"
            assert "detail" in resp.json() or "phase" in resp.json()


# ---- small endpoints (T-031) -----------------------------------------------------------------


def test_tc_b_09_lite_shape(mod, make_board):
    with client_for(mod, make_board()) as c:
        body = c.get("/lite").json()
    assert set(body) == {"phase", "time_left", "winner", "p95", "threshold", "round", "breach",
                         "players", "locked", "msg"}  # fmt: skip
    assert body["phase"] == "lobby" and body["threshold"] == 500


def test_tc_b_10_qr_is_svg_of_the_join_url(mod, make_board):
    import io

    import qrcode
    import qrcode.image.svg

    with client_for(mod, make_board(PUBLIC_URL="http://alb.example/play")) as c:
        resp = c.get("/qr.svg")
    assert resp.status_code == 200 and resp.headers["content-type"] == "image/svg+xml"
    assert ET.fromstring(resp.content).tag.endswith("svg")
    expected = io.BytesIO()
    qrcode.make("http://alb.example/play", image_factory=qrcode.image.svg.SvgPathImage).save(
        expected
    )
    assert resp.content == expected.getvalue()


def test_tc_b_11_info_join_url(mod, make_board):
    with client_for(mod, make_board()) as c:
        body = c.get("/info", headers={"host": "alb-1.example.com"}).json()
    assert body == {"join_url": "http://alb-1.example.com/play", "title": "Tap Storm",
                    "threshold": 500, "breach_seconds": 20, "round_seconds": 150,
                    "grace_seconds": 45, "heavy_mult": 5, "power_seconds": 10}  # fmt: skip
    with client_for(mod, make_board(PUBLIC_URL="http://x.test/play", GAME_TITLE="Hydra")) as c:
        body = c.get("/info", headers={"host": "ignored"}).json()
    assert (body["join_url"], body["title"]) == ("http://x.test/play", "Hydra")


def test_routes_root_health_and_pages(mod, make_board):
    with client_for(mod, make_board()) as c:
        root = c.get("/", follow_redirects=False)
        assert (root.status_code, root.headers["location"]) == (302, "/play")
        assert c.get("/healthz").json() == {"ok": True}
        assert c.get("/healthz").headers["cache-control"] == "no-store"
        page = c.get("/play")
        assert page.status_code == 200 and page.headers["cache-control"] == "no-cache"
        board = c.get("/board", follow_redirects=False)  # the projector needs a login (D-056)
        assert (board.status_code, board.headers["location"]) == (302, "/admin?next=board")
        assert c.get("/nope").json()["detail"] and c.get("/nope").status_code == 404


# ---- cluster reader and degradation (T-032) --------------------------------------------------


def _pod(name, node, ready=True, deleting=False, sched_message=None):
    conds = [NS(type="Ready", status="True" if ready else "False", message=None)]
    if sched_message:
        conds = [NS(type="PodScheduled", status="False", message=sched_message)]
    return NS(
        metadata=NS(name=name, deletion_timestamp="t" if deleting else None),
        spec=NS(node_name=node),
        status=NS(conditions=conds),
    )


def test_map_cluster_states_nodes_and_hpa(mod):
    long_reason = "0/2 nodes are available: 2 Insufficient cpu. " * 5
    pods = [
        _pod("ready", "n1"),
        _pod("starting", "n1", ready=False),
        _pod("pending", None, sched_message=long_reason),
        _pod("going", "n1", deleting=True),
    ]
    nodes = [
        NS(metadata=NS(name="agent-i-0a1b2c3d4e5f"),
           status=NS(conditions=[NS(type="Ready", status="True")])),
        NS(metadata=NS(name="server"), status=NS(conditions=[NS(type="Ready", status="False")])),
    ]  # fmt: skip
    metric = NS(resource=NS(name="cpu", current=NS(average_utilization=77)))
    hpa = NS(
        status=NS(current_replicas=4, desired_replicas=6, current_metrics=[metric]),
        spec=NS(min_replicas=2, max_replicas=10),
    )
    out = mod.map_cluster(pods, nodes, hpa)
    assert [(p["name"], p["state"]) for p in out["pods"]] == [
        ("ready", "ready"), ("starting", "starting"), ("pending", "pending"),
        ("going", "terminating"),
    ]  # fmt: skip
    assert out["pods"][2]["reason"].startswith("0/2 nodes") and len(out["pods"][2]["reason"]) == 120
    assert out["nodes"][0] == {"name": "agent-i-0a1b2c3d4e5f", "short": "i-0a1b2c3d", "ready": True}
    assert out["nodes"][1]["ready"] is False
    assert out["hpa"] == {"current": 4, "desired": 6, "min": 2, "max": 10, "cpu": 77}
    assert mod.map_cluster([], [], None)["hpa"] is None


def test_tc_b_12_kubernetes_failure_keeps_the_game_running(mod, make_board):
    b = make_board(K8S_MODE="on")
    good = {"pods": [{"name": "a", "node": "n", "state": "ready", "reason": None}],
            "nodes": [], "hpa": None}  # fmt: skip
    calls = {"n": 0}

    def reader(_settings):
        calls["n"] += 1
        if calls["n"] > 1:
            raise RuntimeError("api down")
        return good

    b.cluster_reader = reader
    mod.CLUSTER_POLL_S, original = 0.02, mod.CLUSTER_POLL_S

    async def scenario():
        task = asyncio.create_task(mod.poll_cluster(b))
        await asyncio.sleep(0.15)
        task.cancel()

    try:
        run(scenario())
    finally:
        mod.CLUSTER_POLL_S = original
    assert b.k8s_error and b.cluster == good  # keeps the last good data
    b.game.start_round(1000.0, 1)
    snap = b.build_snapshot(1001.0)
    assert snap["k8s_error"].startswith("RuntimeError") and snap["phase"] == "warmup"
    assert [p["state"] for p in snap["pods"]] == ["ready"]


def test_tc_b_12_redis_down_sets_error_and_resubscribes(mod, make_board):
    b = make_board()
    real_pubsub = b.r.pubsub
    attempts = {"n": 0}

    def flaky_pubsub(*a, **k):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise ConnectionError("redis stopped")
        return real_pubsub(*a, **k)

    b.r.pubsub = flaky_pubsub

    async def scenario():
        task = asyncio.create_task(mod.consume_events(b))
        await asyncio.sleep(0.1)
        error_while_down = b.redis_error
        deadline = time.monotonic() + 5
        while attempts["n"] < 2 and time.monotonic() < deadline:
            await asyncio.sleep(0.05)  # it resubscribes about 1 s after the failure
        await asyncio.sleep(0.2)
        await b.r.publish("storm:events", event(123.0))
        while not b.events and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        task.cancel()
        return error_while_down

    error_while_down = run(scenario())
    assert error_while_down.startswith("ConnectionError")
    assert attempts["n"] >= 2 and b.redis_error is None
    assert [e[1] for e in b.events] == [123.0]


# ---- host actions (T-033) --------------------------------------------------------------------


def test_tc_b_07_host_actions(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        assert c.post("/host/start").status_code == 403  # no key, no session
        bad = c.post("/host/start", headers={"X-Host-Key": "wrong"})
        assert (bad.status_code, bad.json()) == (403, {"detail": "Wrong host key"})
        assert c.post("/host/reset-players", headers={"X-Host-Key": ""}).status_code == 403
        run_in = c.portal.call
        run_in(
            b.r.hset,
            "storm:players",
            "p1",
            json.dumps({"name": "A", "color": "#fff", "bot": False}),
        )
        run_in(b.r.zincrby, "storm:score", 5, "p1")
        started = c.post("/host/start", headers=HOST).json()
        assert started == {"round": 1, "seconds": 150}
        assert run_in(b.r.exists, "storm:score") == 0  # scores cleared
        assert c.get("/lite").json()["phase"] in ("lobby", "warmup")  # next snapshot tick may lag
        again = c.post("/host/start", headers=HOST)  # 4.2: no Start while a round runs (D-054)
        assert (again.status_code, again.json()["detail"]) == (
            409,
            "A round is already running; press Reset round first",
        )
        assert c.post("/host/reset", headers=HOST).json() == {"reset": True}
        assert run_in(b.r.hlen, "storm:players") == 1  # reset keeps players
        assert b.game.phase(time.time()) == "lobby"
        assert c.post("/host/start", headers=HOST).json()["round"] == 2  # Start again from LOBBY
        assert c.post("/host/reset-players", headers=HOST).json() == {"reset": True, "players": 0}
        assert run_in(b.r.hlen, "storm:players") == 0


def test_tc_b_07_two_near_simultaneous_starts_are_consistent(mod, make_board):
    b = make_board()

    async def scenario():
        return await asyncio.gather(
            b.start_round(1000.0), b.start_round(1000.0), return_exceptions=True
        )

    results = run(scenario())
    started = [r for r in results if isinstance(r, dict)]
    refused = [r for r in results if isinstance(r, mod.HTTPException)]
    assert started == [{"round": 1, "seconds": 150}] and [r.status_code for r in refused] == [409]
    assert b.game.round == 1 and run(b.r.get("storm:round_id")) == "1"


def test_fr_h_07_dockerfile_turns_the_access_log_off():
    import pathlib

    docker = (pathlib.Path(__file__).resolve().parents[1] / "Dockerfile").read_text()
    assert "--no-access-log" in docker  # one line per request; old links may still carry ?key=


def test_malformed_events_do_not_look_like_a_redis_outage(mod, make_board):
    b = make_board()
    for raw in ("{not json", "[]", json.dumps({"v": 1}), json.dumps({"v": 1, "ms": "x"}), "null"):
        b.add_event(raw, 1.0)
    assert not b.events and b.redis_error is None

    async def scenario():
        task = asyncio.create_task(mod.consume_events(b))
        await asyncio.sleep(0.1)
        await b.r.publish("storm:events", "garbage")
        await b.r.publish("storm:events", event(77.0))
        deadline = time.monotonic() + 5
        while not b.events and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        task.cancel()

    run(scenario())
    assert [e[1] for e in b.events] == [77.0] and b.redis_error is None


def test_corrupt_player_record_is_skipped(make_board):
    b = make_board()

    async def scenario():
        await b.r.hset(
            "storm:players", "ok", json.dumps({"name": "A", "color": "#111", "bot": False})
        )
        await b.r.hset("storm:players", "bad", "{oops")
        await b.refresh_players()

    run(scenario())
    assert list(b.players) == ["ok"]


def test_snapshot_p95_is_an_integer(make_board):
    b = make_board()
    feed(b, 100.0, [100.4, 200.6, 300.0, 400.0, 640.4])
    assert b.build_snapshot(100.5)["p95"] == 640 and isinstance(b.latest["p95"], int)


def test_lite_before_first_snapshot_changes_nothing(make_board):
    b = make_board()
    feed(b, 1.0, [100])
    assert b.lite()["phase"] == "lobby" and len(b.pending_dots) == 1


def test_fr_h_06_key_compared_in_constant_time(mod):
    import inspect

    assert "hmac.compare_digest" in inspect.getsource(mod.create_app)
    import admin_auth

    assert "hmac.compare_digest" in inspect.getsource(admin_auth.verify_password)


def test_fr_h_07_host_key_never_logged(mod, make_board, caplog):
    caplog.set_level(logging.DEBUG)
    with client_for(mod, make_board()) as c:
        c.post("/host/start", headers=HOST)
        c.post("/host/start", headers={"X-Host-Key": "bad-guess-123"})
        c.post("/host/start?key=bad-guess-123")
    # The test client's own httpx logger prints URLs; only the app's loggers matter here.
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("storm"))
    assert KEY not in text and "bad-guess-123" not in text


def test_tc_b_06_leaderboard_freezes_at_over(mod, make_board):
    b = make_board(ROUND_SECONDS=10, GRACE_SECONDS=0)

    async def scenario():
        await b.r.hset(
            "storm:players", "p1", json.dumps({"name": "Ana", "color": "#111", "bot": False})
        )
        await b.r.hset(
            "storm:players", "p2", json.dumps({"name": "BOT-x-01", "color": "#222", "bot": True})
        )
        await b.start_round(1000.0)
        await b.r.zincrby("storm:score", 7, "p1")
        await b.refresh_players()
        b.build_snapshot(1005.0)
        over = b.build_snapshot(1011.0)  # clock ran out: cloud wins, leaderboard copied
        await b.r.zincrby("storm:score", 99, "p2")  # taps keep scoring in Redis after OVER
        await b.refresh_players()
        later = b.build_snapshot(1020.0)
        return over, later

    over, later = run(scenario())
    assert over["phase"] == "over" and over["winner"] == "cloud"
    assert (
        over["leaders"]
        == later["leaders"]
        == [{"name": "Ana", "color": "#111", "bot": False, "score": 7}]
    )
    assert later["humans"] == 1 and later["players"] == 2
    run(b.start_round(1030.0))
    run(b.r.zincrby("storm:score", 3, "p2"))
    run(b.refresh_players())
    assert b.build_snapshot(1031.0)["leaders"][0]["name"] == "BOT-x-01"  # frozen copy cleared


# ---- saving results (T-033) ------------------------------------------------------------------


def _finished_board(make_board, **env):
    b = make_board(ROUND_SECONDS=10, GRACE_SECONDS=0, RESULTS_BUCKET="tapstorm-results-test",
                   AWS_REGION="us-east-1", **env)  # fmt: skip

    async def play():
        await b.r.hset(
            "storm:players", "p1", json.dumps({"name": "Ana", "color": "#111", "bot": False})
        )
        await b.r.hset(
            "storm:players", "p2", json.dumps({"name": "BOT-x-01", "color": "#222", "bot": True})
        )
        await b.start_round(time.time() - 20)
        await b.r.zincrby("storm:score", 640, "p1")
        await b.refresh_players()
        b.build_snapshot(time.time())

    run(play())
    return b


@mock_aws
def test_tc_b_13_save_results_schema_and_key(mod, make_board):
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="tapstorm-results-test")
    b = _finished_board(make_board)
    with client_for(mod, b) as c:
        resp = c.post("/host/save", headers=HOST)
    assert resp.status_code == 200
    path = resp.json()["saved"]
    assert path.startswith("s3://tapstorm-results-test/results/round-1-") and path.endswith(".json")
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket="tapstorm-results-test")["Contents"]]
    assert keys == [path.removeprefix("s3://tapstorm-results-test/")]
    doc = json.loads(s3.get_object(Bucket="tapstorm-results-test", Key=keys[0])["Body"].read())
    assert set(doc) == {
        "schema_version", "round", "winner", "started_at", "ended_at", "duration_s",
        "peak_ready_pods", "peak_requests_per_second", "players", "humans", "bots",
        "max_breach_seconds", "leaderboard", "p95_ms_over_time", "settings",
        "incidents", "scaling_timeline",
    }  # fmt: skip
    assert (doc["schema_version"], doc["round"], doc["winner"]) == (1, 1, "cloud")
    assert (doc["players"], doc["humans"], doc["bots"]) == (2, 1, 1)
    assert doc["leaderboard"] == [{"name": "Ana", "color": "#111", "bot": False, "score": 640}]
    assert set(doc["settings"]) == {"threshold_ms", "breach_seconds", "grace_seconds",
                                    "round_seconds", "work_ms", "heavy_mult", "region",
                                    "instance_type"}  # fmt: skip
    assert all(len(pair) == 2 for pair in doc["p95_ms_over_time"])


def test_tc_b_13_save_before_over_is_409(mod, make_board):
    b = make_board(RESULTS_BUCKET="tapstorm-results-test")
    run(b.start_round(time.time()))
    with client_for(mod, b) as c:
        resp = c.post("/host/save", headers=HOST)
    assert (resp.status_code, resp.json()) == (409, {"detail": "Round is not over yet"})


def test_tc_b_13_save_without_bucket_is_400(mod, make_board):
    with client_for(mod, make_board()) as c:
        assert c.post("/host/save", headers=HOST).status_code == 400


@mock_aws
def test_tc_b_13_aws_error_is_500_with_code(mod, make_board):
    b = _finished_board(make_board)  # the bucket does not exist in moto
    with client_for(mod, b) as c:
        resp = c.post("/host/save", headers=HOST)
    assert (resp.status_code, resp.json()) == (500, {"detail": "NoSuchBucket"})


def test_tc_b_13_access_denied_surfaces_the_code(mod, make_board):
    from botocore.exceptions import ClientError

    class Denied:
        def put_object(self, **_kw):
            raise ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")

    b = _finished_board(make_board)
    b.s3_factory = Denied
    with client_for(mod, b) as c:
        resp = c.post("/host/save", headers=HOST)
    assert (resp.status_code, resp.json()) == (500, {"detail": "AccessDenied"})


def test_fr_g_14_snapshot_logging_is_quiet(mod, make_board, caplog):
    b = make_board()
    caplog.set_level(logging.DEBUG)
    for i in range(20):
        b.add_event(event(100), 1000.0)
        b.build_snapshot(1000.0 + i)
    assert [r for r in caplog.records if r.name.startswith("storm")] == []


@pytest.mark.parametrize(
    "path", ["/host/start", "/host/reset", "/host/reset-players", "/host/save"]
)
def test_every_host_endpoint_rejects_a_wrong_key(mod, make_board, path):
    with client_for(mod, make_board()) as c:
        for suffix in ("", "?key=nope", "?key=" + KEY[:-1], "?key=" + KEY):  # never in the URL
            assert c.post(path + suffix).status_code == 403
        for key in ("nope", KEY[:-1], KEY + "x", ""):
            assert c.post(path, headers={"X-Host-Key": key}).status_code == 403


# ---- static checks of the phone page (the behaviour was driven in a browser, see progress.md) ---
def _page(name):
    import pathlib

    return (pathlib.Path(__file__).resolve().parents[1] / "static" / name).read_text(
        encoding="utf-8"
    )


def test_fr_s_07_phone_page_never_uses_innerhtml():
    html = _page("play.html")
    assert "innerHTML" not in html and "outerHTML" not in html and "document.write" not in html


def test_phone_page_contract_constants():
    html = _page("play.html")
    assert (
        "POLL_MS = 2000" in html and "FIRE_EVERY_MS = 100" in html and "MAX_IN_FLIGHT = 3" in html
    )
    assert 'maxlength="16"' in html and "X-Player" in html and "/api/fire" in html
    assert "http://" not in html.replace("http://www.w3.org", "")  # relative URLs only


def test_fr_s_07_board_page_never_uses_innerhtml():
    html = _page("board.html")
    assert "innerHTML" not in html and "outerHTML" not in html and "document.write" not in html


def test_board_page_contract_constants():
    html = _page("board.html")
    assert "MAX_DOTS = 300" in html and 'new EventSource("/events")' in html
    assert "prefers-reduced-motion" in html and "[hidden]{display:none!important}" in html
    assert "/host/" in html and "confirm(" in html  # Reset players asks first (FR-H-08)
    assert "overflow:hidden" in html  # no page scroll (FR-B-01)


def test_pages_are_served_once_built(mod, make_board):
    b = make_board()
    with client_for(mod, b) as c:
        assert c.get("/play").status_code == 200 and "<title>" in c.get("/play").text
        assert c.get("/admin").status_code == 200 and 'type="password"' in c.get("/admin").text


# ---- fixes on the bug-free branch -----------------------------------------------------------


def test_fr_b_09_leaderboard_hides_scores_of_removed_players(make_board):
    """After Reset players an API pod may score a deleted player for 30 s: never show a '?' row."""
    b = make_board()

    async def scenario():
        for i in range(6):
            rec = {"name": f"P{i}", "color": "#111111", "bot": False}
            await b.r.hset("storm:players", f"p{i}", json.dumps(rec))
            await b.r.zadd("storm:score", {f"p{i}": 10 + i})
        await b.r.zadd("storm:score", {"ghost1": 999, "ghost2": 998})  # no player record
        await b.refresh_players()

    run(scenario())
    assert [r["name"] for r in b.leaders] == ["P5", "P4", "P3", "P2", "P1"]
    assert all(r["name"] != "?" for r in b.leaders)


def test_unexpected_error_is_one_json_500_and_never_reraised(mod, make_board, monkeypatch, caplog):
    b = make_board()

    def boom(*_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(b, "lite", boom)
    caplog.set_level(logging.INFO)
    # raise_server_exceptions stays on: an error re-raised to the server would fail this test.
    with TestClient(mod.create_app(b)) as c:
        resp = c.get("/lite")
    assert (resp.status_code, resp.json()) == (500, {"detail": "Internal error"})
    assert resp.headers["cache-control"] == "no-store"
    errors = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
    assert errors == ["unexpected error: RuntimeError"]


def test_background_errors_log_once_per_outage(make_board, caplog):
    b = make_board()
    caplog.set_level(logging.INFO, logger="storm.board")
    for _ in range(5):
        b.log_error("player refresh", "ConnectionError")
    b.log_error("player refresh", None)
    b.log_error("player refresh", None)
    lines = [r.getMessage() for r in caplog.records if r.name == "storm.board"]
    assert lines == ["player refresh failed: ConnectionError", "player refresh recovered"]


def test_d_050_default_instance_type_and_cost(mod):
    from admin_test_data import ADMIN_HASH

    s = mod.load_settings({"HOST_KEY": "k", "ADMIN_PASSWORD_HASH": ADMIN_HASH})
    assert s.instance_type == "t3.small"
    assert s.cost_per_hour == 0.10


def test_d_055_board_image_limits_graceful_shutdown():
    import pathlib

    docker = (pathlib.Path(__file__).resolve().parents[1] / "Dockerfile").read_text()
    assert '"--timeout-graceful-shutdown", "3"' in docker  # open /events would block SIGTERM


def _run_middleware(mod, path, inner):
    sent = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.disconnect"}

    scope = {"type": "http", "path": path, "method": "GET", "headers": []}
    asyncio.run(mod.CatchAllMiddleware(inner)(scope, receive, send))
    return sent


def test_d_055_stream_cancelled_at_shutdown_ends_quietly(mod, caplog):
    async def stream(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"data: {}\n\n", "more_body": True})
        raise asyncio.CancelledError  # what uvicorn does after --timeout-graceful-shutdown

    sent = _run_middleware(mod, "/events", stream)
    assert sent[-1] == {"type": "http.response.body", "body": b"", "more_body": False}
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_d_055_other_cancellations_still_propagate(mod):
    async def handler(scope, receive, send):
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        _run_middleware(mod, "/lite", handler)
