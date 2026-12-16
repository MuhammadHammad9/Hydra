"""storm-board: rules engine, snapshots, SSE, host actions, results (PRD 4, 8, 9.4, 10.2 to 10.6).

One replica. All state is mutated on the event loop thread; blocking clients (Kubernetes, boto3)
run through `asyncio.to_thread` and return plain data. Never logs per request or per event.
"""

import asyncio
import hmac
import io
import json
import logging
import os
import pathlib
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass

import redis.asyncio as aioredis
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse

from board_cluster import map_cluster, read_cluster  # noqa: F401
from board_rules import BANNER_S, MIN_SAMPLES, Game, percentile  # noqa: F401

logger = logging.getLogger("storm.board")

WINDOW_S = 10.0
SNAPSHOT_S = 0.25
CLUSTER_POLL_S = 2.0
PLAYER_REFRESH_S = 1.0
KEEPALIVE_S = 15.0
QUEUE_SIZE = 4
PENDING_DOTS_MAX = 400
DOTS_PER_SNAPSHOT = 60
SPARK_LEN = 60
LEADERS = 5  # D-040
LEADER_SCAN = 25
STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"


@dataclass(frozen=True)
class Settings:
    redis_url: str = "redis://redis:6379/0"
    k8s_mode: bool = True
    namespace: str = "storm"
    round_seconds: int = 150
    grace_seconds: int = 45
    breach_seconds: int = 20
    threshold_ms: int = 500
    host_key: str = ""
    results_bucket: str = ""
    aws_region: str = "us-east-1"
    cost_per_hour: float = 0.10  # [M] 2 x t3.small + ALB + EBS + IPv4 in us-east-1 (D-050, D-053)
    public_url: str = ""
    game_title: str = "Tap Storm"
    work_ms: int = 50
    heavy_mult: int = 5
    instance_type: str = "t3.small"  # D-050


def _int(env, name, default, minimum=1):
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}, got {value}")
    return value


def load_settings(env=None) -> Settings:
    """Read every tuning value once; invalid values and a missing HOST_KEY raise (FR-G-12)."""
    env = os.environ if env is None else env
    mode = (env.get("K8S_MODE") or "on").lower()
    if mode not in ("on", "off"):
        raise ValueError(f"K8S_MODE must be 'on' or 'off', got {mode!r}")
    host_key = env.get("HOST_KEY") or ""
    if not host_key:
        raise ValueError("HOST_KEY is required (create the Secret, see k8s/secrets.md)")
    try:
        cost = float(env.get("COST_PER_HOUR") or Settings.cost_per_hour)
    except ValueError:
        raise ValueError("COST_PER_HOUR must be a number") from None
    d = Settings
    return Settings(
        redis_url=env.get("REDIS_URL") or d.redis_url,
        k8s_mode=mode == "on",
        namespace=env.get("NAMESPACE") or d.namespace,
        round_seconds=_int(env, "ROUND_SECONDS", d.round_seconds),
        grace_seconds=_int(env, "GRACE_SECONDS", d.grace_seconds, 0),
        breach_seconds=_int(env, "BREACH_SECONDS", d.breach_seconds),
        threshold_ms=_int(env, "THRESHOLD_MS", d.threshold_ms),
        host_key=host_key,
        results_bucket=env.get("RESULTS_BUCKET") or "",
        aws_region=env.get("AWS_REGION") or d.aws_region,
        cost_per_hour=cost,
        public_url=env.get("PUBLIC_URL") or "",
        game_title=env.get("GAME_TITLE") or d.game_title,
        work_ms=_int(env, "WORK_MS", d.work_ms),
        heavy_mult=_int(env, "HEAVY_MULT", d.heavy_mult),
        instance_type=env.get("INSTANCE_TYPE") or d.instance_type,
    )


class Board:
    """Everything the background tasks share. One instance per process."""

    def __init__(self, settings: Settings, redis_client=None, cluster_reader=None, s3_factory=None):
        self.s = settings
        self.r = redis_client or aioredis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_timeout=3,
            socket_connect_timeout=3,
            health_check_interval=15,
        )
        self.cluster_reader = cluster_reader or read_cluster
        self.s3_factory = s3_factory
        self.game = Game(settings)
        self.lock = asyncio.Lock()
        self.events = deque()  # (recv_time, ms, player, pod, heavy)
        self.pending_dots = deque(maxlen=PENDING_DOTS_MAX)
        self.pod_seen = {}  # pod -> (recv_time, node), for K8S_MODE=off
        self.players = {}
        self.player_count = 0
        self.leaders = []
        self.cluster = {"pods": [], "nodes": [], "hpa": None}
        self.k8s_error = self.redis_error = None
        self._logged = {}  # loop name -> last error text logged, so an outage logs once
        self.spark = deque(maxlen=SPARK_LEN)
        self._spark_second = -1
        self.subscribers = set()
        self.boot = time.time()
        self.latest = None

    def log_error(self, where, error):
        """Log an error once when it starts or changes, and once when it clears (17.2, D-030)."""
        if self._logged.get(where) == error:
            return
        if error is None:
            logger.info("%s recovered", where)
        else:
            logger.error("%s failed: %s", where, error)
        self._logged[where] = error

    # ---- inputs -----------------------------------------------------------------------------
    def add_event(self, raw, now):
        """Take one event; a malformed one is dropped quietly and never counts as a Redis error."""
        try:
            event = json.loads(raw)
            if event.get("v") != 1:
                logger.warning("ignoring event with schema version %r", event.get("v"))
                return
            row = (now, float(event["ms"]), event["p"], event["pod"], bool(event["h"]))
            dot = {"pod": event["pod"], "c": event["c"], "h": bool(event["h"])}
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("dropped a malformed event")
            return
        self.events.append(row)
        self.pod_seen[event["pod"]] = (now, event.get("node", "local"))
        self.pending_dots.append(dot)

    async def refresh_players(self):
        raw = await self.r.hgetall("storm:players")
        players = {}
        for pid, value in raw.items():
            try:
                players[pid] = json.loads(value)
            except ValueError:
                logger.warning("skipping a corrupt player record")
        self.players = players
        self.player_count = len(self.players)
        # Read a few extra rows: after Reset players an API pod may still score a deleted player
        # for up to 30 s (its player cache), and a score with no player record is not shown.
        top = await self.r.zrevrange("storm:score", 0, LEADER_SCAN - 1, withscores=True)
        if self.game.frozen_leaders is None:
            known = [(pid, score) for pid, score in top if pid in players]
            self.leaders = [self._leader(pid, score) for pid, score in known[:LEADERS]]

    def _leader(self, pid, score):
        rec = self.players.get(pid, {})
        return {
            "name": rec.get("name", "?"),
            "color": rec.get("color", "#f5f5f5"),
            "bot": bool(rec.get("bot")),
            "score": int(score),
        }

    # ---- snapshot (10.2) ----------------------------------------------------------------------
    def build_snapshot(self, now):
        events = self.events
        while events and events[0][0] < now - WINDOW_S:
            events.popleft()
        recent = [e for e in events if e[0] >= now - 2.0]
        rps = round(len(recent) / 2.0, 1)
        p95 = percentile([e[1] for e in events])
        self.pod_seen = {n: v for n, v in self.pod_seen.items() if v[0] >= now - 5.0}
        pod_rps = {}
        for e in recent:
            pod_rps[e[3]] = pod_rps.get(e[3], 0) + 0.5
        pods, nodes = self._pods_and_nodes(now, pod_rps)
        ready = sum(1 for p in pods if p["state"] == "ready")
        g = self.game
        g.update(now, p95, rps, ready, self.leaders)
        phase = g.phase(now)
        if phase != "over":
            second = int(now)
            if second != self._spark_second:
                self._spark_second = second
                self.spark.append(p95)
        take = min(DOTS_PER_SNAPSHOT, len(self.pending_dots))
        dots = [self.pending_dots.popleft() for _ in range(take)]
        self.pending_dots.clear()
        end = g.winner_at if g.winner_at is not None else now
        began = g.start if g.start is not None else self.boot
        humans = sum(1 for p in self.players.values() if not p.get("bot"))
        snap = {
            "v": 1,
            "now": now,
            "round": g.round,
            "phase": phase,
            "time_left": g.time_left(now),
            "winner": g.winner,
            "banner_ms_left": g.banner_ms_left(now),
            "breach": round(g.breach_seconds(now) / self.s.breach_seconds, 3),
            "breach_seconds": round(g.breach_seconds(now), 1),
            "threshold": self.s.threshold_ms,
            "p95": None if p95 is None else int(round(p95)),
            "rps": rps,
            "players": self.player_count,
            "humans": humans,
            "heavy_now": len({e[2] for e in recent if e[4]}),
            "cost": round(max(0.0, end - began) / 3600 * self.s.cost_per_hour, 4),
            "hpa": self.cluster["hpa"],
            "nodes": nodes,
            "pods": pods,
            "dots": dots,
            "leaders": g.frozen_leaders if g.frozen_leaders is not None else self.leaders,
            "spark": list(self.spark),
            "peak_pods": g.peak_pods,
            "k8s": self.s.k8s_mode,
            "k8s_error": self.k8s_error,
            "redis_error": self.redis_error,
        }
        self.latest = snap
        return snap

    def _pods_and_nodes(self, now, pod_rps):
        if self.s.k8s_mode and (self.cluster["pods"] or not self.k8s_error):
            pods = [{**p, "rps": pod_rps.get(p["name"], 0)} for p in self.cluster["pods"]]
            return pods, self.cluster["nodes"]
        seen = self.pod_seen
        pods = [
            {"name": n, "node": "local", "state": "ready", "reason": None, "rps": pod_rps.get(n, 0)}
            for n in sorted(seen)
        ]
        return pods, [{"name": "local", "short": "local", "ready": True}]

    @staticmethod
    def encode(snap):
        """One SSE `data:` frame, serialised once for every client."""
        return b"data: " + json.dumps(snap, separators=(",", ":")).encode() + b"\n\n"

    def publish(self, snap):
        """Fan out to every SSE queue; a full queue drops its oldest snapshot (9.4)."""
        frame = self.encode(snap)
        for q in list(self.subscribers):
            if q.full():
                q.get_nowait()
            q.put_nowait(frame)

    def lite(self):
        s = self.latest
        if s is None:  # before the first snapshot tick: a lobby default, no state is touched
            s = {"phase": "lobby", "time_left": None, "winner": None, "p95": None,
                 "threshold": self.s.threshold_ms, "round": self.game.round, "breach": 0.0,
                 "players": self.player_count}  # fmt: skip
        keys = ("phase", "time_left", "winner", "p95", "threshold", "round", "breach", "players")
        return {k: s[k] for k in keys}

    # ---- host actions (4.2, 10.4) ----------------------------------------------------------------
    async def start_round(self, now):
        async with self.lock:
            # 4.2: Start leads to WARMUP only from LOBBY or OVER. A second projector tab or a
            # double click must not restart a running round (D-054); Reset round comes first.
            if self.game.phase(now) in ("warmup", "battle"):
                raise HTTPException(409, "A round is already running; press Reset round first")
            round_id = await self.r.incr("storm:round_id")
            await self.r.delete("storm:score")
            self.leaders = []
            self.events.clear()
            self.spark.clear()
            self.game.start_round(now, round_id)
            return {"round": round_id, "seconds": self.s.round_seconds}

    async def reset_round(self):
        async with self.lock:
            self.game.reset()
            return {"reset": True}

    async def reset_players(self):
        async with self.lock:
            await self.r.delete("storm:players", "storm:score")
            self.players, self.player_count, self.leaders = {}, 0, []
            self.game.reset()
            return {"reset": True, "players": 0}

    def result_object(self, now):
        g, s = self.game, self.s
        bots = sum(1 for p in self.players.values() if p.get("bot"))
        return {
            "schema_version": 1,
            "round": g.round,
            "winner": g.winner,
            "started_at": g.start,
            "ended_at": g.winner_at,
            "duration_s": round(g.winner_at - g.start, 1),
            "peak_ready_pods": g.peak_pods,
            "peak_requests_per_second": g.peak_rps,
            "players": self.player_count,
            "humans": self.player_count - bots,
            "bots": bots,
            "max_breach_seconds": round(g.max_breach, 1),
            "leaderboard": g.frozen_leaders or [],
            "p95_ms_over_time": g.history,
            "settings": {
                "threshold_ms": s.threshold_ms,
                "breach_seconds": s.breach_seconds,
                "grace_seconds": s.grace_seconds,
                "round_seconds": s.round_seconds,
                "work_ms": s.work_ms,
                "heavy_mult": s.heavy_mult,
                "region": s.aws_region,
                "instance_type": s.instance_type,
            },
        }

    async def save_results(self, now):
        from botocore.exceptions import BotoCoreError, ClientError

        if not self.s.results_bucket:
            raise HTTPException(400, "Results bucket is not configured")
        if self.game.phase(now) != "over":
            raise HTTPException(409, "Round is not over yet")
        body = json.dumps(self.result_object(now)).encode()
        key = f"results/round-{self.game.round}-{int(now)}.json"

        def put():
            if self.s3_factory is not None:
                s3 = self.s3_factory()
            else:
                import boto3

                s3 = boto3.client("s3", region_name=self.s.aws_region)
            s3.put_object(
                Bucket=self.s.results_bucket, Key=key, Body=body, ContentType="application/json"
            )

        try:
            await asyncio.to_thread(put)
        except ClientError as exc:
            raise HTTPException(500, exc.response.get("Error", {}).get("Code", "S3Error")) from exc
        except BotoCoreError as exc:
            raise HTTPException(500, type(exc).__name__) from exc
        return {"saved": f"s3://{self.s.results_bucket}/{key}"}


async def sse_stream(queue, is_disconnected, keepalive=KEEPALIVE_S):
    """Yield the SSE byte stream for one client (9.4)."""
    yield b"retry: 2000\n\n"
    while not await is_disconnected():
        try:
            yield await asyncio.wait_for(queue.get(), timeout=keepalive)  # a pre-encoded frame
        except TimeoutError:
            yield b": keep-alive\n\n"


# ---- background tasks (10.2): each sleeps and loops on its own, none awaits another -----------
async def consume_events(b: Board):
    while True:
        pubsub = None
        try:
            pubsub = b.r.pubsub()
            await pubsub.subscribe("storm:events")
            while True:
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                b.redis_error = None
                b.log_error("event stream", None)
                if msg is not None:
                    b.add_event(msg["data"], time.time())
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            b.redis_error = f"{type(exc).__name__}: {exc}"[:200]
            b.log_error("event stream", type(exc).__name__)
            await asyncio.sleep(1)
        finally:
            if pubsub is not None:
                try:
                    await pubsub.aclose()
                except Exception:  # closing a dead connection may fail; the loop resubscribes
                    pass


async def poll_cluster(b: Board):
    while b.s.k8s_mode:
        try:
            data = await asyncio.to_thread(b.cluster_reader, b.s)
            error = data.pop("hpa_error", None)
            if error:
                data["hpa"] = b.cluster.get("hpa")  # keep the last good HPA line
            b.cluster, b.k8s_error = data, error
            b.log_error("kubernetes read", error)
        except Exception as exc:
            b.k8s_error = f"{type(exc).__name__}: {exc}"[:200]
            b.log_error("kubernetes read", type(exc).__name__)
        await asyncio.sleep(CLUSTER_POLL_S)


async def refresh_loop(b: Board):
    while True:
        try:
            await b.refresh_players()
            b.log_error("player refresh", None)
        except Exception as exc:
            b.redis_error = f"{type(exc).__name__}: {exc}"[:200]
            b.log_error("player refresh", type(exc).__name__)
        await asyncio.sleep(PLAYER_REFRESH_S)


async def snapshot_loop(b: Board):
    while True:
        try:
            b.publish(b.build_snapshot(time.time()))
            b.log_error("snapshot", None)
        except Exception as exc:
            b.log_error("snapshot", type(exc).__name__)
        await asyncio.sleep(SNAPSHOT_S)


class CatchAllMiddleware:
    """Answer an unexpected error with one log line and a JSON 500 (FR-A-10 style, 17.2).

    FastAPI's `exception_handler(Exception)` sends the 500 but then re-raises, so uvicorn also
    prints a traceback. This pure ASGI wrapper does not re-raise. An error after the response
    started (for example in the SSE stream) can only end that response.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except asyncio.CancelledError:
            # At shutdown uvicorn waits --timeout-graceful-shutdown seconds, then cancels the
            # streams that never end on their own (open /events clients). That is the normal end
            # of an event stream, not an error: finish quietly instead of logging a traceback.
            if started and scope.get("path") == "/events":
                try:  # end the chunked body cleanly, so the client sees a closed stream
                    await send({"type": "http.response.body", "body": b"", "more_body": False})
                except Exception:  # the client may already be gone; nothing else to close
                    pass
                return
            raise
        except Exception as exc:
            logger.error("unexpected error: %s", type(exc).__name__)
            if not started:
                await NoStoreJSON({"detail": "Internal error"}, status_code=500)(
                    scope, receive, send
                )


class NoStoreJSON(JSONResponse):
    """JSON responses are never cached (9). Set per response: no middleware wraps the SSE stream."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.headers["cache-control"] = "no-store"


def create_app(board: Board | None = None) -> FastAPI:
    pages = {}

    @asynccontextmanager
    async def lifespan(app):
        logging.basicConfig(level=logging.INFO)
        b = app.state.board
        for name in ("play", "board"):
            f = STATIC_DIR / f"{name}.html"
            if f.exists():
                pages[name] = f.read_text(encoding="utf-8")
        logger.info(
            "storm-board starting round=%ds grace=%ds breach=%ds threshold=%dms k8s=%s",
            b.s.round_seconds,
            b.s.grace_seconds,
            b.s.breach_seconds,
            b.s.threshold_ms,
            b.s.k8s_mode,
        )
        tasks = [
            asyncio.create_task(fn(b))
            for fn in (consume_events, poll_cluster, refresh_loop, snapshot_loop)
        ]
        yield
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="storm-board", lifespan=lifespan, default_response_class=NoStoreJSON)
    app.state.board = board or Board(load_settings())
    app.add_middleware(CatchAllMiddleware)

    def b() -> Board:
        return app.state.board

    def require_key(key: str):
        if not hmac.compare_digest(key.encode(), b().s.host_key.encode()):
            raise HTTPException(403, "Wrong host key")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_req: Request, exc: StarletteHTTPException):
        return NoStoreJSON({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)

    @app.get("/")
    async def root():
        return RedirectResponse("/play", status_code=302)

    def page(name):
        html = pages.get(name)
        if html is None:
            raise HTTPException(404, f"The {name} page is not built yet")
        return Response(html, media_type="text/html", headers={"cache-control": "no-cache"})

    @app.get("/play")
    async def play():
        return page("play")

    @app.get("/board")
    async def board_page():
        return page("board")

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/lite")
    async def lite():
        return b().lite()

    def join_url(request: Request) -> str:
        return b().s.public_url or f"http://{request.headers.get('host', 'localhost')}/play"

    @app.get("/info")
    async def info(request: Request):
        s = b().s
        return {
            "join_url": join_url(request),
            "title": s.game_title,
            "threshold": s.threshold_ms,
            "breach_seconds": s.breach_seconds,
        }

    @app.get("/qr.svg")
    async def qr(request: Request):
        import qrcode
        import qrcode.image.svg

        img = qrcode.make(join_url(request), image_factory=qrcode.image.svg.SvgPathImage)
        buf = io.BytesIO()
        img.save(buf)
        return Response(buf.getvalue(), media_type="image/svg+xml")

    @app.get("/events")
    async def events(request: Request):
        queue = asyncio.Queue(maxsize=QUEUE_SIZE)

        async def stream():
            # Subscribe only once the body starts, so a client that vanishes first leaks nothing.
            b().subscribers.add(queue)
            if b().latest is not None:  # no blank wait for the first snapshot
                queue.put_nowait(b().encode(b().latest))
            try:
                async for chunk in sse_stream(queue, request.is_disconnected):
                    yield chunk
            finally:
                b().subscribers.discard(queue)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/host/start")
    async def host_start(key: str = Query(default="")):
        require_key(key)
        return await b().start_round(time.time())

    @app.post("/host/reset")
    async def host_reset(key: str = Query(default="")):
        require_key(key)
        return await b().reset_round()

    @app.post("/host/reset-players")
    async def host_reset_players(key: str = Query(default="")):
        require_key(key)
        return await b().reset_players()

    @app.post("/host/save")
    async def host_save(key: str = Query(default="")):
        require_key(key)
        return await b().save_results(time.time())

    return app


app = create_app()
