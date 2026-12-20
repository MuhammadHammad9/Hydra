"""Flash-sale simulator: predict a Tap Storm round before paying for it (D-064 draft, T-048).

A discrete-time model of one round: closed-loop clients (bots and phones), per-pod CPU
limits, processor-sharing queues, the HPA with metrics lag and the D-035 behaviour, pod
start delay, node capacity (Pending pods), the worker Auto Scaling Group, and the game rule
of D-039 and D-061. Every number it prints is a MODEL OUTPUT [M], never a measurement.

Commands (standard library only; matplotlib is used for --png when installed):
  python tools/flash_sim.py run      [knobs]            one round, summary and trace
  python tools/flash_sim.py calibrate FILE [FILE ...]   fit to a tuning log or round JSON
  python tools/flash_sim.py whatif   [--knob NAME]      one knob at a time, Run A and Run B
  python tools/flash_sim.py compare  [--scenario NAME]  reactive vs prewarm vs step scaling
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import deque
from statistics import NormalDist
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

MODEL_TAG = "[M] model output, not a measurement"
GOLDEN = 0.6180339887498949
Z95 = NormalDist().inv_cdf(0.95)
SHAPE = 0.35  # lognormal sigma of tap latencies around the p95 [M]
STRATEGIES = ("reactive", "prewarm", "step")


# --------------------------------------------------------------------------- the game rule
def percentile(values, p=95, min_samples=5):
    """Same semantics as services/board/board_rules.percentile (D-039): nearest rank over the
    sorted values, index round(p/100 x (n-1)), None below `min_samples` samples."""
    n = len(values)
    if n < min_samples:
        return None
    return sorted(values)[round(p / 100 * (n - 1))]


# --------------------------------------------------------------------------- parameters
@dataclass(frozen=True)
class Params:
    """All knobs. Defaults: D-038 game constants, D-035 HPA, D-050 nodes, fitted values [M]."""

    # game (D-038, D-039, D-061)
    round_seconds: float = 150.0
    grace_seconds: float = 45.0
    threshold_ms: float = 500.0
    breach_seconds: float = 20.0
    work_ms: float = 50.0
    heavy_mult: float = 5.0
    power_seconds: float = 10.0
    rate_limit: float = 12.0
    window_s: float = 10.0
    min_samples: int = 5
    battle_only: bool = True  # D-061; the T-060 set 1 log predates it (calibrate sets False)
    stop_on_win: bool = True
    # load (PRD 12: Run A = 5 bots x 10/s; Run B adds --power)
    bots: int = 5
    rate: float = 10.0
    max_in_flight: int = 3  # tools/bots.py default
    humans: int = 0  # phones: 100 ms loop (10/s), one tap in flight (T-034)
    power: bool = False
    power_times: tuple = ()  # explicit absolute power-up times (s since Start), one per client
    load_start: float = 2.0  # s after Start when the clients begin
    load_duration: float = 150.0  # bots --duration (power-up drawn in [10, duration-20])
    # pods (k8s/20-api.yaml, k8s/30-hpa.yaml, D-012, D-035)
    pod_request: float = 0.25
    pod_limit: float = 0.5
    min_pods: int = 2
    max_pods: int = 10
    start_pods: int = 0  # 0 = min_pods
    target: float = 0.50
    tolerance: float = 0.10
    hpa_period: float = 15.0
    hpa_phase: float = 7.5  # where the 15 s sync falls relative to Start (random in reality)
    metrics_lag: float = 37.5  # [M] fitted on T-060 set 1: scrape + window + HPA read
    metrics_window: float = 15.0
    pod_ready_delay: float = 15.0  # [M] fitted on T-060 set 1: decision to Ready
    up_percent: float = 100.0
    up_pods: int = 4
    down_window: float = 60.0
    down_pods: int = 2
    # nodes (D-050 t3.small, D-013, D-014, PRD 15.4)
    nodes: int = 2  # server + one worker
    node_cpu: float = 2.0
    node_alloc: float = 1.93  # allocatable CPU per node (k3s reserves a little) [M]
    system_requests: float = 0.40  # Redis 100m, board 100m, CoreDNS, metrics-server [M]
    node_api_cpu: float = 1.8  # CPU per node the API pods can really use (PRD 15.1) [M]
    system_use: float = 0.30  # CPU used by everything that is not the API [M]
    asg_max_workers: int = 3
    asg_target: float = 0.60
    tt_datapoints: int = 3  # target tracking: 3 one-minute points above target (PRD 15.4)
    step_datapoints: int = 1  # step policy: one one-minute point
    step_big: float = 0.80  # step policy adds 2 workers at or above this CPU
    node_boot_s: float = 150.0  # launch + k3s join + Ready (PRD 15.4: 1 + 1-2 min) [M]
    image_pull_s: float = 10.0  # extra start time for a pod on a fresh node [M]
    # latency curve (fitted, [M])
    base_factor: float = 2.8  # p95 / WORK_MS on a lightly loaded pod (CFS throttling)
    curve: float = 0.145  # growth with rho / (1 - rho) below saturation
    spread: float = 1.4  # p95 / mean in the saturated closed loop (the fitted latency factor)
    noise: float = 0.0  # lognormal sigma on latency per step (0 = deterministic)
    # strategy
    strategy: str = "reactive"
    prewarm_pods: int = 8  # prewarm: minReplicas raised before Start
    prewarm_nodes: int = 0  # prewarm: workers scheduled to be Ready at Start
    prewarm_lead: float = 300.0  # s the prewarmed capacity is paid for before Start
    # cost (D-061 [M])
    cost_per_hour: float = 0.10
    node_cost_per_hour: float = 0.026
    # simulation
    dt: float = 0.5
    seed: int = 1
    randomize: bool = False  # draw hpa_phase per seed (whatif uses it)
    max_samples_per_step: int = 20


PRD_DESIGN = {"pod_ready_delay": 25.0, "metrics_lag": 15.0, "spread": 1.0}  # PRD 15.2 guesses

KNOBS = {  # the PRD 15.3 knobs (plus GRACE_SECONDS, PRD 15.2) and the values whatif sweeps
    "work_ms": (35, 40, 50, 60, 70),
    "heavy_mult": (3, 4, 5, 6),
    "threshold_ms": (400, 500, 600, 700, 800),
    "breach_seconds": (10, 15, 20, 25, 30),
    "max_pods": (6, 8, 10, 12),
    "grace_seconds": (45, 55, 60, 65, 75),  # PRD 15.2 point 3: lag longer than planned
}


@dataclass
class Pod:
    state: str  # pending, starting, ready
    ready_at: float = math.inf
    ready_since: float = math.inf


@dataclass
class Result:
    params: Params
    rows: list = field(default_factory=list)
    winner: str | None = None
    winner_at: float | None = None
    first_scaleup_s: float | None = None
    time_to_capacity_s: float | None = None
    peak_ready: int = 0
    peak_pending: int = 0
    peak_nodes: int = 0
    first_node_s: float | None = None  # first extra worker Ready
    p95_at_60: float | None = None
    max_battle_p95: float | None = None
    breach_max: float = 0.0
    cost: float = 0.0

    def summary(self) -> dict:
        d = {k: v for k, v in asdict(self).items() if k not in ("params", "rows")}
        d["cost"] = round(self.cost, 4)
        d["breach_max"] = round(self.breach_max, 1)
        return d

    def at(self, t: float) -> dict | None:
        """The last row at or before t."""
        best = None
        for r in self.rows:
            if r["t"] <= t + 1e-9:
                best = r
            else:
                break
        return best


# --------------------------------------------------------------------------- the model
def latency_p95(p: Params, active: list, capacity: float):
    """(p95_ms, served_rate, rho) for active clients [(rate, in_flight, cpu_s_per_tap), ...].

    Closed loop with processor sharing: at most sum(in_flight) taps are in the pods. Below
    saturation every client gets its rate; at saturation client i is served k_i x C / (S x w_i)
    taps per second, so a powered-up client gets fewer (longer) taps. The p95 is the heavy
    tap's latency when heavy taps are at least 5 % of the served taps, else the normal one.
    """
    if not active or capacity <= 0:
        return None, 0.0, 0.0
    w = p.work_ms / 1000.0
    demand = sum(r * wi for r, _, wi in active)
    slots = sum(k for _, k, _ in active)
    rho = demand / capacity
    if rho < 1.0:
        rates = [r for r, _, _ in active]
    else:
        rates = [k * capacity / (slots * wi) for _, k, wi in active]
    served = sum(rates)
    heavy = sum(x for x, (_, _, wi) in zip(rates, active) if wi > w * 1.001)
    w95 = w * (p.heavy_mult if served and heavy / served >= 0.05 else 1.0)
    closed = p.spread * w95 * slots / capacity  # every slot full, processor sharing
    if rho < 1.0:
        p95 = min(w95 * (p.base_factor + p.curve * rho / (1.0 - rho)), closed)
    else:
        p95 = max(closed, w95 * p.base_factor)
    return p95 * 1000.0, served, rho


def _clients(p: Params, rng: random.Random):
    """(start, power_at, in_flight, rate) per client; bots first, then phones."""
    out = []
    n = p.bots + p.humans
    for i in range(n):
        bot = i < p.bots
        power_at = None
        if p.power_times:
            power_at = p.power_times[i] if i < len(p.power_times) else None
        elif p.power:
            lo, hi = 10.0, p.load_duration - 20.0
            if hi < lo:
                lo, hi = p.load_duration * 0.2, p.load_duration * 0.8
            power_at = p.load_start + rng.uniform(lo, hi)
        k = p.max_in_flight if bot else 1
        rate = min(p.rate if bot else 10.0, p.rate_limit)  # above the limit: cheap 429s
        out.append((p.load_start, power_at, k, rate))
    return out


def simulate(p: Params) -> Result:
    rng = random.Random(p.seed)
    if p.randomize:
        p = replace(p, hpa_phase=rng.uniform(0, p.hpa_period))
    res = Result(params=p)
    dt = p.dt
    steps = int(round(p.round_seconds / dt))
    hpa_every = max(1, int(round(p.hpa_period / dt)))
    hpa_off = int(round(p.hpa_phase / dt)) % hpa_every
    clients = _clients(p, rng)
    min_pods = p.min_pods
    extra_nodes = 0
    if p.strategy == "prewarm":
        min_pods = max(min_pods, min(p.prewarm_pods, p.max_pods))
        extra_nodes = p.prewarm_nodes
    elif p.strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {p.strategy!r}")
    start = max(p.start_pods or p.min_pods, min_pods)
    pods = [Pod("ready", 0.0, -1e9) for _ in range(start)]
    nodes_ready = p.nodes + extra_nodes
    nodes_booting: list[float] = []
    util_hist: deque = deque()  # (t, per-pod utilisation of the request)
    node_hist: list = []  # (t, node CPU fraction)
    recs: deque = deque([(-dt, start)])  # the HPA held `start` pods before Start
    samples: deque = deque()  # (t, ms) of served taps
    breach_since = None
    carry = 0.0
    phase_off = rng.random()
    asg_over = 0
    start_ready = start
    noise_rng = random.Random(p.seed * 7919 + 17)
    res.cost = extra_nodes * p.node_cost_per_hour * p.prewarm_lead / 3600.0

    for i in range(steps + 1):
        t = i * dt
        # nodes that finished booting
        for b in list(nodes_booting):
            if b <= t:
                nodes_booting.remove(b)
                nodes_ready += 1
        _schedule(p, pods, nodes_ready, t)
        for x in pods:
            if x.state == "starting" and x.ready_at <= t:
                x.state, x.ready_since = "ready", t
        ready = sum(1 for x in pods if x.state == "ready")
        pending = sum(1 for x in pods if x.state == "pending")

        # load
        w = p.work_ms / 1000.0
        active = []
        for c_start, power_at, k, rate in clients:
            if t < c_start or t >= c_start + p.load_duration:
                continue
            heavy = power_at is not None and power_at <= t < power_at + p.power_seconds
            active.append((rate, k, w * (p.heavy_mult if heavy else 1.0)))
        offered = sum(r for r, _, _ in active)
        demand = sum(r * wi for r, _, wi in active)
        capacity = min(ready * p.pod_limit, nodes_ready * p.node_api_cpu)
        p95_model, served, rho = latency_p95(p, active, capacity)
        if p95_model is not None and p.noise > 0:
            p95_model *= math.exp(noise_rng.gauss(0.0, p.noise))
        used = min(demand, capacity) if offered else 0.0
        per_pod = used / ready if ready else 0.0
        util_hist.append((t, per_pod / p.pod_request))
        while util_hist and util_hist[0][0] < t - p.metrics_lag - p.metrics_window - dt:
            util_hist.popleft()
        node_frac = min(1.0, (used + p.system_use) / (nodes_ready * p.node_cpu))
        node_hist.append((t, node_frac))
        if res.time_to_capacity_s is None and offered and t >= p.load_start and rho < 1.0:
            res.time_to_capacity_s = t

        # served taps become latency samples (stratified quantiles, rotated each step)
        if p95_model is not None:
            carry += served * dt
            m = min(int(carry), p.max_samples_per_step)
            carry -= int(carry)
            phase_off = (phase_off + GOLDEN) % 1.0
            for j in range(m):
                u = min((j + phase_off) / m, 0.999)
                z = NormalDist().inv_cdf(u)
                samples.append((t, p95_model * math.exp(SHAPE * (z - Z95))))
        while samples and samples[0][0] <= t - p.window_s:
            samples.popleft()

        # the board's p95 and the breach counter (board_rules.Game.update, D-061)
        battle = t >= p.grace_seconds
        if battle and p.battle_only:
            window = [ms for (st, ms) in samples if st >= p.grace_seconds]
        else:
            window = [ms for (_, ms) in samples]
        p95 = percentile(window, 95, p.min_samples)
        if p95 is not None and p95 >= p.threshold_ms and battle:
            breach_since = breach_since if breach_since is not None else t
            res.breach_max = max(res.breach_max, t - breach_since)
            if t - breach_since >= p.breach_seconds and res.winner is None:
                res.winner, res.winner_at = "players", t
        else:
            breach_since = None
        if battle and p95 is not None:
            res.max_battle_p95 = max(res.max_battle_p95 or 0.0, p95)
        if res.p95_at_60 is None and t >= 60.0:
            res.p95_at_60 = p95

        # HPA (D-012, D-035): sync every hpa_period
        if i % hpa_every == hpa_off and t > 0:
            _hpa(p, pods, t, util_hist, recs, min_pods)
            _schedule(p, pods, nodes_ready, t)

        # worker ASG: one CloudWatch datapoint per minute
        if i > 0 and i % int(round(60.0 / dt)) == 0 and p.asg_max_workers > p.nodes - 1:
            minute = [f for (tt, f) in node_hist if tt > t - 60.0]
            cpu = sum(minute) / len(minute)
            workers = nodes_ready + len(nodes_booting) - 1
            asg_over = asg_over + 1 if cpu > p.asg_target else 0
            add = 0
            if not nodes_booting:
                if p.strategy == "step" and asg_over >= p.step_datapoints:
                    add = 2 if cpu >= p.step_big else 1
                elif p.strategy != "step" and asg_over >= p.tt_datapoints:
                    add = max(1, math.ceil(workers * cpu / p.asg_target) - workers)
            add = min(add, p.asg_max_workers - workers)
            for _ in range(max(0, add)):
                nodes_booting.append(t + p.node_boot_s)
            if add > 0:
                asg_over = 0

        res.cost += (
            p.cost_per_hour + p.node_cost_per_hour * (nodes_ready + len(nodes_booting) - 2)
        ) * (dt / 3600.0)
        res.peak_ready = max(res.peak_ready, ready)
        pending = sum(1 for x in pods if x.state == "pending")  # after this step's HPA sync
        res.peak_pending = max(res.peak_pending, pending)
        if res.first_node_s is None and nodes_ready > p.nodes + extra_nodes:
            res.first_node_s = t
        res.peak_nodes = max(res.peak_nodes, nodes_ready)
        if res.first_scaleup_s is None and ready > start_ready:
            res.first_scaleup_s = t
        res.rows.append(
            {
                "t": t,
                "phase": "battle" if battle else "warmup",
                "ready": ready,
                "desired": len(pods),
                "pending": pending,
                "nodes": nodes_ready,
                "demand": round(demand, 3),
                "capacity": round(capacity, 3),
                "rho": round(rho, 3),
                "p95": None if p95 is None else round(p95),
                "breach": 0.0 if breach_since is None else round(t - breach_since, 1),
            }
        )
        if res.winner is not None and p.stop_on_win:
            break
    if res.winner is None:
        res.winner, res.winner_at = "cloud", min(p.round_seconds, steps * dt)
    return res


def _schedule(p: Params, pods: list, nodes_ready: int, t: float) -> None:
    """Place pending pods while the nodes' allocatable CPU covers their requests."""
    slots = int((nodes_ready * p.node_alloc - p.system_requests) // p.pod_request)
    base_slots = int((p.nodes * p.node_alloc - p.system_requests) // p.pod_request)
    placed = sum(1 for x in pods if x.state != "pending")
    for x in pods:
        if x.state == "pending" and placed < slots:
            fresh = placed >= base_slots  # lands on a new node: the image must be pulled
            x.state = "starting"
            x.ready_at = t + p.pod_ready_delay + (p.image_pull_s if fresh else 0.0)
            placed += 1


def _hpa(p: Params, pods: list, t: float, util_hist, recs, min_pods: int) -> None:
    """One HPA sync. Pods without a fresh metric count as 0 % when scaling up (Kubernetes)."""
    lo, hi = t - p.metrics_lag - p.metrics_window, t - p.metrics_lag
    seen = [u for (tt, u) in util_hist if lo <= tt <= hi]
    current = len(pods)
    if not seen:
        return
    util = sum(seen) / len(seen)
    known = sum(1 for x in pods if x.state == "ready" and x.ready_since <= hi)
    if known == 0:
        return
    ratio = util / p.target
    if abs(ratio - 1.0) <= p.tolerance:
        desired = current
    elif ratio > 1.0:
        desired = max(current, math.ceil(known * util / p.target - 1e-9))
    else:
        missing = current - known
        desired = math.ceil((known * util + missing * p.target) / p.target - 1e-9)
    desired = max(min_pods, min(p.max_pods, desired))
    recs.append((t, desired))
    while recs and recs[0][0] <= t - p.down_window:
        recs.popleft()
    if desired > current:
        limit = current + max(math.ceil(current * p.up_percent / 100.0), p.up_pods)
        for _ in range(min(desired, limit) - current):
            pods.append(Pod("pending"))
    else:
        stabilised = max(d for (_, d) in recs)
        remove = min(p.down_pods, current - max(stabilised, min_pods))
        for _ in range(max(0, remove)):
            for state in ("pending", "starting", "ready"):
                victim = next((x for x in pods if x.state == state), None)
                if victim is not None:
                    pods.remove(victim)
                    break


# --------------------------------------------------------------------------- evidence parsing
RUN_RE = re.compile(r"^# run (\d+) \((\w)\)")
ROW_RE = re.compile(
    r"^\s*t=\s*(\d+)\s+(\w+)\s+p95=(None|\d+)\s+breach=([\d.]+)\s+pods=(\d+)", re.ASCII
)
RESULT_RE = re.compile(r"^RESULT\s+(.*)$")


@dataclass
class ObservedRun:
    name: str
    kind: str  # A, B or J (round JSON)
    samples: list  # (t, phase, p95 or None, ready pods or None)
    winner: str | None = None
    first_scaleup_s: float | None = None
    p95_at_60s: float | None = None
    peak_pods: int | None = None
    bots: int = 5
    humans: int = 0
    power: bool = False
    end_s: float | None = None

    @property
    def start_pods(self):
        pods = [s[3] for s in self.samples if s[3] is not None]
        return pods[0] if pods else None

    def load_onset(self, work_ms: float) -> float:
        """First sample whose p95 shows real load (>= 1.5 x WORK_MS), minus one sample gap."""
        prev = 0.0
        for t, _, p95, _ in self.samples:
            if p95 is not None and p95 >= 1.5 * work_ms:
                return max(0.0, prev)
            prev = t
        return 0.0


def _num(v):
    if v in (None, "None", ""):
        return None
    try:
        return float(v)
    except ValueError:
        return v


def parse_tuning_log(text: str, name: str = "log") -> list:
    """Parse the evidence/T-060-tune-set1.log format into ObservedRun objects."""
    runs, cur = [], None
    for line in text.splitlines():
        m = RUN_RE.match(line)
        if m:
            cur = ObservedRun(f"{name}#run{m.group(1)}", m.group(2), [])
            cur.power = cur.kind == "B"
            runs.append(cur)
            continue
        m = ROW_RE.match(line)
        if m and cur is not None:
            p95 = None if m.group(3) == "None" else float(m.group(3))
            cur.samples.append((float(m.group(1)), m.group(2), p95, int(m.group(5))))
            continue
        m = RESULT_RE.match(line)
        if m and cur is not None:
            kv = dict(part.split("=", 1) for part in m.group(1).split() if "=" in part)
            cur.winner = kv.get("winner")
            cur.first_scaleup_s = _num(kv.get("first_scaleup_s"))
            cur.p95_at_60s = _num(kv.get("p95_at_60s"))
            pk = _num(kv.get("peak_pods"))
            cur.peak_pods = int(pk) if pk is not None else None
            cur.end_s = _num(kv.get("end_s"))
    return runs


def parse_round_json(obj: dict, name: str = "round") -> ObservedRun:
    """A saved round (services/board/app.py result_object); scaling_timeline is optional."""
    timeline = {int(r[0]): int(r[1]) for r in obj.get("scaling_timeline") or [] if len(r) >= 2}
    grace = (obj.get("settings") or {}).get("grace_seconds", 45)
    samples = []
    for row in obj.get("p95_ms_over_time") or []:
        t, p95 = float(row[0]), row[1]
        phase = "battle" if t >= grace else "warmup"
        samples.append((t, phase, None if p95 is None else float(p95), timeline.get(int(t))))
    if samples and samples[0][3] is None and timeline:
        first = min(timeline)
        samples[0] = (*samples[0][:3], timeline[first])
    run = ObservedRun(name, "J", samples, winner=obj.get("winner"))
    run.peak_pods = obj.get("peak_ready_pods")
    run.bots = int(obj.get("bots") or 0)
    run.humans = int(obj.get("humans") or 0)
    run.end_s = obj.get("duration_s")
    if run.start_pods is None:
        run.samples = [(*s[:3], None) for s in samples]
    return run


def load_observed(path: str) -> list:
    text = Path(path).read_text(encoding="utf-8")
    if path.lower().endswith(".json"):
        return [parse_round_json(json.loads(text), Path(path).stem)]
    return parse_tuning_log(text, Path(path).stem)


# --------------------------------------------------------------------------- calibration
def params_for(obs: ObservedRun, base: Params) -> Params:
    """Simulation settings that reproduce an observed run's load and start state."""
    over = {
        "load_start": obs.load_onset(base.work_ms),
        "start_pods": obs.start_pods or base.min_pods,
        "power": obs.power,
        "seed": int(re.sub(r"\D", "", obs.name[-3:]) or 1),
        "stop_on_win": False,  # compare the whole observed trajectory; the winner is the first
    }
    if obs.kind == "J":
        over.update(bots=obs.bots, humans=obs.humans)
    else:
        over.update(bots=5, humans=0, rate=10.0, battle_only=False)  # set 1 predates D-061
    return replace(base, **over)


def fit_error(obs: ObservedRun, res: Result) -> dict:
    """RMS pod error, RMS log p95 error, first scale-up error, winner match."""
    pod_err, p95_err = [], []
    for t, _, p95, pods in obs.samples:
        row = res.at(t)
        if row is None:
            continue
        if pods is not None:
            pod_err.append(row["ready"] - pods)
        if p95 is not None and row["p95"] is not None:
            p95_err.append(math.log(max(row["p95"], 1) / max(p95, 1)))
    rms = lambda xs: math.sqrt(sum(x * x for x in xs) / len(xs)) if xs else 0.0  # noqa: E731
    up = None
    if obs.first_scaleup_s is not None and res.first_scaleup_s is not None:
        up = res.first_scaleup_s - obs.first_scaleup_s
    return {
        "pods_rms": rms(pod_err),
        "p95_rms_log": rms(p95_err),
        "p95_pct": (math.exp(rms(p95_err)) - 1) * 100,
        "scaleup_err": up,
        "winner_ok": obs.winner is None or obs.winner == res.winner,
    }


def fair_runs(runs: list, base: Params, include_all: bool = False):
    """(kept, skipped-with-reason). Fair = starts at min pods with a detectable load onset."""
    kept, skipped = [], []
    for r in runs:
        if r.start_pods not in (None, base.min_pods) and not include_all:
            skipped.append(
                (r, f"started with {r.start_pods} pods (unfair, not from {base.min_pods})")
            )
            continue
        onset = r.load_onset(base.work_ms)
        if r.first_scaleup_s is not None and r.first_scaleup_s < onset + 5 and not include_all:
            skipped.append(
                (r, f"scale-up at {r.first_scaleup_s:g} s before the load onset {onset:g} s")
            )
            continue
        light = sum(1 for t, _, p95, _ in r.samples if p95 is not None and t < onset)
        if light >= 3 and not include_all:
            skipped.append(
                (r, f"light unknown load for {light} samples before the onset {onset:g} s")
            )
            continue
        kept.append(r)
    return kept, skipped


def _objective(runs, base, **over):
    total, errs = 0.0, []
    for r in runs:
        res = simulate(replace(params_for(r, base), **over))
        e = fit_error(r, res)
        errs.append(e)
        total += e["pods_rms"] + 2.0 * e["p95_rms_log"] + (0 if e["winner_ok"] else 1.0)
    return total / max(1, len(runs)), errs


def calibrate(runs: list, base: Params = Params(), quick: bool = False) -> dict:
    """Small grid search: (pod_ready_delay, metrics_lag) first, then the latency factor."""
    base = replace(base, dt=1.0)
    delays = (10, 20, 30, 40) if quick else (5, 10, 15, 20, 25, 30, 35, 40, 50)
    lags = (15, 30, 45) if quick else (0, 7.5, 15, 22.5, 30, 37.5, 45, 52.5)
    spreads = (1.0, 1.1, 1.2) if quick else tuple(round(0.7 + 0.05 * k, 2) for k in range(17))
    before, before_errs = _objective(runs, base, **PRD_DESIGN)
    grid = []
    for d in delays:
        for lag in lags:
            score, _ = _objective(runs, base, pod_ready_delay=d, metrics_lag=lag)
            grid.append((round(score, 9), d, lag))
    grid.sort()
    _, d, lag = grid[0]
    near = [(gd, gl) for (sc, gd, gl) in grid if sc <= grid[0][0] * 1.05 + 1e-9]
    best_s = (math.inf, None)
    for s in spreads:
        score, _ = _objective(runs, base, pod_ready_delay=d, metrics_lag=lag, spread=s)
        if score < best_s[0] - 1e-9:
            best_s = (score, s)
    final, errs = _objective(runs, base, pod_ready_delay=d, metrics_lag=lag, spread=best_s[1])
    return {
        "pod_ready_delay": d,
        "metrics_lag": lag,
        "spread": best_s[1],
        "near_best": near,
        "score_before": before,
        "score_after": final,
        "errors_before": before_errs,
        "errors": errs,
    }


# --------------------------------------------------------------------------- what-if
def run_a(base: Params) -> Params:
    return replace(base, bots=5, rate=10.0, humans=0, power=False, power_times=())


def run_b(base: Params) -> Params:
    return replace(run_a(base), power=True)


def outcome_probs(base: Params, trials: int = 12) -> dict:
    """Share of seeded trials the cloud wins Run A and the players win Run B, and the chance
    the PRD 15.3 stopping rule holds: Run A cloud 3 of 3 and Run B players 2 or more of 4."""
    a_cloud = b_players = 0
    for s in range(1, trials + 1):
        common = dict(seed=s, randomize=True, noise=max(base.noise, 0.10))
        a_cloud += simulate(replace(run_a(base), **common)).winner == "cloud"
        b_players += simulate(replace(run_b(base), **common)).winner == "players"
    pa, pb = a_cloud / trials, b_players / trials
    p_b2 = sum(math.comb(4, k) * pb**k * (1 - pb) ** (4 - k) for k in range(2, 5))
    return {"p_a_cloud": pa, "p_b_players": pb, "p_rule": pa**3 * p_b2}


def whatif(base: Params, knob: str, values=None, trials: int = 12) -> list:
    """Sweep ONE knob; every other parameter stays as in `base`."""
    if knob not in KNOBS:
        raise ValueError(f"unknown knob {knob!r}; choose from {', '.join(KNOBS)}")
    rows = []
    for v in values or KNOBS[knob]:
        p = replace(base, **{knob: type(getattr(base, knob))(v)})
        changed = [f.name for f in fields(Params) if getattr(p, f.name) != getattr(base, f.name)]
        assert changed in ([], [knob]), changed  # one knob at a time (PRD 15.3)
        a = simulate(run_a(p))
        b = simulate(run_b(p))
        rows.append({"knob": knob, "value": v, "a": a, "b": b, **outcome_probs(p, trials)})
    return rows


# --------------------------------------------------------------------------- scenarios
SCENARIOS = {
    "A": lambda b: run_a(b),
    "B": lambda b: run_b(b),
    "finale": lambda b: replace(
        b,
        bots=100,
        rate=2.0,
        humans=0,
        power=False,
        max_pods=20,
        round_seconds=600.0,
        load_duration=600.0,
        stop_on_win=False,
        prewarm_pods=14,
        prewarm_nodes=1,
    ),
}


def compare(base: Params, scenario: str) -> list:
    p = SCENARIOS[scenario](base)
    return [(s, simulate(replace(p, strategy=s))) for s in STRATEGIES]


# --------------------------------------------------------------------------- output
def _f(v, fmt="{:.0f}"):
    return "-" if v is None else fmt.format(v)


def print_summary(res: Result, out=print) -> None:
    s = res.summary()
    out(f"{MODEL_TAG}")
    out(
        f"winner={s['winner']} at {_f(s['winner_at'])} s  "
        f"first scale-up {_f(s['first_scaleup_s'])} s  "
        f"time to capacity {_f(s['time_to_capacity_s'])} s"
    )
    out(
        f"peak ready pods {s['peak_ready']}  peak pending {s['peak_pending']}  peak nodes "
        f"{s['peak_nodes']}  p95 at 60 s {_f(s['p95_at_60'])} ms  max battle p95 "
        f"{_f(s['max_battle_p95'])} ms  longest breach {s['breach_max']} s"
    )
    out(f"cost estimate for the round ${s['cost']:.4f} (COST_PER_HOUR and NODE_COST, D-061 [M])")


def print_trace(res: Result, every: float = 5.0, out=print) -> None:
    out(f"{'t':>5} {'phase':7} {'ready':>5} {'want':>4} {'pend':>4} {'nodes':>5} "
        f"{'demand':>6} {'cap':>5} {'p95':>6} {'breach':>6}")  # fmt: skip
    for r in res.rows:
        if abs(r["t"] / every - round(r["t"] / every)) < 1e-9:
            out(
                f"{r['t']:5.0f} {r['phase']:7} {r['ready']:5d} {r['desired']:4d} {r['pending']:4d}"
                f" {r['nodes']:5d} {r['demand']:6.2f} {r['capacity']:5.2f} {_f(r['p95']):>6}"
                f" {r['breach']:6.1f}"
            )


def save_png(path: str, series: list, title: str) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed; no figure written")
        return False
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
    for label, res in series:
        t = [r["t"] for r in res.rows]
        ax1.step(t, [r["ready"] for r in res.rows], where="post", label=label)
        ax2.plot(t, [r["p95"] if r["p95"] is not None else float("nan") for r in res.rows])
    p = series[0][1].params
    ax1.set_ylabel("ready API pods")
    ax1.legend(fontsize=8)
    ax1.set_title(title, fontsize=10)
    ax2.axhline(p.threshold_ms, color="#888", ls="--", lw=1)
    ax2.axvline(p.grace_seconds, color="#d98a1d", ls=":", lw=1)
    ax2.set_ylabel("board p95 (ms)")
    ax2.set_xlabel("seconds since Start")
    fig.text(0.5, 0.005, MODEL_TAG, ha="center", fontsize=8, color="#555")
    plt.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"figure written: {path}")
    return True


# --------------------------------------------------------------------------- CLI
def _add_knobs(ap: argparse.ArgumentParser) -> None:
    g = ap.add_argument_group("model knobs (defaults: D-038, D-035, fitted [M])")
    for f in fields(Params):
        if f.name in ("power_times",):
            continue
        flag = "--" + f.name.replace("_", "-")
        if f.type in ("bool", bool):
            g.add_argument(flag, dest=f.name, action=argparse.BooleanOptionalAction, default=None)
        else:
            kind = {"int": int, "float": float, "str": str}.get(str(f.type), float)
            g.add_argument(flag, dest=f.name, type=kind, default=None, metavar="V")


def _params(ns) -> Params:
    over = {
        f.name: getattr(ns, f.name) for f in fields(Params) if getattr(ns, f.name, None) is not None
    }
    if over.get("strategy") not in (None, *STRATEGIES):
        raise SystemExit(f"--strategy must be one of {', '.join(STRATEGIES)}")
    return replace(Params(), **over)


def cmd_run(ns) -> int:
    res = simulate(_params(ns))
    print_summary(res)
    if ns.trace:
        print_trace(res)
    if ns.png:
        save_png(ns.png, [(res.params.strategy, res)], "flash_sim run")
    return 0


def cmd_calibrate(ns) -> int:
    base = _params(ns)
    runs = [r for path in ns.files for r in load_observed(path)]
    kept, skipped = fair_runs(runs, base, ns.all)
    print(f"{MODEL_TAG}: calibration against {len(runs)} observed runs")
    for r, why in skipped:
        print(f"  skip {r.name} ({r.kind}): {why}")
    if not kept:
        print("no fair run to fit")
        return 1
    fit = calibrate(kept, base, quick=ns.quick)
    print(
        f"fitted pod_ready_delay={fit['pod_ready_delay']} s  metrics_lag={fit['metrics_lag']} s  "
        f"spread (latency factor)={fit['spread']}"
    )
    print(
        "objective with the PRD 15.2 guesses (start 25 s, lag 15 s) "
        f"{fit['score_before']:.3f} -> fitted {fit['score_after']:.3f}"
    )
    near = fit["near_best"]
    sums = sorted({d + lag for d, lag in near})
    print(
        f"{len(near)} (delay, lag) pairs score within 5 % of the best; delay + lag in "
        f"{sums[0]:g}..{sums[-1]:g} s (the data pins the sum better than each part)"
    )
    print(f"{'run':24} {'kind':4} {'start':>5} {'onset':>5} {'pods rms':>8} {'p95 err %':>9} "
          f"{'scale-up err s':>14} {'winner':>8}")  # fmt: skip
    for r, e0, e in zip(kept, fit["errors_before"], fit["errors"]):
        print(
            f"{r.name:24} {r.kind:4} {_f(r.start_pods):>5} {r.load_onset(base.work_ms):5.0f} "
            f"{e['pods_rms']:8.2f} {e['p95_pct']:9.0f} {_f(e['scaleup_err'], '{:+.0f}'):>14} "
            f"{'match' if e['winner_ok'] else 'MISS':>8}  (PRD guesses: pods {e0['pods_rms']:.2f}, "
            f"p95 {e0['p95_pct']:.0f} %)"
        )
    return 0


def cmd_whatif(ns) -> int:
    base = _params(ns)
    knobs = [ns.knob] if ns.knob else list(KNOBS)
    print(f"{MODEL_TAG}. Run A = 5 bots x 10/s; Run B = Run A + power-ups. One knob at a time.")
    print(f"Stopping rule (PRD 15.3): Run A cloud 3/3 and Run B players >= 2/4. {ns.trials} "
          "seeded trials per value; P(rule) = P(A cloud)^3 x P(B players >= 2 of 4).")  # fmt: skip
    best = []
    for knob in knobs:
        values = (
            [float(v) if "." in v else int(v) for v in ns.values.split(",")] if ns.values else None
        )
        rows = whatif(base, knob, values, ns.trials)
        print(f"\n{knob} (current {getattr(base, knob):g})")
        print(f"{'value':>7} {'Run A':>8} {'A p95@60':>8} {'Run B':>8} {'B breach':>8} "
              f"{'P(A cloud)':>10} {'P(B players)':>12} {'P(rule)':>8}")  # fmt: skip
        for r in rows:
            print(
                f"{r['value']:>7g} {r['a'].winner:>8} {_f(r['a'].p95_at_60):>8} {r['b'].winner:>8} "
                f"{r['b'].breach_max:8.1f} {r['p_a_cloud']:10.2f} {r['p_b_players']:12.2f} "
                f"{r['p_rule']:8.2f}"
            )
        top = max(rows, key=lambda r: (r["p_rule"], -abs(r["value"] - getattr(base, knob))))
        best.append(top)
    rec = max(best, key=lambda r: r["p_rule"])
    print(
        f"\nRecommendation {MODEL_TAG}: set {rec['knob']}={rec['value']:g} "
        f"(P(rule) {rec['p_rule']:.2f}); confirm on AWS with Run A x3 and Run B x4 (T-060)."
    )
    if ns.png and rec:
        save_png(ns.png, [("Run A", rec["a"]), ("Run B", rec["b"])],
                 f"whatif {rec['knob']}={rec['value']:g}")  # fmt: skip
    return 0


def cmd_compare(ns) -> int:
    base = _params(ns)
    rows = compare(base, ns.scenario)
    print(f"{MODEL_TAG}: scenario {ns.scenario}, three scaling strategies")
    print(
        f"{'strategy':9} {'winner':>8} {'cap. at':>7} {'1st up':>6} {'peak pods':>9} "
        f"{'pending':>7} {'nodes':>5} {'node+ at':>8} {'p95@60':>6} {'breach':>6} {'cost $':>7}"
    )
    for s, r in rows:
        print(
            f"{s:9} {r.winner:>8} {_f(r.time_to_capacity_s):>7} {_f(r.first_scaleup_s):>6} "
            f"{r.peak_ready:9d} {r.peak_pending:7d} {r.peak_nodes:5d} {_f(r.first_node_s):>8} "
            f"{_f(r.p95_at_60):>6} "
            f"{r.breach_max:6.1f} {r.cost:7.4f}"
        )
    if ns.png:
        save_png(ns.png, rows, f"compare: scenario {ns.scenario}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate one round")
    r.add_argument("--trace", action="store_true", help="print a row every 5 s")
    r.add_argument("--png", help="write a figure (needs matplotlib)")
    c = sub.add_parser("calibrate", help="fit the model to tuning logs or round JSON")
    c.add_argument("files", nargs="+")
    c.add_argument("--all", action="store_true", help="also simulate unfair runs from their start")
    c.add_argument("--quick", action="store_true", help="coarse grid")
    w = sub.add_parser("whatif", help="sweep one knob at a time")
    w.add_argument("--knob", choices=list(KNOBS))
    w.add_argument("--values", help="comma-separated values (with --knob)")
    w.add_argument("--trials", type=int, default=12)
    w.add_argument("--png")
    k = sub.add_parser("compare", help="reactive vs prewarm vs step scaling")
    k.add_argument("--scenario", choices=list(SCENARIOS), default="A")
    k.add_argument("--png")
    for p in (r, c, w, k):
        _add_knobs(p)
    ns = ap.parse_args(argv)
    if ns.cmd == "whatif" and ns.values and not ns.knob:
        ap.error("--values needs --knob")
    return {
        "run": cmd_run,
        "calibrate": cmd_calibrate,
        "whatif": cmd_whatif,
        "compare": cmd_compare,
    }[ns.cmd](ns)


if __name__ == "__main__":
    sys.exit(main())
