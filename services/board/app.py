"""storm-board: rules engine, snapshots, SSE, host actions, results (PRD 4, 8, 9.4, 10.2 to 10.6).

One replica. All state is mutated on the event loop thread; blocking clients (Kubernetes, boto3)
run through `asyncio.to_thread` and return plain data. Never logs per request or per event.

The projector page, its stream and every host action need an admin login (D-056); the game
feed, awards and session tally make a round feel like a match (D-058).
"""

import asyncio
import hmac
import http.client
import io
import ipaddress
import json
import logging
import os
import pathlib
import secrets
import time
import urllib.request
import zlib
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
from urllib.parse import urlsplit

import redis.asyncio as aioredis
from fastapi import FastAPI, Header, Request
from fastapi.exceptions import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse

from admin_auth import (
    COOKIE,
    LOCAL_ONLY_SALT,
    SESSION_SECONDS,
    LoginLimiter,
    Sessions,
    parse_hash,
    verify_password,
)
from board_cluster import map_cluster, read_cluster  # noqa: F401
from board_incidents import IncidentTracker
from board_rules import BANNER_S, MIN_SAMPLES, Game, percentile  # noqa: F401

logger = logging.getLogger("storm.board")

WINDOW_S = 10.0
SNAPSHOT_S = 0.25
CLUSTER_POLL_S = 2.0
PLAYER_REFRESH_S = 0.5
CREW_PUSH_S = 0.5
SLOW_EVERY = 4  # /events?slow=1 (the console) gets one snapshot per second
CREW_MAX = 250  # of MAX_PLAYERS 300: 50 places stay free for people (D-065)
PLAYERS_MAX = 300  # MAX_PLAYERS of the API (D-038)
CREW_RATES = {"calm": 4, "normal": 8, "hard": 10}  # taps per second per bot
CREW_PALETTE = ("#ff4d4d", "#4dabff", "#ffd24d", "#4dff88", "#c44dff", "#ff944d")
KEEPALIVE_S = 15.0
QUEUE_SIZE = 4
PENDING_DOTS_MAX = 400
DOTS_PER_SNAPSHOT = 60
SPARK_LEN = 60
LEADERS = 5  # D-040
RANK_SCAN = 1000  # scores read per refresh for live ranks; MAX_PLAYERS is 300
FEED_LEN = 6
FEED_REPEAT_S = {"lead": 5.0, "pending": 20.0, "scale": 2.0, "incident": 5.0, "healed": 5.0}
JOINED_LEN = 24
STATS_MAX = 2000
HISTORY_LEN = 20
ANNOUNCE_S = 20.0
ANNOUNCE_MAX = 80
AUDIT_LEN = 50
BODY_MAX = 2048
TAP_MILESTONES = (1000, 5000, 10000, 25000, 50000, 100000)
TIMELINE_MAX = 400  # scaling_timeline rows in a saved round, one per second at most (D-063)
KICK_BLOCK_S = 60  # the API refuses a kicked player at once instead of after its 30 s cache
STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"


@dataclass(frozen=True)
class Settings:
    redis_url: str = "redis://redis:6379/0"
    k8s_mode: bool = True
    namespace: str = "storm"
    round_seconds: int = 75  # 15 s warm-up and 60 s battle (D-066)
    grace_seconds: int = 15
    breach_seconds: int = 40  # D-068
    threshold_ms: int = 500
    host_key: str = ""
    admin_password_hash: str = ""
    results_bucket: str = ""
    aws_region: str = "us-east-1"
    cost_per_hour: float = 0.10  # [M] 2 x t3.small + ALB + EBS + IPv4 in us-east-1 (D-050, D-053)
    node_cost_per_hour: float = 0.026  # [M] one more t3.small worker + its IPv4 address (D-061)
    public_url: str = ""
    game_title: str = "Tap Storm"
    work_ms: int = 50
    heavy_mult: int = 5
    power_seconds: int = 10
    instance_type: str = "t3.small"  # D-050
    bots_url: str = ""  # the bot crew pod (D-065); empty turns the admin's bots off
    # Hops allowed to vouch for X-Forwarded-For: the private ranges of the VPC, pods and Docker.
    trusted_proxies: tuple = ()  # filled by load_settings (D-073)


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


# Private ranges: the VPC (10.0.0.0/16), k3s pods and services (10.42/10.43), Docker (172.16/12)
# and loopback. No visitor reaches the ALB from one of these, so they are proxies, never players.
DEFAULT_TRUSTED_PROXIES = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8,::1/128,fc00::/7"


def parse_trusted_proxies(raw: str) -> tuple:
    try:
        return tuple(ipaddress.ip_network(x.strip()) for x in raw.split(",") if x.strip())
    except ValueError as exc:
        raise ValueError(
            f"TRUSTED_PROXIES must be a comma-separated list of CIDRs: {exc}"
        ) from None


def load_settings(env=None) -> Settings:
    """Read every tuning value once; invalid values and a missing HOST_KEY raise (FR-G-12)."""
    env = os.environ if env is None else env
    mode = (env.get("K8S_MODE") or "on").lower()
    if mode not in ("on", "off"):
        raise ValueError(f"K8S_MODE must be 'on' or 'off', got {mode!r}")
    host_key = env.get("HOST_KEY") or ""
    if not host_key:
        raise ValueError("HOST_KEY is required (create the Secret, see k8s/secrets.md)")
    admin_hash = (env.get("ADMIN_PASSWORD_HASH") or "").strip()
    if not admin_hash:
        raise ValueError(
            "ADMIN_PASSWORD_HASH is required: make one with `python admin_auth.py hash` "
            "and put it in the Secret (k8s/secrets.md)"
        )
    try:
        parse_hash(admin_hash)
    except ValueError as exc:
        raise ValueError(f"ADMIN_PASSWORD_HASH is not valid: {exc}") from None
    if mode == "on" and admin_hash.split("$")[2] == LOCAL_ONLY_SALT:
        raise ValueError(
            "ADMIN_PASSWORD_HASH is the local-only hash from docker-compose.yml, whose password "
            "is public: make your own with `python admin_auth.py hash` (k8s/secrets.md)"
        )
    try:
        cost = float(env.get("COST_PER_HOUR") or Settings.cost_per_hour)
        node_cost = float(env.get("NODE_COST_PER_HOUR") or Settings.node_cost_per_hour)
    except ValueError:
        raise ValueError("COST_PER_HOUR and NODE_COST_PER_HOUR must be numbers") from None
    if cost < 0 or node_cost < 0:
        raise ValueError("COST_PER_HOUR and NODE_COST_PER_HOUR must not be negative")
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
        admin_password_hash=admin_hash,
        results_bucket=env.get("RESULTS_BUCKET") or "",
        aws_region=env.get("AWS_REGION") or d.aws_region,
        cost_per_hour=cost,
        node_cost_per_hour=node_cost,
        public_url=env.get("PUBLIC_URL") or "",
        game_title=env.get("GAME_TITLE") or d.game_title,
        work_ms=_int(env, "WORK_MS", d.work_ms),
        heavy_mult=_int(env, "HEAVY_MULT", d.heavy_mult),
        power_seconds=_int(env, "POWER_SECONDS", d.power_seconds),
        instance_type=env.get("INSTANCE_TYPE") or d.instance_type,
        bots_url=(env.get("BOTS_URL") or "").rstrip("/"),
        trusted_proxies=parse_trusted_proxies(env.get("TRUSTED_PROXIES", DEFAULT_TRUSTED_PROXIES)),
    )


def clean_announcement(raw: str) -> str:
    """Printable characters only, whitespace folded, at most 80 characters (shown as text)."""
    text = "".join(ch if ch.isprintable() else " " for ch in raw)
    return " ".join(text.split())[:ANNOUNCE_MAX]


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
        # live ranks for the phones (D-058): player id -> (rank, score), best first in rank_list
        self.ranks, self.rank_list = {}, []
        self.frozen = None  # (ranks, rank_list) at OVER, like the leaderboard (D-020)
        # the game feed and the lobby wall (D-058)
        self.feed = deque(maxlen=FEED_LEN)
        self.feed_seq = 0
        self._feed_at = {}
        self.joined = deque(maxlen=JOINED_LEN)
        self.crew = []  # ids of the admin's bots (D-065)
        self.crew_level, self.crew_power, self._crew_loaded = "normal", True, False
        self.crew_online, self.crew_report = False, {}
        self._known_ids = None  # player ids at the last refresh; None until the first one
        # per-round statistics from the event stream: id -> [taps, points, heavy points,
        # slowest reply in ms, taps while the breach counter ran]
        self.stats = {}
        self.round_taps = 0
        self._milestone = 0
        self._powered = set()
        self._peak_nodes = 0
        self._pending_before = 0
        self._last_leader = None
        self.awards, self.award_ids, self.totals = None, {}, None
        # session history across rounds (Redis list storm:history, D-058)
        self.history, self._history_loaded, self._history_out = [], False, []
        # admin state (D-057)
        self.locked = False
        self.announce = None  # (text, shown until)
        self.audit = deque(maxlen=AUDIT_LEN)
        # incident timeline and scaling timeline (D-063); only fed in K8S_MODE=on
        self.incidents = IncidentTracker()
        self.timeline = []
        self._timeline_second = -1

    def log_error(self, where, error):
        """Log an error once when it starts or changes, and once when it clears (17.2, D-030)."""
        if self._logged.get(where) == error:
            return
        if error is None:
            logger.info("%s recovered", where)
        else:
            logger.error("%s failed: %s", where, error)
        self._logged[where] = error

    def audit_log(self, action, client, ok=True, now=None):
        """Admin actions are rare, so each one is logged and kept for the console (D-056)."""
        now = time.time() if now is None else now
        self.audit.appendleft({"t": round(now, 1), "action": action, "client": client, "ok": ok})
        logger.info("admin %s %s from %s", action, "ok" if ok else "refused", client)

    def push_feed(self, kind, text, color=None, now=None):
        """One line of the game feed. Kinds that can flap are limited to one line per few s."""
        now = time.time() if now is None else now
        gap = FEED_REPEAT_S.get(kind)
        if gap is not None and now - self._feed_at.get(kind, -1e9) < gap:
            return
        self._feed_at[kind] = now
        self.feed_seq += 1
        self.feed.append({"id": self.feed_seq, "k": kind, "t": text, "c": color})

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
        if self.game.start is not None and self.game.winner is None:
            self._count(row[2], row[1], row[4], now)

    def _count(self, pid, ms, heavy, now):
        """Per-round player statistics for the awards; scores themselves stay in Redis."""
        st = self.stats.get(pid)
        if st is None:
            if len(self.stats) >= STATS_MAX or not isinstance(pid, str):
                return
            st = self.stats[pid] = [0, 0, 0, 0.0, 0]
        points = self.s.heavy_mult if heavy else 1
        st[0] += 1
        st[1] += points
        st[3] = max(st[3], ms)
        if self.game.breach_since is not None:
            st[4] += 1
        if heavy:
            st[2] += points
            rec = self.players.get(pid)
            if pid not in self._powered and rec is not None:
                self._powered.add(pid)
                name = rec.get("name", "?")
                self.push_feed("power", f"{name} hit OVERDRIVE", rec.get("color"), now)
        self.round_taps += 1
        goal = TAP_MILESTONES[self._milestone] if self._milestone < len(TAP_MILESTONES) else None
        if goal is not None and self.round_taps >= goal:
            self.push_feed("milestone", f"{goal:,} taps! Keep pushing", now=now)
            self._milestone += 1

    async def refresh_players(self):
        raw = await self.r.hgetall("storm:players")
        players = {}
        for pid, value in raw.items():
            try:
                players[pid] = json.loads(value)
            except ValueError:
                logger.warning("skipping a corrupt player record")
        self._note_joins(players)
        self.players = players
        self.player_count = len(self.players)
        self.crew = [pid for pid, rec in players.items() if rec.get("crew")]
        await self._load_crew()
        # A score with no player record is not ranked: after Reset players or a kick an API pod
        # may still score a deleted player for a short while.
        top = await self.r.zrevrange("storm:score", 0, RANK_SCAN - 1, withscores=True)
        known = [(pid, int(score)) for pid, score in top if pid in players]
        self.rank_list = known
        self.ranks = {pid: (i + 1, score) for i, (pid, score) in enumerate(known)}
        if self.game.frozen_leaders is None:
            self.leaders = [self._leader(pid, score) for pid, score in known[:LEADERS]]
        self.locked = bool(await self.r.exists("storm:join_locked"))
        await self._sync_history()

    def _note_joins(self, players):
        if self._known_ids is None:  # first read after a start: fill the wall, announce nothing
            for pid, rec in list(players.items())[-JOINED_LEN:]:
                self.joined.appendleft((pid, self._chip(rec)))
        else:
            new = [pid for pid in players if pid not in self._known_ids]
            for pid in new[-JOINED_LEN:]:
                self.joined.appendleft((pid, self._chip(players[pid])))
            if new and self.game.phase(time.time()) in ("warmup", "battle"):
                rec = players[new[0]]
                more = f" and {len(new) - 1} more" if len(new) > 1 else ""
                text = f"{rec.get('name', '?')}{more} joined the fight"
                self.push_feed("join", text, rec.get("color"))
        self._known_ids = set(players)

    @staticmethod
    def _chip(rec):
        return {
            "n": rec.get("name", "?"),
            "c": rec.get("color", "#f5f5f5"),
            "b": bool(rec.get("bot")),
        }

    async def _sync_history(self):
        if not self._history_loaded:
            rows = []
            for item in await self.r.lrange("storm:history", 0, HISTORY_LEN - 1):
                try:
                    rows.append(json.loads(item))
                except ValueError:
                    logger.warning("skipping a corrupt history record")
            self.history = (self.history + rows)[:HISTORY_LEN]  # rounds that ended before the read
            self._history_loaded = True
        while self._history_out:
            rec = self._history_out[0]
            pipe = self.r.pipeline(transaction=True)
            pipe.lpush("storm:history", json.dumps(rec, separators=(",", ":")))
            pipe.ltrim("storm:history", 0, HISTORY_LEN - 1)
            await pipe.execute()
            self._history_out.pop(0)

    def tally(self):
        wins = [h.get("winner") for h in self.history]
        return {"players": wins.count("players"), "cloud": wins.count("cloud"), "rounds": len(wins)}

    def _leader(self, pid, score):
        rec = self.players.get(pid, {})
        return {
            "name": rec.get("name", "?"),
            "color": rec.get("color", "#f5f5f5"),
            "bot": bool(rec.get("bot")),
            "score": int(score),
        }

    def on_cluster(self, data, now):
        """One successful Kubernetes read: update the incident timeline (D-063)."""
        for kind, text in self.incidents.observe(now, data):
            self.push_feed(kind, text, now=now)

    def _note_timeline(self, now, ready, nodes):
        g = self.game
        if not self.s.k8s_mode or g.start is None or g.winner is not None:
            return
        second = int(now - g.start)
        if second == self._timeline_second or len(self.timeline) >= TIMELINE_MAX:
            return
        self._timeline_second = second
        hpa = self.cluster.get("hpa") or {}
        nodes_ready = sum(1 for n in nodes if n.get("ready"))
        self.timeline.append([second, ready, hpa.get("desired"), nodes_ready])

    # ---- snapshot (10.2) ----------------------------------------------------------------------
    def cost_rate(self, nodes):
        """[M] Stack cost per hour: COST_PER_HOUR covers the server and one worker; each further
        ready node adds NODE_COST_PER_HOUR (D-061). An estimate until T-024 measures the rate."""
        ready = sum(1 for n in nodes if n.get("ready"))
        return self.s.cost_per_hour + max(0, ready - 2) * self.s.node_cost_per_hour

    def build_snapshot(self, now):
        events = self.events
        while events and events[0][0] < now - WINDOW_S:
            events.popleft()
        recent = [e for e in events if e[0] >= now - 2.0]
        rps = round(len(recent) / 2.0, 1)
        g = self.game
        if g.phase(now) == "battle":
            # D-061: once BATTLE starts, the rule and the display use battle taps only, so the
            # breach never starts on a window still full of warm-up latencies.
            battle_from = g.start + self.s.grace_seconds
            p95 = percentile([e[1] for e in events if e[0] >= battle_from])
        else:
            p95 = percentile([e[1] for e in events])
        self.pod_seen = {n: v for n, v in self.pod_seen.items() if v[0] >= now - 5.0}
        pod_rps = {}
        for e in recent:
            pod_rps[e[3]] = pod_rps.get(e[3], 0) + 0.5
        pods, nodes = self._pods_and_nodes(now, pod_rps)
        ready = sum(1 for p in pods if p["state"] == "ready")
        g = self.game
        peak_before = g.peak_pods
        self._note_timeline(now, ready, nodes)
        g.update(now, p95, rps, ready, self.leaders)
        phase = g.phase(now)
        if phase in ("warmup", "battle"):
            self._feed_from_cluster(now, phase, ready, peak_before, pods, nodes)
        if phase == "over" and self.awards is None and g.winner is not None:
            self._finish_round(now)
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
        cost_rate = self.cost_rate(nodes)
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
            "cost": round(max(0.0, end - began) / 3600 * cost_rate, 4),
            "cost_rate": round(cost_rate, 4),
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
            # D-058: the game layer
            "feed": list(self.feed),
            "joined": [chip for _, chip in self.joined] if phase == "lobby" else [],
            "locked": self.locked,
            "announce": self.announcement(now),
            "awards": self.awards if phase == "over" else None,
            "totals": self.totals if phase == "over" else None,
            "tally": self.tally(),
            # D-063: newest incidents first, at most 5
            "incidents": self.incidents.snapshot() if self.s.k8s_mode else [],
        }
        self.latest = snap
        return snap

    def _feed_from_cluster(self, now, phase, ready, peak_before, pods, nodes):
        if ready > peak_before > 0:
            self.push_feed("scale", f"The cloud scaled up: {ready} pods ready", now=now)
        pending = sum(1 for p in pods if p["state"] == "pending")
        if pending and not self._pending_before:
            self.push_feed("pending", f"{pending} pods Pending: the machines are full", now=now)
        self._pending_before = pending
        nodes_ready = sum(1 for n in nodes if n.get("ready"))
        if nodes_ready > self._peak_nodes > 0:
            self.push_feed("node", "A new machine joined the cluster", now=now)
        self._peak_nodes = max(self._peak_nodes, nodes_ready)
        top = self.leaders[0] if self.leaders else None
        if phase == "battle" and top is not None:
            if self._last_leader is not None and top["name"] != self._last_leader:
                self.push_feed("lead", f"New leader: {top['name']}", top["color"], now)
            self._last_leader = top["name"]

    def _finish_round(self, now):
        """Freeze ranks, hand out the awards, add the round to the session history."""
        g = self.game
        self.frozen = (dict(self.ranks), list(self.rank_list))
        self.awards, self.award_ids = self._compute_awards()
        peaks = [p for _, p in g.history if p is not None]
        self.totals = {
            "taps": self.round_taps,
            "active": len(self.stats),
            "peak_p95": int(round(max(peaks))) if peaks else None,
            "peak_rps": g.peak_rps,
            "peak_pods": g.peak_pods,
        }
        mvp = next((a for a in self.awards if a["id"] == "mvp"), None)
        record = {
            "round": g.round,
            "winner": g.winner,
            "peak_pods": g.peak_pods,
            "mvp": mvp["name"] if mvp else None,
            "at": int(now),
        }
        self.history.insert(0, record)
        del self.history[HISTORY_LEN:]
        self._history_out.append(record)

    def _compute_awards(self):
        """Four awards; humans first, a labeled bot only if no human earned one (D-023, D-058)."""
        ranks = self.frozen[0] if self.frozen else self.ranks
        stats = self.stats
        board = [
            ("mvp", "MVP", "Most points", {p: sc for p, (_, sc) in ranks.items()}, "{:,} pts"),
            ("crusher", "Cloud Crusher", "Slowest reply caused",
             {p: int(st[3]) for p, st in stats.items()}, "{:,} ms"),
            ("overdrive", "Overdrive", "Most power-up points",
             {p: st[2] for p, st in stats.items()}, "{:,} pts"),
            ("clutch", "Clutch", "Most taps while the cloud was breaking",
             {p: st[4] for p, st in stats.items()}, "{:,} taps"),
        ]  # fmt: skip
        awards, ids = [], {}
        for aid, title, what, values, fmt in board:
            pid = self._best(values)
            if pid is None:
                continue
            rec = self.players[pid]
            ids[aid] = pid
            top = max(v for p, v in values.items() if p in self.players)
            if values[pid] < top:  # a labeled bot did more: say whose best it is
                what += " (people)"
            awards.append({
                "id": aid, "title": title, "what": what, "name": rec.get("name", "?"),
                "color": rec.get("color", "#f5f5f5"), "bot": bool(rec.get("bot")),
                "value": fmt.format(values[pid]),
            })  # fmt: skip
        return awards, ids

    def _best(self, values):
        def best(want_bot):
            rows = [
                (v, p) for p, v in values.items()
                if v > 0 and p in self.players and bool(self.players[p].get("bot")) == want_bot
            ]  # fmt: skip
            return max(rows, key=lambda r: (r[0], r[1]))[1] if rows else None

        return best(False) or best(True)

    def announcement(self, now):
        if self.announce is None or self.announce[1] <= now:
            return None
        return self.announce[0]

    def _pods_and_nodes(self, now, pod_rps):
        if self.s.k8s_mode and (self.cluster["pods"] or not self.k8s_error):
            pods = [
                {
                    **{k: v for k, v in p.items() if k != "restarts"},
                    "rps": pod_rps.get(p["name"], 0),
                }
                for p in self.cluster["pods"]
            ]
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

    def lite(self, player=None):
        """The phone poll (9.5). With a known `X-Player` it adds that player's rank (D-058)."""
        s = self.latest
        if s is None:  # before the first snapshot tick: a lobby default, no state is touched
            s = {"phase": "lobby", "time_left": None, "winner": None, "p95": None,
                 "threshold": self.s.threshold_ms, "round": self.game.round, "breach": 0.0,
                 "players": self.player_count}  # fmt: skip
        keys = ("phase", "time_left", "winner", "p95", "threshold", "round", "breach", "players")
        out = {k: s[k] for k in keys}
        now = time.time()
        out["locked"] = self.locked
        out["msg"] = self.announcement(now)
        over = out["phase"] == "over"
        ranks, rank_list = self.frozen if over and self.frozen else (self.ranks, self.rank_list)
        if player and player in ranks:
            rank, score = ranks[player]
            gap = rank_list[rank - 2][1] - score + 1 if rank > 1 else None
            you = {"rank": rank, "of": len(rank_list), "score": score, "gap": gap}
            if over:
                you["awards"] = [a["title"] for a in self.awards or [] if
                                 self.award_ids.get(a["id"]) == player]  # fmt: skip
            out["you"] = you
        if over:
            out["podium"] = (self.game.frozen_leaders or [])[:3]
            out["awards"] = self.awards or []
            out["totals"] = self.totals
            out["tally"] = self.tally()
        return out

    # ---- host actions (4.2, 10.4) ----------------------------------------------------------------
    def _new_round_state(self):
        self.stats.clear()
        self._powered.clear()
        self.round_taps = self._milestone = self._peak_nodes = self._pending_before = 0
        self._last_leader = None
        self.awards, self.award_ids, self.totals, self.frozen = None, {}, None, None
        self.feed.clear()
        self.incidents.start_round()
        self.timeline, self._timeline_second = [], -1

    async def start_round(self, now):
        async with self.lock:
            # 4.2: Start leads to WARMUP only from LOBBY or OVER. A second projector tab or a
            # double click must not restart a running round (D-054); Reset round comes first.
            if self.game.phase(now) in ("warmup", "battle"):
                raise HTTPException(409, "A round is already running; press Reset round first")
            round_id = await self.r.incr("storm:round_id")
            await self.r.delete("storm:score")
            self.leaders = []
            self.ranks, self.rank_list = {}, []
            self.events.clear()
            self.spark.clear()
            self._new_round_state()
            self.game.start_round(now, round_id)
            return {"round": round_id, "seconds": self.s.round_seconds}

    async def reset_round(self):
        async with self.lock:
            self.game.reset()
            self._new_round_state()
            return {"reset": True}

    async def reset_players(self):
        async with self.lock:
            await self.r.delete("storm:players", "storm:score", "storm:history")
            self.players, self.player_count, self.leaders = {}, 0, []
            self.crew = []
            self.ranks, self.rank_list = {}, []
            self.joined.clear()
            self._known_ids = set()
            self.history, self._history_out = [], []
            self.game.reset()
            self._new_round_state()
            return {"reset": True, "players": 0}

    async def set_locked(self, locked: bool):
        if locked:
            await self.r.set("storm:join_locked", "1")
        else:
            await self.r.delete("storm:join_locked")
        self.locked = locked
        return {"locked": locked}

    async def kick(self, pid: str):
        raw = await self.r.hget("storm:players", pid)
        if raw is None:
            raise HTTPException(404, "No such player")
        try:
            name = json.loads(raw).get("name", "?")
        except ValueError:
            name = "?"
        pipe = self.r.pipeline(transaction=True)
        pipe.hdel("storm:players", pid)
        pipe.zrem("storm:score", pid)
        pipe.delete(f"storm:heavy:{pid}")
        pipe.set(f"storm:kicked:{pid}", "1", ex=KICK_BLOCK_S)
        await pipe.execute()
        self.players.pop(pid, None)
        self.player_count = len(self.players)
        self.stats.pop(pid, None)
        kept = [(p, chip) for p, chip in self.joined if p != pid]  # off the lobby wall too
        self.joined.clear()
        self.joined.extend(kept)
        if self._known_ids is not None:
            self._known_ids.discard(pid)
        self.rank_list = [(p, sc) for p, sc in self.rank_list if p != pid]
        self.ranks = {p: (i + 1, sc) for i, (p, sc) in enumerate(self.rank_list)}
        if self.game.frozen_leaders is None:
            self.leaders = [self._leader(p, sc) for p, sc in self.rank_list[:LEADERS]]
        return {"kicked": name}

    async def player_list(self):
        raw = await self.r.hgetall("storm:players")
        scores = dict(await self.r.zrevrange("storm:score", 0, RANK_SCAN - 1, withscores=True))
        rows = []
        for pid, value in raw.items():
            try:
                rec = json.loads(value)
            except ValueError:
                continue
            rows.append({
                "id": pid, "name": rec.get("name", "?"), "color": rec.get("color", "#f5f5f5"),
                "bot": bool(rec.get("bot")), "score": int(scores.get(pid, 0)),
            })  # fmt: skip
        rows.sort(key=lambda r: (-r["score"], r["name"].lower()))
        humans = sum(1 for r in rows if not r["bot"])
        return {"players": rows, "count": len(rows), "humans": humans, "locked": self.locked}

    async def set_bots(self, count: int, level: str, power: bool):
        """Make the admin's crew exactly `count` labeled bots (D-023, D-065)."""
        async with self.lock:
            crew = {}
            raw = await self.r.hgetall("storm:players")
            for pid, value in raw.items():
                try:
                    rec = json.loads(value)
                except ValueError:
                    continue
                if rec.get("crew"):
                    crew[pid] = rec
            count = min(count, max(0, PLAYERS_MAX - (len(raw) - len(crew))))  # people come first
            names = {rec["name"] for rec in crew.values()}
            pipe = self.r.pipeline(transaction=True)
            number = 0
            while len(crew) < count:
                number += 1
                name = f"BOT-crew-{number:03d}"
                if name in names:
                    continue
                pid = secrets.token_hex(5)
                color = CREW_PALETTE[number % len(CREW_PALETTE)]
                crew[pid] = {"name": name, "color": color, "bot": True, "crew": True}
                pipe.hset("storm:players", pid, json.dumps(crew[pid]))
            for pid in sorted(crew, key=lambda p: crew[p]["name"])[count:]:
                pipe.hdel("storm:players", pid)
                pipe.zrem("storm:score", pid)
                pipe.delete(f"storm:heavy:{pid}")
            pipe.set("storm:crew", json.dumps({"level": level, "power": power}))
            await pipe.execute()
            self.crew_level, self.crew_power, self._crew_loaded = level, power, True
        await self.refresh_players()
        return self.bots_status()

    async def _load_crew(self):
        """The admin's last choice of speed and power-ups, once after a board start."""
        if self._crew_loaded:
            return
        try:
            saved = json.loads(await self.r.get("storm:crew") or "{}")
        except ValueError:
            saved = {}
        if saved.get("level") in CREW_RATES:
            self.crew_level, self.crew_power = saved["level"], saved.get("power") is True
        self._crew_loaded = True

    def bots_status(self):
        return {
            "enabled": bool(self.s.bots_url),
            "online": self.crew_online,
            "count": len(self.crew),
            "max": CREW_MAX,
            "level": self.crew_level,
            "power": self.crew_power,
            "sent": self.crew_report.get("sent", 0),
            "failed": self.crew_report.get("failed", 0),
        }

    def bots_plan(self, now):
        return {
            "bots": self.crew,
            "rate": CREW_RATES[self.crew_level],
            "power": self.crew_power,
            "phase": self.game.phase(now),
            "round": self.game.round,
            "battle_s": self.s.round_seconds - self.s.grace_seconds,
        }

    def set_announcement(self, text: str, now: float):
        text = clean_announcement(text)
        self.announce = (text, now + ANNOUNCE_S) if text else None
        return {"announce": text or None, "seconds": ANNOUNCE_S if text else 0}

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
            # D-063: self-healing measured live, and the two scaling loops second by second
            "incidents": self.incidents.round_list() if s.k8s_mode else [],
            "scaling_timeline": [list(row) for row in self.timeline],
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


async def gzip_frames(frames):
    """Compress a live stream, flushing each frame so it leaves at once (D-067).

    Snapshots repeat most of their text, so one compressor per stream shrinks them several times.
    On a slow or distant link, plain frames queued up and reached the projector seconds late.
    """
    packer = zlib.compressobj(6, zlib.DEFLATED, 31)
    async for frame in frames:
        yield packer.compress(frame) + packer.flush(zlib.Z_SYNC_FLUSH)


async def every_nth(frames, n):
    """Pass everything except snapshots, of which only every nth goes through."""
    count = 0
    async for frame in frames:
        if frame.startswith(b"data:"):
            count += 1
            if count % n != 1:
                continue
        yield frame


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
        else:
            try:  # a fault in the incident timeline must never look like a Kubernetes outage
                b.on_cluster(data, time.time())
                b.log_error("incident timeline", None)
            except Exception as exc:
                b.log_error("incident timeline", type(exc).__name__)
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


def post_plan(url: str, plan: dict) -> dict:
    request = urllib.request.Request(
        f"{url}/plan",
        data=json.dumps(plan, separators=(",", ":")).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=2) as resp:
        return json.loads(resp.read())


async def crew_loop(b: Board):
    """Send the crew plan to the bot pod; the bots stop by themselves if this stops (D-065)."""
    while b.s.bots_url:
        try:
            plan = b.bots_plan(time.time())
            b.crew_report = await asyncio.to_thread(post_plan, b.s.bots_url, plan)
            b.crew_online = True
            b.log_error("bot crew", None)
        except (OSError, ValueError, http.client.HTTPException) as exc:
            b.crew_online = False
            b.log_error("bot crew", type(exc).__name__)
        await asyncio.sleep(CREW_PUSH_S)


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


def _parse_hop(hop: str):
    """An address from one X-Forwarded-For hop, or None: brackets and a port are dropped, and an
    IPv4-mapped IPv6 address becomes the IPv4 address."""
    hop = hop.strip()
    if hop.startswith("["):  # [v6]:port
        hop = hop[1 : hop.find("]")] if "]" in hop else hop
    elif hop.count(":") == 1:  # v4:port
        hop = hop.split(":")[0]
    try:
        ip = ipaddress.ip_address(hop)
    except ValueError:
        return None
    return ip.ipv4_mapped or ip if ip.version == 6 else ip


def client_address(request: Request, trusted: tuple) -> str:
    """The visitor's address, for the audit log and the login limiter (D-073).

    Each proxy appends the address it saw to X-Forwarded-For (the ALB the visitor, Traefik the node
    or service load balancer), and the direct peer is the last hop. Reading from the right and
    skipping hops in `trusted` gives the first address no proxy of ours vouches for: entries a
    client wrote itself sit to the left of it and cannot change it. A hop that is not an address,
    or a chain that is internal all the way (Docker Compose), gives the direct peer, which a
    client cannot choose.
    """
    peer = _parse_hop(request.client.host) if request.client else None
    peer_key = str(peer) if peer else "unknown"
    if peer is None or not any(peer in net for net in trusted):
        return peer_key  # nobody we trust vouches for the header
    hops = request.headers.get("x-forwarded-for", "").split(",")[-32:]
    for raw in reversed(hops):
        if not raw.strip():
            continue
        ip = _parse_hop(raw)
        if ip is None:
            return peer_key
        if not any(ip in net for net in trusted):
            return str(ip)
    return peer_key


def same_origin(request: Request) -> bool:
    """A browser sends Origin on every POST; it must name this host (cross-site requests out)."""
    origin = request.headers.get("origin")
    if origin is None:
        return True  # curl and scripts; the cookie is SameSite=Strict and a CSRF token is needed
    return urlsplit(origin).netloc == request.headers.get("host", "")


async def small_json(request: Request) -> dict:
    """Read a JSON object of at most 2 KB (the board has no body-limit middleware)."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > BODY_MAX:
            raise HTTPException(413, "Request body too large")
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        raise HTTPException(400, "The body must be JSON") from None
    if not isinstance(data, dict):
        raise HTTPException(400, "The body must be a JSON object")
    return data


def create_app(board: Board | None = None) -> FastAPI:
    pages = {}

    @asynccontextmanager
    async def lifespan(app):
        logging.basicConfig(level=logging.INFO)
        b = app.state.board
        for name in ("play", "board", "admin"):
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
            for fn in (consume_events, poll_cluster, refresh_loop, snapshot_loop, crew_loop)
        ]
        yield
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="storm-board", lifespan=lifespan, default_response_class=NoStoreJSON)
    app.state.board = board or Board(load_settings())
    app.add_middleware(CatchAllMiddleware)
    sessions = Sessions(app.state.board.s.host_key, app.state.board.s.admin_password_hash)
    limiter = LoginLimiter()
    login_gate = asyncio.Semaphore(1)  # one slow password check at a time: CPU stays for SSE
    app.state.sessions, app.state.limiter = sessions, limiter

    def b() -> Board:
        return app.state.board

    def session_of(request: Request):
        return sessions.verify(request.cookies.get(COOKIE))

    def require_admin(request: Request, write: bool) -> str:
        """An admin session (cookie, plus a CSRF token to change anything) or, for scripts, the
        host key in the `X-Host-Key` header. The key in the query string no longer works."""
        header_key = request.headers.get("x-host-key")
        if header_key is not None:
            # Wrong keys count with wrong passwords, so the key cannot be guessed without limit.
            client, now = client_address(request, b().s.trusted_proxies), time.time()
            wait = limiter.retry_after(client, now)
            if wait:
                raise HTTPException(
                    429,
                    f"Too many wrong keys or passwords. Try again in {wait} s",
                    headers={"Retry-After": str(wait)},
                )
            if not hmac.compare_digest(header_key.encode(), b().s.host_key.encode()):
                limiter.failure(client, now)
                b().audit_log("host key", client, ok=False)
                raise HTTPException(403, "Wrong host key")
            return "key"
        session = session_of(request)
        if session is None:
            if "key" in request.query_params:
                raise HTTPException(403, "The host key no longer goes in the URL: log in at /admin")
            raise HTTPException(403, "Admin login required")
        if write:
            if not same_origin(request):
                raise HTTPException(403, "Cross-site request refused")
            if not sessions.check_csrf(session["nonce"], request.headers.get("x-csrf-token")):
                raise HTTPException(403, "Missing or wrong CSRF token: reload the page")
        return "session"

    def admin_action(request: Request, action: str):
        how = require_admin(request, write=True)
        return lambda: b().audit_log(
            f"{action} ({how})", client_address(request, b().s.trusted_proxies)
        )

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
        return Response(
            html,
            media_type="text/html",
            headers={
                "cache-control": "no-cache",
                "x-frame-options": "DENY",
                "referrer-policy": "no-referrer",
                "x-content-type-options": "nosniff",
            },
        )

    @app.get("/play")
    async def play():
        return page("play")

    @app.get("/board")
    async def board_page(request: Request):
        if session_of(request) is None:  # the projector shows the QR: admin only (D-056)
            return RedirectResponse("/admin?next=board", status_code=302)
        return page("board")

    @app.get("/admin")
    async def admin_page():
        return page("admin")

    # ---- admin login (D-056) ---------------------------------------------------------------
    def is_https(request: Request) -> bool:
        return request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"

    @app.post("/admin/login")
    async def admin_login(request: Request):
        client = client_address(request, b().s.trusted_proxies)
        if not same_origin(request):
            raise HTTPException(403, "Cross-site request refused")

        def refuse_if_locked():
            wait = limiter.retry_after(client, time.time())
            if wait:
                raise HTTPException(
                    429,
                    f"Too many failed logins. Try again in {wait} s",
                    headers={"Retry-After": str(wait)},
                )

        refuse_if_locked()
        data = await small_json(request)
        password = data.get("password")
        if not isinstance(password, str) or not password:
            raise HTTPException(400, "Enter the admin password")
        async with login_gate:
            refuse_if_locked()  # parallel guesses queue here; the limit holds for each of them
            ok = await asyncio.to_thread(verify_password, password, b().s.admin_password_hash)
            if not ok:
                limiter.failure(client, time.time())
        if not ok:
            b().audit_log("login", client, ok=False)
            raise HTTPException(401, "Wrong password")
        limiter.success(client)
        token, expires = sessions.issue()
        nonce = sessions.verify(token)["nonce"]
        resp = NoStoreJSON({"admin": True, "csrf": sessions.csrf(nonce), "expires": expires})
        resp.set_cookie(
            COOKIE,
            token,
            max_age=SESSION_SECONDS,
            httponly=True,
            samesite="strict",
            secure=is_https(request),
            path="/",
        )
        b().audit_log("login", client)
        return resp

    @app.get("/admin/session")
    async def admin_session(request: Request):
        session = session_of(request)
        if session is None:
            raise HTTPException(401, "Admin login required")
        csrf = sessions.csrf(session["nonce"])
        return {"admin": True, "csrf": csrf, "expires": session["expires"]}

    @app.post("/admin/logout")
    async def admin_logout(request: Request):
        done = admin_action(request, "logout")
        sessions.revoke(request.cookies.get(COOKIE))
        resp = NoStoreJSON({"admin": False})
        resp.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
        done()
        return resp

    # ---- public endpoints --------------------------------------------------------------------
    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.get("/lite")
    async def lite(x_player: str | None = Header(default=None)):
        return b().lite(x_player)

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
            "round_seconds": s.round_seconds,
            "grace_seconds": s.grace_seconds,
            "heavy_mult": s.heavy_mult,
            "power_seconds": s.power_seconds,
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
        require_admin(request, write=False)  # the projector stream is for the admin (D-056)
        queue = asyncio.Queue(maxsize=QUEUE_SIZE)
        slow = request.query_params.get("slow") == "1"
        packed = "gzip" in request.headers.get("accept-encoding", "").lower()
        headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        if packed:
            headers |= {"Content-Encoding": "gzip", "Vary": "Accept-Encoding"}

        async def stream():
            # Subscribe only once the body starts, so a client that vanishes first leaks nothing.
            b().subscribers.add(queue)
            if b().latest is not None:  # no blank wait for the first snapshot
                queue.put_nowait(b().encode(b().latest))
            try:
                frames = sse_stream(queue, request.is_disconnected)
                if slow:
                    frames = every_nth(frames, SLOW_EVERY)
                if packed:
                    frames = gzip_frames(frames)
                async for chunk in frames:
                    yield chunk
            finally:
                b().subscribers.discard(queue)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers=headers,
        )

    # ---- host actions: admin session + CSRF token, or the X-Host-Key header ---------------------
    @app.post("/host/start")
    async def host_start(request: Request):
        done = admin_action(request, "start")
        result = await b().start_round(time.time())
        done()
        return result

    @app.post("/host/reset")
    async def host_reset(request: Request):
        done = admin_action(request, "reset round")
        result = await b().reset_round()
        done()
        return result

    @app.post("/host/reset-players")
    async def host_reset_players(request: Request):
        done = admin_action(request, "reset players")
        result = await b().reset_players()
        done()
        return result

    @app.post("/host/save")
    async def host_save(request: Request):
        done = admin_action(request, "save results")
        result = await b().save_results(time.time())
        done()
        return result

    @app.post("/host/lock")
    async def host_lock(request: Request):
        how = require_admin(request, write=True)
        data = await small_json(request)
        if not isinstance(data.get("locked"), bool):
            raise HTTPException(400, 'Send {"locked": true} or {"locked": false}')
        result = await b().set_locked(data["locked"])
        action = "lock joining" if data["locked"] else "unlock joining"
        b().audit_log(f"{action} ({how})", client_address(request, b().s.trusted_proxies))
        return result

    @app.post("/host/kick")
    async def host_kick(request: Request):
        how = require_admin(request, write=True)
        data = await small_json(request)
        pid = data.get("id")
        if not isinstance(pid, str) or not 0 < len(pid) <= 64:
            raise HTTPException(400, "Send the player id to remove")
        result = await b().kick(pid)
        b().audit_log(
            f"kick {result['kicked']} ({how})", client_address(request, b().s.trusted_proxies)
        )
        return result

    @app.post("/host/announce")
    async def host_announce(request: Request):
        done = admin_action(request, "announce")
        data = await small_json(request)
        text = data.get("text", "")
        if not isinstance(text, str) or len(text) > 500:
            raise HTTPException(400, "Send a short text (80 characters are shown)")
        result = b().set_announcement(text, time.time())
        done()
        return result

    @app.post("/host/bots")
    async def host_bots(request: Request):
        """Set the crew: {"count": 20, "level": "normal", "power": true} (D-065)."""
        how = require_admin(request, write=True)
        data = await small_json(request)
        count, level, power = data.get("count"), data.get("level"), data.get("power")
        if type(count) is not int or not 0 <= count <= CREW_MAX:
            raise HTTPException(400, f"Choose 0 to {CREW_MAX} bots")
        if not isinstance(level, str) or level not in CREW_RATES or not isinstance(power, bool):
            raise HTTPException(400, "Send a level (calm, normal, hard) and power true or false")
        if not b().s.bots_url:
            raise HTTPException(503, "Bots are not set up on this server")
        result = await b().set_bots(count, level, power)
        b().audit_log(
            f"bots {count} {level} ({how})", client_address(request, b().s.trusted_proxies)
        )
        return result

    @app.get("/host/bots")
    async def host_bots_status(request: Request):
        require_admin(request, write=False)
        return b().bots_status()

    @app.get("/host/players")
    async def host_players(request: Request):
        require_admin(request, write=False)
        return await b().player_list()

    @app.get("/host/audit")
    async def host_audit(request: Request):
        require_admin(request, write=False)
        return {"entries": list(b().audit)}

    @app.get("/host/incidents")
    async def host_incidents(request: Request):
        """Every incident of the round, oldest first (D-063); targets are node or pod names."""
        require_admin(request, write=False)
        board = b()
        return {"incidents": board.incidents.round_list() if board.s.k8s_mode else []}

    return app


app = create_app()
