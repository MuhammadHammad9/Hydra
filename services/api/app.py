"""storm-api: join, fire (CPU burn), power-up and health (PRD chapters 8, 9.3, 10.1).

Latency (`ms`) starts at ASGI entry (D-009). `POST /api/fire` is a plain `def` so it runs in the
thread pool; `GET /api/health` is `async def` so the event loop answers it while threads are busy.
Nothing is logged per request (FR-A-13).
"""

import utils.clients
import utils.http_session
import utils.transport
import utils.session
import hashlib
import json
import logging
import os
import re
import sys
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass

import redis
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger("storm.api")

PALETTE = (
    "#ff4d4d",
    "#4dabff",
    "#ffd24d",
    "#4dff88",
    "#c84dff",
    "#ff8c4d",
    "#4dfff0",
    "#ff4dc4",
    "#b6ff4d",
    "#f5f5f5",
)
NAME_MAX = 16
MAX_BODY_BYTES = 1024
PLAYER_CACHE_SECONDS = 30.0
EVENT_VERSION = 1
SWITCH_INTERVAL = 0.0005  # seconds; see D-045
BURN_CHUNK = b"\0" * 65536  # one SHA-256 of 64 KB is about 50 microseconds of CPU (D-051)


@dataclass(frozen=True)
class Settings:
    redis_url: str = "redis://redis:6379/0"
    work_ms: int = 50
    heavy_mult: int = 5
    rate_limit: int = 12
    power_seconds: int = 10
    max_players: int = 300
    pod_name: str = "local-pod"
    node_name: str = "local-node"


def _positive_int(env: dict, name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None
    if value < 1:
        raise ValueError(f"{name} must be at least 1, got {value}")
    return value


def load_settings(env=None) -> Settings:
    """Read every tuning value from the environment; invalid values raise (FR-A-12)."""
    env = os.environ if env is None else env
    return Settings(
        redis_url=env.get("REDIS_URL") or Settings.redis_url,
        work_ms=_positive_int(env, "WORK_MS", Settings.work_ms),
        heavy_mult=_positive_int(env, "HEAVY_MULT", Settings.heavy_mult),
        rate_limit=_positive_int(env, "RATE_LIMIT", Settings.rate_limit),
        power_seconds=_positive_int(env, "POWER_SECONDS", Settings.power_seconds),
        max_players=_positive_int(env, "MAX_PLAYERS", Settings.max_players),
        pod_name=env.get("POD_NAME") or Settings.pod_name,
        node_name=env.get("NODE_NAME") or Settings.node_name,
    )


settings = load_settings()
r = redis.Redis.from_url(
    settings.redis_url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2
)
_player_cache: dict[str, tuple[str, float]] = {}


class TimingBodyLimitMiddleware:
    """Pure ASGI middleware: start the latency clock, cap the body, mark JSON as uncacheable."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        scope.setdefault("state", {})["t0"] = time.perf_counter()

        started = False

        async def send_no_store(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = list(message.get("headers", []))
                if not any(k.lower() == b"cache-control" for k, _ in headers):
                    headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": headers}
            await send(message)

        too_big = False
        length = dict(scope["headers"]).get(b"content-length")
        if length is not None:
            try:
                too_big = int(length) > MAX_BODY_BYTES
            except ValueError:
                too_big = True
        elif scope["method"] in ("POST", "PUT", "PATCH"):
            # Chunked upload without a length: read at most the limit plus one byte, then replay.
            buffered, total = [], 0
            while True:
                message = await receive()
                buffered.append(message)
                if message["type"] != "http.request":
                    break
                total += len(message.get("body", b""))
                if total > MAX_BODY_BYTES:
                    too_big = True
                    break
                if not message.get("more_body", False):
                    break
            replay = iter(buffered)
            live_receive = receive

            async def receive(replay=replay, live_receive=live_receive):
                return next(replay, None) or await live_receive()

        if too_big:
            response = JSONResponse({"detail": "Request body too large"}, status_code=413)
            await response(scope, receive, send_no_store)
            return

        try:
            await self.app(scope, receive, send_no_store)
        except Exception as exc:
            # Not re-raised: the server would answer without no-store and log a traceback.
            logger.error("unexpected error: %s", type(exc).__name__)
            if not started:
                await internal_error()(scope, receive, send_no_store)


def internal_error() -> JSONResponse:
    return JSONResponse({"detail": "Internal error"}, status_code=500)


def tune_gil() -> None:
    """Let the event loop thread get the GIL quickly while 40 worker threads spin (D-045)."""
    sys.setswitchinterval(SWITCH_INTERVAL)


@asynccontextmanager
async def lifespan(_app):
    logging.basicConfig(level=logging.INFO)
    tune_gil()
    logger.info(
        "storm-api starting pod=%s node=%s work_ms=%d heavy_mult=%d rate_limit=%d "
        "power_seconds=%d max_players=%d",
        settings.pod_name,
        settings.node_name,
        settings.work_ms,
        settings.heavy_mult,
        settings.rate_limit,
        settings.power_seconds,
        settings.max_players,
    )
    yield


app = FastAPI(title="storm-api", lifespan=lifespan)
app.add_middleware(TimingBodyLimitMiddleware)


@app.exception_handler(redis.RedisError)
@app.exception_handler(json.JSONDecodeError)
async def unexpected_error(_request: Request, exc: Exception):
    """One log line per unexpected error; the body stays JSON (FR-A-10, FR-A-13)."""
    logger.error("unexpected error: %s", type(exc).__name__)
    return internal_error()


def burn_cpu(ms: float) -> bytes:
    """Spend `ms` of this thread's CPU time, so every tap costs the same CPU (D-011).

    The loop still runs on `time.thread_time()`, but the work is SHA-256 hashing, which releases
    the GIL for buffers this large. The event loop thread therefore gets the GIL at once and
    `/api/health` stays fast while every worker thread burns (FR-A-01, D-051). A pure-Python spin
    held the GIL and made health wait 20 to 700 ms behind 40 busy threads.
    """
    end = time.thread_time() + ms / 1000.0
    digest = b""
    while time.thread_time() < end:
        digest = hashlib.sha256(BURN_CHUNK).digest()
    return digest


def _epoch_second() -> int:
    return int(time.time())


def sanitise_name(raw: str, bot: bool) -> str:
    """Keep [A-Za-z0-9 _-], trim, cut to 16; bots get `BOT-` once. Empty means invalid."""
    name = re.sub(r"[^A-Za-z0-9 _-]", "", raw).strip()[:NAME_MAX].strip()
    if not name:
        return ""
    if bot and not name.startswith("BOT-"):
        name = ("BOT-" + name)[:NAME_MAX]
    if name == "BOT-" or (not bot and name.startswith("BOT-")):
        return ""  # bots are always labeled, humans may not pose as bots (D-023)
    return name


def _player_color(player_id: str) -> str:
    """Colour of a known player (30 s per-pod cache); 403 if unknown (FR-A-05, FR-A-11)."""
    now = time.monotonic()
    hit = _player_cache.get(player_id)
    if hit is not None and hit[1] > now:
        return hit[0]
    raw = r.hget("storm:players", player_id)
    if raw is None:
        _player_cache.pop(player_id, None)
        raise HTTPException(status_code=403, detail="Unknown player, please join again")
    color = json.loads(raw).get("color", PALETTE[-1])
    _player_cache[player_id] = (color, now + PLAYER_CACHE_SECONDS)
    return color


def _parse_rtt(raw: str | None) -> float:
    try:
        value = float(raw) if raw is not None else 0.0
    except ValueError:
        return 0.0
    return round(value, 1) if 0.0 <= value < 600000.0 else 0.0


class JoinBody(BaseModel):
    name: str
    bot: bool = False


@app.get("/api/health")
async def health():
    return {"ok": True, "pod": settings.pod_name, "node": settings.node_name}


@app.post("/api/join")
def join(body: JoinBody):
    name = sanitise_name(body.name, body.bot)
    if not name:
        raise HTTPException(status_code=400, detail="Use letters or numbers in your name")
    if r.exists("storm:join_locked"):
        raise HTTPException(status_code=403, detail="Joining is closed by the host")  # D-057
    if r.hlen("storm:players") >= settings.max_players:
        raise HTTPException(status_code=503, detail="The game is full")
    seq = r.incr("storm:player_seq")
    player = {"name": name, "color": PALETTE[(seq - 1) % len(PALETTE)], "bot": body.bot}
    player_id = uuid.uuid4().hex[:10]
    r.hset("storm:players", player_id, json.dumps(player))
    return {"id": player_id, **player}


@app.post("/api/fire")
def fire(request: Request, x_player: str = Header(), x_last_rtt: str | None = Header(default=None)):
    t0 = request.scope["state"]["t0"]
    color = _player_color(x_player)

    rl_key = f"storm:rl:{x_player}:{_epoch_second()}"
    pipe = r.pipeline(transaction=False)
    pipe.incr(rl_key)
    pipe.expire(rl_key, 2)
    pipe.exists(f"storm:heavy:{x_player}")
    pipe.exists(f"storm:kicked:{x_player}")
    count, _, heavy_flag, kicked = pipe.execute()
    if kicked:  # removed by the host: refuse now, not when the 30 s player cache ends (D-057)
        _player_cache.pop(x_player, None)
        raise HTTPException(status_code=403, detail="Unknown player, please join again")
    if count > settings.rate_limit:
        raise HTTPException(status_code=429, detail="Slow down")

    heavy = bool(heavy_flag)
    burn_cpu(settings.work_ms * (settings.heavy_mult if heavy else 1))
    ms = round((time.perf_counter() - t0) * 1000.0, 1)

    event = {
        "v": EVENT_VERSION,
        "t": round(time.time(), 3),
        "p": x_player,
        "c": color,
        "pod": settings.pod_name,
        "node": settings.node_name,
        "ms": ms,
        "rtt": _parse_rtt(x_last_rtt),
        "h": heavy,
    }
    pipe = r.pipeline(transaction=True)
    pipe.zincrby("storm:score", settings.heavy_mult if heavy else 1, x_player)
    pipe.publish("storm:events", json.dumps(event, separators=(",", ":")))
    pipe.execute()
    return {"pod": settings.pod_name, "node": settings.node_name, "ms": ms, "heavy": heavy}


@app.post("/api/power")
def power(x_player: str = Header()):
    _player_color(x_player)
    round_id = r.get("storm:round_id") or "0"
    if not r.set(f"storm:power_used:{round_id}:{x_player}", "1", nx=True, ex=3600):
        raise HTTPException(status_code=409, detail="Power-up already used this round")
    try:
        r.set(f"storm:heavy:{x_player}", "1", ex=settings.power_seconds)
    except redis.RedisError:
        r.delete(f"storm:power_used:{round_id}:{x_player}")  # let the player try again
        raise
    return {"heavy_for_seconds": settings.power_seconds}
