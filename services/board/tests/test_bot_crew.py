"""The admin's bot crew (D-065): the board side, the driver and the phone's instant count."""

import asyncio
import json
from pathlib import Path

import bot_crew
import pytest
from conftest import HOST_KEY
from fastapi.testclient import TestClient

KEY = {"X-Host-Key": HOST_KEY}
PLAN = {"bots": ["a1", "b2"], "rate": 10, "power": False, "phase": "battle", "round": 3}


class FakeClient:
    def __init__(self):
        self.calls = []

    async def post(self, path, player):
        self.calls.append((path, player))
        return 200

    def close(self):
        pass


def test_d_065_crew_grows_shrinks_and_keeps_people(make_board):
    async def go():
        b = make_board(BOTS_URL="http://bots")
        await b.r.hset("storm:players", "h1", json.dumps({"name": "Ana", "color": "#fff"}))
        status = await b.set_bots(3, "hard", True)
        assert (status["count"], status["level"], status["power"]) == (3, "hard", True)
        recs = [json.loads(v) for v in (await b.r.hgetall("storm:players")).values()]
        crew = sorted(r["name"] for r in recs if r.get("bot"))
        assert crew == ["BOT-crew-001", "BOT-crew-002", "BOT-crew-003"]
        plan = b.bots_plan(0)
        assert plan["rate"] == 10 and len(plan["bots"]) == 3 and "h1" not in plan["bots"]
        bot_crew.parse_plan(plan)  # the driver accepts exactly what the board sends
        assert (await b.set_bots(1, "calm", False))["count"] == 1
        assert (await b.set_bots(0, "calm", False))["count"] == 0
        assert list(await b.r.hgetall("storm:players")) == ["h1"]

    asyncio.run(go())


def test_d_065_crew_never_passes_the_player_limit(make_board):
    async def go():
        b = make_board(BOTS_URL="http://bots")
        people = {f"h{i}": json.dumps({"name": f"P{i}"}) for i in range(80)}
        await b.r.hset("storm:players", mapping=people)
        assert (await b.set_bots(250, "normal", True))["count"] == 220
        assert b.player_count == 300

    asyncio.run(go())


def test_d_065_crew_survives_a_board_restart_and_reset_players_clears_it(mod, make_board):
    async def go():
        b = make_board(BOTS_URL="http://bots")
        await b.set_bots(4, "hard", False)
        again = mod.Board(b.s, redis_client=b.r)
        await again.refresh_players()
        assert len(again.crew) == 4
        assert (again.crew_level, again.crew_power) == ("hard", False)
        await again.reset_players()
        assert again.crew == [] and again.bots_plan(0)["bots"] == []

    asyncio.run(go())


def test_d_065_endpoint_needs_the_admin_and_checks_input(mod, make_board):
    b = make_board()
    with TestClient(mod.create_app(b)) as c:
        ok = {"count": 2, "level": "normal", "power": True}
        assert c.post("/host/bots", json=ok).status_code == 403
        assert c.get("/host/bots").status_code == 403
        for bad in ({"count": 251}, {"count": -1}, {"count": True}, {"level": "x"}, {"power": 1}):
            assert c.post("/host/bots", json={**ok, **bad}, headers=KEY).status_code == 400, bad
        assert c.post("/host/bots", json=ok, headers=KEY).status_code == 503  # no BOTS_URL
        assert c.get("/host/bots", headers=KEY).json()["enabled"] is False


def test_d_065_driver_fires_only_in_a_round_and_stops_without_plans():
    async def go():
        now = [100.0]
        client = FakeClient()
        crew = bot_crew.Crew(client, clock=lambda: now[0])
        crew.apply(bot_crew.parse_plan({**PLAN, "phase": "lobby"}))
        await asyncio.sleep(0.3)
        assert client.calls == []
        crew.apply(bot_crew.parse_plan(PLAN))
        await asyncio.sleep(0.6)
        assert {p for _, p in client.calls} == {"a1", "b2"}
        now[0] += bot_crew.PLAN_TTL_S + 1  # the board went away
        await asyncio.sleep(0.3)
        count = len(client.calls)
        await asyncio.sleep(0.3)
        assert len(client.calls) == count
        crew.apply(bot_crew.parse_plan({**PLAN, "bots": ["a1"]}))
        assert list(crew.tasks) == ["a1"]
        await crew.stop()

    asyncio.run(go())


def test_d_065_driver_uses_one_power_up_per_round():
    async def go():
        now = [0.0]
        client = FakeClient()
        crew = bot_crew.Crew(client, clock=lambda: now[0])
        plan = bot_crew.parse_plan({**PLAN, "bots": ["a1"], "power": True, "battle_s": 60})
        crew.apply(plan)
        for _ in range(4):
            await asyncio.sleep(0.25)
            now[0] += 31
            crew.apply(plan)
        await asyncio.sleep(0.25)
        assert [c for c in client.calls if c[0] == "/api/power"] == [("/api/power", "a1")]
        await crew.stop()

    asyncio.run(go())


@pytest.mark.parametrize(
    "bad",
    [
        {"bots": ["a\r\nX: 1"]},
        {"bots": "a1"},
        {"bots": ["a"] * 251},
        {"rate": 99},
        {"rate": True},
        {"phase": "x"},
    ],
)
def test_d_065_driver_refuses_bad_plans(bad):
    with TestClient(bot_crew.create_app(client=FakeClient())) as c:
        assert c.post("/plan", json=PLAN).json()["bots"] == 2
        assert c.post("/plan", json={**PLAN, **bad}).status_code == 400


def test_d_065_client_speaks_http_and_survives_a_dead_server():
    async def go():
        seen = []

        async def handle(reader, writer):
            for _ in range(3):
                seen.append((await reader.readuntil(b"\r\n\r\n")).decode())
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
            writer.close()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        client = bot_crew.Client(f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}")
        assert await client.post("/api/fire", "a1") == 200
        assert len(client.idle) == 1  # kept alive
        assert await client.post("/api/fire", "a1") == 200
        assert "POST /api/fire" in seen[0] and "X-Player: a1" in seen[0]
        client.idle[:] = [(t - bot_crew.IDLE_MAX_S - 1, c) for t, c in client.idle]
        assert await client.post("/api/fire", "a1") == 200  # a fresh one replaces an expired one
        client.close()
        server.close()
        await asyncio.sleep(0.05)
        assert await client.post("/api/fire", "a1") == 0
        client.close()

    asyncio.run(go())


def test_d_065_phone_counts_a_tap_when_it_is_sent():
    html = (Path(bot_crew.__file__).parent / "static" / "play.html").read_text(encoding="utf-8")
    assert "pending += worth; setScore();" in html and "score + pending" in html
