"""D-063: incident timeline (MTTD and MTTR) and the scaling timeline in saved rounds."""

import asyncio
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient
from load_profile import event

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import board_incidents as bi  # noqa: E402

KEY = "test-host-key"
HOST = {"X-Host-Key": KEY}


def node(name, ready=True):
    return {"name": name, "short": name.removeprefix("agent-")[:10], "ready": ready}


def pod(name, state="ready", node_name="agent-i-1", restarts=0):
    return {"name": name, "node": node_name, "state": state, "reason": None, "restarts": restarts}


def cluster(nodes, pods=(), desired=None):
    hpa = None if desired is None else {"current": desired, "desired": desired, "min": 2,
                                        "max": 10, "cpu": 40}  # fmt: skip
    return {"nodes": list(nodes), "pods": list(pods), "hpa": hpa}


SERVER = node("server")
W1 = node("agent-i-1")


def test_d_063_node_lost_then_replaced_exact_mttd_and_mttr():
    t = bi.IncidentTracker()
    assert t.observe(1000.0, cluster([SERVER, W1])) == []
    t.observe(1002.0, cluster([SERVER, W1]))
    lines = t.observe(1004.0, cluster([SERVER, node("agent-i-1", ready=False)]))
    assert lines == [("incident", "Machine lost: i-1")]
    inc = t.snapshot()[0]
    assert inc["kind"] == "node_lost" and inc["target"] == "i-1" and inc["state"] == "open"
    assert inc["lost_at"] == 1002.0 and inc["detected_at"] == 1004.0 and inc["mttd_s"] == 2.0
    assert inc["recovered_at"] is None and inc["mttr_s"] is None
    t.observe(1100.0, cluster([SERVER]))  # the dead node is gone: still open, no new incident
    t.observe(1200.0, cluster([SERVER, node("agent-i-2", ready=False)]))  # joining, not Ready
    assert t.snapshot()[0]["state"] == "open" and len(t.round_list()) == 1
    lines = t.observe(1254.0, cluster([SERVER, node("agent-i-2")]))
    assert lines == [("healed", "Self-healed in 4m 12s")]
    inc = t.snapshot()[0]
    assert inc["state"] == "recovered" and inc["recovered_at"] == 1254.0
    assert inc["mttr_s"] == 252.0 and inc["mttd_s"] == 2.0
    assert set(inc) == {"id", "kind", "target", "lost_at", "detected_at", "recovered_at",
                        "mttd_s", "mttr_s", "state"}  # fmt: skip


def test_d_063_same_node_ready_again_heals():
    t = bi.IncidentTracker()
    t.observe(10.0, cluster([SERVER, W1]))
    t.observe(12.0, cluster([SERVER]))  # vanished
    t.observe(14.0, cluster([SERVER, node("agent-i-1", ready=False)]))
    t.observe(20.0, cluster([SERVER, W1]))
    inc = t.round_list()[0]
    assert inc["state"] == "recovered" and inc["mttd_s"] == 2.0 and inc["mttr_s"] == 10.0


def test_d_063_stale_not_ready_node_at_start_is_ignored():
    stale = node("agent-i-old", ready=False)
    t = bi.IncidentTracker()
    t.observe(0.0, cluster([SERVER, W1, stale]))
    t.observe(2.0, cluster([SERVER, W1, stale]))
    t.observe(4.0, cluster([SERVER, W1]))  # a human deletes the stale entry
    assert t.snapshot() == [] and t.open == []


def test_d_063_scale_in_after_a_scale_out_is_not_an_incident():
    t = bi.IncidentTracker()
    t.observe(0.0, cluster([SERVER, W1]))
    t.observe(500.0, cluster([SERVER, W1, node("agent-i-2")]))  # finale: a new machine
    t.observe(1500.0, cluster([SERVER, W1, node("agent-i-2", ready=False)]))  # ASG scale-in
    t.observe(1502.0, cluster([SERVER, W1]))
    assert t.snapshot() == []


def test_d_063_pod_scale_down_is_not_counted():
    t = bi.IncidentTracker()
    pods4 = [pod(f"storm-api-{i}") for i in range(4)]
    t.observe(0.0, cluster([SERVER, W1], pods4, desired=4))
    going = pods4[:2] + [pod("storm-api-2", "terminating"), pod("storm-api-3", "terminating")]
    t.observe(2.0, cluster([SERVER, W1], going, desired=2))
    t.observe(4.0, cluster([SERVER, W1], pods4[:2], desired=2))
    assert t.snapshot() == []


def test_d_063_pod_restart_counted_and_healed():
    t = bi.IncidentTracker()
    pods = [pod("storm-api-a"), pod("storm-api-b")]
    t.observe(0.0, cluster([SERVER, W1], pods, desired=2))
    t.observe(2.0, cluster([SERVER, W1], pods, desired=2))
    crashed = [pod("storm-api-a", "starting", restarts=1), pod("storm-api-b")]
    assert t.observe(4.0, cluster([SERVER, W1], crashed, desired=2)) == [
        ("incident", "Pod down: api-a")
    ]
    back = [pod("storm-api-a", restarts=1), pod("storm-api-b")]
    t.observe(16.0, cluster([SERVER, W1], back, desired=2))
    inc = t.round_list()[0]
    assert inc["kind"] == "pod_restart" and inc["target"] == "storm-api-a"
    assert (inc["mttd_s"], inc["mttr_s"], inc["state"]) == (2.0, 14.0, "recovered")


def test_d_063_deleted_pod_without_scale_down_is_counted_until_replaced():
    t = bi.IncidentTracker()
    pods = [pod("storm-api-a"), pod("storm-api-b")]
    t.observe(0.0, cluster([SERVER, W1], pods, desired=2))
    t.observe(2.0, cluster([SERVER, W1], [pod("storm-api-b")], desired=2))  # TC-K-10 delete
    assert t.snapshot()[0]["state"] == "open"
    t.observe(6.0, cluster([SERVER, W1], [pod("storm-api-b"), pod("storm-api-c", "starting")], 2))
    t.observe(12.0, cluster([SERVER, W1], [pod("storm-api-b"), pod("storm-api-c")], desired=2))
    assert t.snapshot()[0]["mttr_s"] == 12.0


def test_d_063_pods_on_a_lost_node_are_covered_by_the_node_incident():
    t = bi.IncidentTracker()
    pods = [pod("storm-api-a", node_name="agent-i-1"), pod("storm-api-b", node_name="server")]
    t.observe(0.0, cluster([SERVER, W1], pods, desired=2))
    sick = [pod("storm-api-a", "starting", node_name="agent-i-1"), pods[1]]
    t.observe(2.0, cluster([SERVER, node("agent-i-1", ready=False)], sick, desired=2))
    assert [i["kind"] for i in t.snapshot()] == ["node_lost"]


def test_d_063_caps_are_respected():
    t = bi.IncidentTracker()
    many = [pod(f"storm-api-{i:02d}") for i in range(40)]
    t.observe(0.0, cluster([SERVER, W1], many, desired=40))
    crashed = [pod(p["name"], "starting", restarts=1) for p in many]
    t.observe(2.0, cluster([SERVER, W1], crashed, desired=40))
    assert len(t.open) == bi.OPEN_MAX and len(t.snapshot()) == bi.SNAPSHOT_MAX
    t.observe(4.0, cluster([SERVER, W1], [pod(p["name"], restarts=1) for p in many], 40))
    for k in range(3):  # three more waves of crashes
        base = 10.0 + 10 * k
        t.observe(base, cluster([SERVER, W1], [pod(p["name"], restarts=1 + k) for p in many], 40))
        t.observe(
            base + 2,
            cluster([SERVER, W1], [pod(p["name"], "starting", restarts=2 + k) for p in many], 40),
        )
        t.observe(
            base + 4, cluster([SERVER, W1], [pod(p["name"], restarts=2 + k) for p in many], 40)
        )
    assert len(t.round_list()) == bi.ROUND_MAX and len(t.recent) == bi.ROUND_MAX
    assert len(t.snapshot()) == bi.SNAPSHOT_MAX
    ids = [i["id"] for i in t.snapshot()]
    assert ids == sorted(ids, reverse=True)  # newest first


def test_d_063_open_incident_expires_and_lowers_the_floor():
    t = bi.IncidentTracker()
    t.observe(0.0, cluster([SERVER, W1]))
    t.observe(200.0, cluster([SERVER]))
    assert len(t.open) == 1
    t.observe(200.0 + bi.OPEN_EXPIRE_S + 1, cluster([SERVER]))
    assert t.open == [] and t.snapshot()[0]["state"] == "open"


def test_d_063_short_duration():
    assert bi.short_duration(38.4) == "38s"
    assert bi.short_duration(252) == "4m 12s"
    assert bi.short_duration(3720) == "1h 02m"


# ---- board integration ---------------------------------------------------------------------------


def _k8s_board(make_board):
    b = make_board(K8S_MODE="on", GRACE_SECONDS=0)
    b.cluster = cluster([SERVER, W1], [pod("storm-api-a"), pod("storm-api-b")], desired=2)
    return b


def test_d_063_snapshot_contains_incidents_and_feed_callouts(make_board):
    b = _k8s_board(make_board)
    b.on_cluster(cluster([SERVER, W1]), 1000.0)
    b.on_cluster(cluster([SERVER]), 1002.0)
    snap = b.build_snapshot(1002.5)
    assert snap["incidents"][0]["target"] == "i-1" and snap["incidents"][0]["state"] == "open"
    assert [f["t"] for f in snap["feed"]] == ["Machine lost: i-1"]
    b.on_cluster(cluster([SERVER, node("agent-i-9")]), 1062.0)
    snap = b.build_snapshot(1062.5)
    assert snap["incidents"][0]["mttr_s"] == 62.0
    assert snap["feed"][-1]["t"] == "Self-healed in 1m 02s"
    assert all("restarts" not in p for p in snap["pods"])  # internal field stays out


def test_d_063_snapshot_stays_under_8_kb_with_incidents(mod, make_board):
    b = make_board(K8S_MODE="on")
    b.cluster = {
        "pods": [{"name": f"storm-api-7d9c-xk{i:03d}", "node": f"agent-i-0a1b2c3d{i % 3}",
                  "state": "ready", "reason": None, "restarts": 3} for i in range(18)],
        "nodes": [{"name": f"agent-i-0a1b2c3d{i}", "short": f"i-0a1b2c3d{i}", "ready": True}
                  for i in range(3)],
        "hpa": {"current": 18, "desired": 18, "min": 2, "max": 10, "cpu": 88},
    }  # fmt: skip
    b.leaders = [{"name": "P" * 16, "color": "#4dabff", "bot": False, "score": 99999}] * 5
    for i in range(60):
        b.add_event(event(100, pod=f"storm-api-7d9c-xk{i % 18:03d}"), 1000.0)
    b.spark.extend([640] * 60)
    for i in range(mod.FEED_LEN):
        b.push_feed("lead", "New leader: " + "W" * 16, "#4dabff", now=1000.0 + 10 * i)
    b.awards = [{"id": "mvp", "title": "Cloud Crusher", "what": "x" * 40, "name": "N" * 16,
                 "color": "#4dabff", "bot": False, "value": "99,999 ms"}] * 4  # fmt: skip
    b.set_announcement("A" * 200, 1000.0)
    for k in range(bi.SNAPSHOT_MAX + 2):
        b.incidents.recent.append({
            "id": 1000 + k, "kind": "pod_restart", "target": "storm-api-7d9c4b8f6d-xk9z2",
            "lost_at": 1765890000.1, "detected_at": 1765890002.1, "recovered_at": 1765890251.1,
            "mttd_s": 2.0, "mttr_s": 251.0, "state": "recovered",
        })  # fmt: skip
    snap = b.build_snapshot(1000.0)
    assert len(snap["incidents"]) == bi.SNAPSHOT_MAX
    # The SSE frame is what travels (compact JSON, D-063 proposal): 60 dots, 18 pods, full feed,
    # announcement and five incidents with the longest real pod name (26 characters).
    size = len(b.encode(snap))
    assert size < 8192, size


def test_d_063_result_has_incidents_and_scaling_timeline(make_board):
    b = _k8s_board(make_board)
    asyncio.run(b.start_round(1000.0))
    b.on_cluster(b.cluster, 1000.0)
    for i in range(30):  # four snapshots a second, one row a second
        b.build_snapshot(1000.0 + i * 0.25)
    b.cluster = cluster([SERVER], [pod("storm-api-b", node_name="server")], desired=2)
    b.on_cluster(b.cluster, 1008.0)
    b.build_snapshot(1008.0)
    b.game.update(1009.0, None, 0, 2, [])
    b.game._end("cloud", 1009.0, [])
    res = b.result_object(1010.0)
    assert res["schema_version"] == 1
    assert [i["kind"] for i in res["incidents"]] == ["node_lost"]
    rows = res["scaling_timeline"]
    assert rows[0] == [0, 2, 2, 2] and all(len(r) == 4 for r in rows)
    seconds = [r[0] for r in rows]
    assert seconds == sorted(set(seconds))  # at most one row per second
    assert rows[-1] == [8, 1, 2, 1]
    json.dumps(res)  # saved as JSON


def test_d_063_scaling_timeline_is_capped(mod, make_board):
    b = _k8s_board(make_board)
    asyncio.run(b.start_round(0.0))
    b.game.end = 10_000.0  # a long round so the clock does not end it
    for second in range(mod.TIMELINE_MAX + 50):
        b._note_timeline(float(second), 2, b.cluster["nodes"])
    assert len(b.timeline) == mod.TIMELINE_MAX


def test_d_063_start_round_clears_the_round_lists(make_board):
    b = _k8s_board(make_board)
    b.on_cluster(cluster([SERVER, W1]), 0.0)
    b.on_cluster(cluster([SERVER]), 2.0)
    asyncio.run(b.start_round(10.0))
    assert b.incidents.round_list() == [] and b.timeline == []
    assert len(b.build_snapshot(10.0)["incidents"]) == 1  # the projector still shows it


def test_d_063_k8s_off_gives_empty_lists(make_board):
    b = make_board(GRACE_SECONDS=0)
    asyncio.run(b.start_round(1000.0))
    b.add_event(event(100, pod="pod-a"), 1000.0)
    for i in range(8):
        b.build_snapshot(1000.0 + i * 0.5)
    assert b.build_snapshot(1004.0)["incidents"] == []
    b.game._end("cloud", 1005.0, [])
    res = b.result_object(1006.0)
    assert res["incidents"] == [] and res["scaling_timeline"] == []


def test_d_063_host_incidents_needs_admin(mod, make_board):
    b = _k8s_board(make_board)
    b.on_cluster(cluster([SERVER, W1]), 0.0)
    b.on_cluster(cluster([SERVER]), 2.0)
    c = TestClient(mod.create_app(b), raise_server_exceptions=False)
    assert c.get("/host/incidents").status_code == 403
    got = c.get("/host/incidents", headers=HOST).json()["incidents"]
    assert got[0]["target"] == "i-1" and "_need" not in got[0]


def test_d_063_map_cluster_adds_restarts(mod):
    from types import SimpleNamespace as NS

    p = NS(
        metadata=NS(name="storm-api-a", deletion_timestamp=None),
        spec=NS(node_name="n1"),
        status=NS(
            conditions=[NS(type="Ready", status="True", message=None)],
            container_statuses=[NS(restart_count=2), NS(restart_count=1)],
        ),
    )
    out = mod.map_cluster([p], [], None)["pods"][0]
    assert out["restarts"] == 3 and out["state"] == "ready"


@pytest.mark.parametrize("page", ["board.html", "admin.html"])
def test_d_063_pages_use_text_content_for_incidents(page):
    html = (pathlib.Path(__file__).resolve().parents[1] / "static" / page).read_text("utf-8")
    assert "innerHTML" not in html
    assert ("healTarget" in html) if page == "board.html" else ("/host/incidents" in html)


def test_d_063_board_started_during_the_finale_does_not_flag_the_scale_in():
    t = bi.IncidentTracker()
    big = [SERVER, W1, node("agent-i-2"), node("agent-i-3")]
    t.observe(1000.0, cluster(big))
    t.observe(1300.0, cluster(big))
    t.observe(1310.0, cluster([SERVER, W1, node("agent-i-2", ready=False),
                               node("agent-i-3", ready=False)]))  # fmt: skip
    assert t.snapshot() == [] and t.open == []


def test_d_063_pod_gone_just_after_a_scale_down_is_not_counted():
    t = bi.IncidentTracker()
    pods4 = [pod(f"storm-api-{i}") for i in range(4)]
    t.observe(1000.0, cluster([SERVER, W1], pods4, 4))
    t.observe(1002.0, cluster([SERVER, W1], pods4, 2))  # the HPA falls first
    lines = t.observe(1004.0, cluster([SERVER, W1], pods4[:2], 2))  # pods go a read later
    assert lines == [] and t.snapshot() == []
