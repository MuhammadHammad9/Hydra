"""Tests for tools/bots.py and tools/results_graph.py (TC-T-01 to TC-T-04)."""

import asyncio
import importlib.util
import json
import pathlib
import random

import pytest
from aiohttp import web

TOOLS = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bots = load("bots")
graph = load("results_graph")


def test_tc_t_01_options_parse_and_defaults():
    a = bots.parse_args(["--url", "http://x:8080/", "--seed", "3"])
    assert (a.bots, a.rate, a.duration, a.max_in_flight, a.power) == (5, 8.0, 60.0, 3, False)
    assert a.url == "http://x:8080" and len(a.tag) == 3 and a.seed == 3
    b = bots.parse_args(
        ["--url", "http://x", "--bots", "2", "--rate", "4", "--power", "--tag", "ab"]
    )
    assert (b.bots, b.rate, b.power, b.tag) == (2, 4.0, True, "ab")


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--url", "ftp://x"],
        ["--url", "http://x", "--bots", "0"],
        ["--url", "http://x", "--rate", "-1"],
        ["--url", "http://x", "--duration", "abc"],
        ["--url", "http://x", "--bots", "301"],
        ["--url", "http://x", "--tag", "bad tag!"],
    ],
)
def test_tc_t_01_invalid_values_exit_nonzero(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        bots.parse_args(argv)
    assert exc.value.code != 0
    assert capsys.readouterr().err  # a message was printed


def test_tc_t_01_force_allows_many_bots():
    assert bots.parse_args(["--url", "http://x", "--bots", "400", "--force"]).bots == 400


def test_fr_t_08_random_tags_differ():
    assert len({bots.tag_default() for _ in range(20)}) > 1


def test_power_time_window():
    rng = random.Random(1)
    for _ in range(50):
        assert 10 <= bots.power_time(60, rng) <= 40
    assert 0 < bots.power_time(15, rng) < 15  # short runs still get a moment


class FakeGame:
    """The public API only: join, fire, power."""

    def __init__(self):
        self.joined, self.power_calls, self.fires = [], {}, 0
        self.reject_first_fire_with = None

    async def join(self, request):
        body = await request.json()
        assert body["bot"] is True
        name = "BOT-" + body["name"]
        self.joined.append(name)
        return web.json_response({"id": f"id{len(self.joined)}", "name": name})

    async def fire(self, request):
        self.fires += 1
        assert request.headers["X-Player"].startswith("id")
        if self.fires % 5 == 0:
            return web.json_response({"detail": "slow down"}, status=429)
        return web.json_response({"ok": True})

    async def power(self, request):
        pid = request.headers["X-Player"]
        self.power_calls[pid] = self.power_calls.get(pid, 0) + 1
        return web.json_response({"ok": True})


def run_bots(argv, game):
    async def scenario():
        app = web.Application()
        app.router.add_post("/api/join", game.join)
        app.router.add_post("/api/fire", game.fire)
        app.router.add_post("/api/power", game.power)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        args = bots.parse_args(["--url", f"http://127.0.0.1:{port}", *argv])
        stats, lines = bots.Stats(), []
        try:
            await bots.run(args, stats, out=lines.append)
        finally:
            await runner.cleanup()
        return stats, lines

    return asyncio.run(scenario())


def test_tc_t_02_every_bot_is_labeled_and_uses_the_public_api():
    game = FakeGame()
    stats, lines = run_bots(["--bots", "3", "--rate", "20", "--duration", "1", "--tag", "zz"], game)
    assert sorted(game.joined) == ["BOT-zz-01", "BOT-zz-02", "BOT-zz-03"]
    assert stats.joined == 3 and stats.sent > 10 and stats.errors == 0
    assert stats.too_many > 0 and stats.ok > 0  # a 429 is counted, not an error
    assert lines[-1].startswith("totals: ") and "joined=3/3" in lines[-1]


def test_tc_t_02_a_second_run_with_a_new_tag_adds_players():
    game = FakeGame()
    run_bots(["--bots", "2", "--rate", "5", "--duration", "0.5", "--tag", "aa"], game)
    run_bots(["--bots", "2", "--rate", "5", "--duration", "0.5", "--tag", "bb"], game)
    assert len(set(game.joined)) == 4


def test_tc_t_04_power_used_once_per_bot():
    game = FakeGame()
    run_bots(["--bots", "3", "--rate", "10", "--duration", "2", "--power", "--tag", "pw"], game)
    assert sorted(game.power_calls.values()) == [1, 1, 1]


def test_no_power_without_the_flag():
    game = FakeGame()
    run_bots(["--bots", "2", "--rate", "10", "--duration", "1", "--tag", "np"], game)
    assert game.power_calls == {}


def test_tc_t_03_summary_line_format():
    s = bots.Stats()
    s.sent, s.ok, s.too_many, s.errors, s.latencies = 10, 8, 2, 0, [100.0, 200.0, 300.0]
    line = s.line()
    for part in ("sent=10", "ok=8", "429=2", "err=0", "median_ms=200", "p95_ms=300"):
        assert part in line
    assert "median_ms=-" in bots.Stats().line()


def test_tc_t_03_summary_every_five_seconds_and_stop_exits_zero(monkeypatch, capsys):
    monkeypatch.setattr(bots, "STATS_EVERY_S", 0.3)
    game = FakeGame()
    _, lines = run_bots(["--bots", "1", "--rate", "10", "--duration", "1", "--tag", "st"], game)
    assert sum(1 for line in lines if line.startswith("t=")) >= 2

    async def interrupted(args, stats, out=print):
        raise KeyboardInterrupt

    monkeypatch.setattr(bots, "run", interrupted)
    assert bots.main(["--url", "http://x", "--duration", "1"]) == 0
    assert "totals" in capsys.readouterr().out


def test_join_failure_drops_only_that_bot():
    async def broken(request):
        return web.json_response({"detail": "full"}, status=503)

    async def scenario():
        app = web.Application()
        app.router.add_post("/api/join", broken)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        args = bots.parse_args(
            ["--url", f"http://127.0.0.1:{port}", "--bots", "1", "--duration", "1"]
        )
        stats = bots.Stats()
        await bots.run(args, stats, out=lambda _t: None)
        await runner.cleanup()
        return stats

    stats = asyncio.run(scenario())
    assert stats.joined == 0 and stats.sent == 0


def sample_result():
    return {
        "schema_version": 1,
        "round": 3,
        "winner": "players",
        "duration_s": 95.0,
        "p95_ms_over_time": [[1.0, None], [50.0, 300], [80.0, 620], [95.0, 700]],
        "settings": {"threshold_ms": 500, "grace_seconds": 45},
    }


def test_tc_e_06_graph_is_written(tmp_path):
    out = tmp_path / "p95.png"
    src = tmp_path / "round.json"
    src.write_text(json.dumps(sample_result()))
    assert graph.main([str(src), "--out", str(out)]) == 0
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_graph_rejects_unknown_schema(tmp_path):
    src = tmp_path / "r.json"
    src.write_text(json.dumps({"schema_version": 9}))
    with pytest.raises(SystemExit):
        graph.load(str(src))
