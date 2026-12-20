"""The bot crew: labeled bots that the admin adds from the console (D-065).

Runs as its own pod from the board image (`uvicorn bot_crew:app`). It holds no secret and does not
talk to Redis. The board owns the crew: it writes the bot players and posts the whole plan here
about twice a second. If the plans stop, the bots stop. Taps go through the ingress like a
phone's, so each request is balanced over all API pods, including new ones.
"""

import asyncio
import logging
import os
import random
import time
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request

logger = logging.getLogger("storm-bots")

PLAN_TTL_S = 5.0  # no plan for this long: the board is gone, so the bots stop
CREW_MAX = 250
IN_FLIGHT_EACH = 3  # a small crew holds the button like a phone
IN_FLIGHT_TOTAL = 60  # a large crew sends one tap per bot at a time
REQUEST_TIMEOUT_S = 15.0
IDLE_MAX_S = 30.0  # Traefik closes quiet connections after 180 s, and rounds are minutes apart
BODY_MAX = 16384
PHASES = ("lobby", "warmup", "battle", "over")


class Client:
    """Just enough HTTP/1.1 for small POSTs over kept-alive connections (no new dependency)."""

    def __init__(self, url: str):
        parts = urlsplit(url)
        self.host, self.port = parts.hostname, parts.port or 80
        self.idle = []

    async def post(self, path: str, player: str) -> int:
        """Send one empty POST; returns the status, or 0 when the request failed."""
        conn = self._take()
        reused = conn is not None
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_S):
                if conn is None:
                    conn = await asyncio.open_connection(self.host, self.port)
                status, keep = await self._exchange(*conn, path, player)
        except (OSError, EOFError, ValueError, IndexError, asyncio.LimitOverrunError):
            self._close(conn)  # TimeoutError is an OSError
            if reused:  # the other idle connections may be stale too: start again with new ones
                self.close()
            return 0
        except asyncio.CancelledError:
            self._close(conn)
            raise
        if keep:
            self.idle.append((time.monotonic(), conn))
        else:
            self._close(conn)
        return status

    def _take(self):
        """The most recently used connection, unless it has been quiet for too long."""
        if not self.idle:
            return None
        used, conn = self.idle.pop()
        if time.monotonic() - used <= IDLE_MAX_S:
            return conn
        self._close(conn)
        self.close()  # the rest are older still
        return None

    async def _exchange(self, reader, writer, path, player):
        head = (
            f"POST {path} HTTP/1.1\r\nHost: {self.host}\r\nX-Player: {player}\r\n"
            "Content-Length: 0\r\n\r\n"
        )
        writer.write(head.encode("ascii"))
        await writer.drain()
        lines = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        status = int(lines[0].split()[1])
        headers = {
            k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines[1:])
        }
        length = headers.get("content-length")
        if length is None:
            return status, False  # unknown length: do not reuse the connection
        await reader.readexactly(int(length))
        return status, headers.get("connection", "").lower() != "close"

    @staticmethod
    def _close(conn):
        if conn is not None:
            conn[1].close()

    def close(self):
        while self.idle:
            self._close(self.idle.pop()[1])


class Crew:
    """Keeps one task per bot in the plan and fires only while a round runs."""

    def __init__(self, client, clock=time.monotonic, rng=None):
        self.client = client
        self.clock = clock
        self.rng = rng or random.Random()
        self.plan = {"bots": [], "rate": 8, "power": False, "phase": "lobby", "round": 0}
        self.plan_at = None
        self.tasks = {}
        self.sent = self.ok = self.failed = 0

    def active(self) -> bool:
        fresh = self.plan_at is not None and self.clock() - self.plan_at < PLAN_TTL_S
        return fresh and self.plan["phase"] in ("warmup", "battle")

    def in_flight_limit(self) -> int:
        return max(1, min(IN_FLIGHT_EACH, IN_FLIGHT_TOTAL // max(1, len(self.plan["bots"]))))

    def apply(self, plan: dict):
        self.plan, self.plan_at = plan, self.clock()
        want = set(plan["bots"])
        for pid in [p for p in self.tasks if p not in want]:
            self.tasks.pop(pid).cancel()
        for pid in want - self.tasks.keys():
            self.tasks[pid] = asyncio.create_task(self._bot(pid))

    async def stop(self):
        tasks = list(self.tasks.values())
        self.tasks.clear()
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.client.close()

    async def _tap(self, pid):
        self.sent += 1
        status = await self.client.post("/api/fire", pid)
        if status == 200:
            self.ok += 1
        elif status != 429:
            self.failed += 1

    async def _bot(self, pid):
        flying = set()
        power_round, power_at = None, None

        def launch(coro):
            task = asyncio.create_task(coro)
            flying.add(task)
            task.add_done_callback(flying.discard)

        try:
            while True:
                if not self.active():
                    await asyncio.sleep(0.2)
                    continue
                plan = self.plan
                if plan["power"] and plan["phase"] == "battle":
                    if power_round != plan["round"]:  # one random moment in the first half
                        power_round = plan["round"]
                        power_at = self.clock() + self.rng.uniform(1.0, plan["battle_s"] / 2)
                    if power_at is not None and self.clock() >= power_at:
                        power_at = None
                        launch(self.client.post("/api/power", pid))
                if len(flying) < self.in_flight_limit():
                    launch(self._tap(pid))
                await asyncio.sleep(self.rng.uniform(0.8, 1.2) / plan["rate"])
        finally:
            for task in list(flying):
                task.cancel()


def parse_plan(data) -> dict:
    """Check a plan from the board; anything unexpected raises ValueError."""
    if not isinstance(data, dict):
        raise ValueError("plan must be an object")
    bots, rate = data.get("bots"), data.get("rate")
    if not isinstance(bots, list) or len(bots) > CREW_MAX:
        raise ValueError("bots must be a list within the limit")
    if not all(isinstance(b, str) and b.isalnum() and b.isascii() and len(b) <= 64 for b in bots):
        raise ValueError("bot ids must be letters and digits")
    if type(rate) is not int or not 1 <= rate <= 12:
        raise ValueError("rate must be 1 to 12")
    if data.get("phase") not in PHASES:
        raise ValueError("unknown phase")
    return {
        "bots": bots,
        "rate": rate,
        "power": data.get("power") is True,
        "phase": data["phase"],
        "round": int(data.get("round") or 0),
        "battle_s": max(4.0, float(data.get("battle_s") or 60)),
    }


def create_app(target: str | None = None, client=None) -> FastAPI:
    target = target or os.environ.get("BOT_TARGET") or "http://localhost:8080"

    @asynccontextmanager
    async def lifespan(app):
        logging.basicConfig(level=logging.INFO)
        app.state.crew = Crew(client or Client(target))
        logger.info("storm-bots starting target=%s", target)
        yield
        await app.state.crew.stop()

    app = FastAPI(title="storm-bots", lifespan=lifespan, docs_url=None, openapi_url=None)

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.post("/plan")
    async def plan(request: Request):
        body = await request.body()
        if len(body) > BODY_MAX:
            raise HTTPException(413, "Plan too large")
        try:
            parsed = parse_plan(await request.json())
        except (ValueError, TypeError) as exc:
            raise HTTPException(400, str(exc)) from None
        crew = app.state.crew
        crew.apply(parsed)
        return {"bots": len(crew.tasks), "sent": crew.sent, "ok": crew.ok, "failed": crew.failed}

    return app


app = create_app()
