# Appendix I. Capacity model script

The script behind Figure 15.1. It is a simple second-by-second model of demand, pod count and a queueing-style latency formula. It is **illustrative**: its constants are guesses, it has never been compared with a real cluster, and it must never be used as proof. Run it to explore how `WORK_MS`, `HEAVY_MULT` and power-up timing interact, then trust only measurements from milestones M5 and M6.

```bash
python capacity_model.py   # prints scenario results and writes fig_capacity.png (needs matplotlib)
```

```python
"""Capacity model of the Tap Storm control loop (illustrative, NOT a measurement).

It exists to reason about the starting values for WORK_MS, HEAVY_MULT, RATE and the HPA
settings before anything is deployed. Every constant is a design assumption (PRD ch. 15).
Run: python capacity_model.py [--png out.png]
"""

import math
import sys

DT = 1.0
WORK_S = 0.050  # WORK_MS / 1000
HEAVY = 5.0
RATE = 10.0  # taps per second per holding player (1 tap / 100 ms)
POD_REQUEST, POD_LIMIT = 0.25, 0.5
NODE_CPU_FOR_API = 3.6  # 2 x t3.medium minus Redis, board, k3s system pods
MIN_PODS, MAX_PODS = 2, 10
TARGET = 0.50
POD_READY_DELAY = 25  # s: schedule + pull + readiness
METRIC_LAG = 15  # s: metrics-server period
HPA_PERIOD = 15
DOWN_WINDOW = 60
P95_FACTOR = 3.0  # p95 ~ 3 x mean response time (assumption)
LAT_CAP_MS = 5000


def run(
    players=5,
    power_times=(),
    seconds=150,
    steady=True,
    work_s=WORK_S,
    heavy=HEAVY,
    max_pods=MAX_PODS,
):
    ready = MIN_PODS
    starting = []  # ready_at times
    hist_util, desired_hist = [], []
    out = []
    for t in range(int(seconds / DT)):
        # pods that finished starting
        for r in list(starting):
            if r <= t:
                starting.remove(r)
                ready += 1
        # demand in CPU-seconds per second
        heavy_players = sum(1 for pt in power_times if pt <= t < pt + 10)
        d = (players - heavy_players) * RATE * work_s + heavy_players * RATE * work_s * heavy
        cap = min(ready * POD_LIMIT, NODE_CPU_FOR_API)
        rho = d / cap if cap else 9
        use_per_pod = min(d / ready, POD_LIMIT, NODE_CPU_FOR_API / ready)
        util = use_per_pod / POD_REQUEST
        hist_util.append(util)
        if rho < 0.97:
            p95 = min(LAT_CAP_MS, P95_FACTOR * work_s * 1000 / (1 - rho))
        else:
            p95 = LAT_CAP_MS
        # HPA decision
        if t > 0 and t % HPA_PERIOD == 0:
            lagged = hist_util[max(0, t - METRIC_LAG - HPA_PERIOD) : max(1, t - METRIC_LAG + 1)]
            u = sum(lagged) / len(lagged)
            current = ready + len(starting)
            desired = math.ceil(current * u / TARGET) if abs(u / TARGET - 1) > 0.1 else current
            desired = max(MIN_PODS, min(max_pods, desired))
            desired_hist.append((t, desired))
            if desired > current:
                add = min(desired - current, max(current, 4))
                for _ in range(add):
                    starting.append(t + POD_READY_DELAY)
            else:
                window = [dv for (tt, dv) in desired_hist if tt > t - DOWN_WINDOW]
                target_n = max(window) if window else desired
                if target_n < current:
                    remove = min(2, current - target_n)
                    ready = max(MIN_PODS, ready - remove)
        out.append((t, ready, d, rho, p95))
    return out


def summarize(name, rows, threshold=500, warm=45, need=20):
    run_len, best, wins = 0, 0, None
    for t, ready, d, rho, p95 in rows:
        if t >= warm and p95 >= threshold:
            run_len += 1
            best = max(best, run_len)
            if run_len >= need and wins is None:
                wins = t
        else:
            run_len = 0
    peak = max(r[1] for r in rows)
    worst = max(r[4] for r in rows)
    verdict = f"PLAYERS win at t={wins}" if wins else "cloud wins"
    print(
        f"{name:34s} peak pods {peak:2d}  max p95 {worst:6.0f} ms  "
        f"longest breach {best:3d} s  -> {verdict}"
    )


SCENARIOS = {
    "A 5 steady, no power-ups": dict(players=5),
    "B 5 steady + staggered power-ups": dict(players=5, power_times=(60, 70, 80, 90, 100)),
    "C 5 steady + 2 power-ups at once": dict(players=5, power_times=(70, 70)),
    "D B with HEAVY=3": dict(players=5, power_times=(60, 70, 80, 90, 100), heavy=3.0),
    "E B with WORK=35 ms, HEAVY=4": dict(
        players=5, power_times=(60, 70, 80, 90, 100), work_s=0.035, heavy=4.0
    ),
}

if __name__ == "__main__":
    results = {k: run(**v) for k, v in SCENARIOS.items()}
    for k, rows in results.items():
        summarize(k, rows)
    if "--png" in sys.argv:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        path = sys.argv[sys.argv.index("--png") + 1]
        fig, axes = plt.subplots(2, 2, figsize=(9.2, 5.2), sharex=True)
        for col, key in enumerate(("A 5 steady, no power-ups", "B 5 steady + staggered power-ups")):
            rows = results[key]
            t = [r[0] for r in rows]
            axes[0][col].step(t, [r[1] for r in rows], color="#1d4f8c")
            axes[0][col].set_ylabel("ready pods")
            axes[0][col].set_ylim(0, 11)
            axes[0][col].set_title(key, fontsize=9.5)
            axes[1][col].plot(t, [min(r[4], 3000) for r in rows], color="#c85050")
            axes[1][col].axhline(500, color="#888", ls="--", lw=1)
            axes[1][col].axvline(45, color="#d98a1d", ls=":", lw=1)
            axes[1][col].set_ylabel("model p95 (ms, cap 3000)")
            axes[1][col].set_xlabel("seconds since Start")
        note = (
            "Illustrative model of the design, not measured data. "
            "Orange dotted line = end of warmup (45 s)."
        )
        fig.text(0.5, 0.005, note, ha="center", fontsize=8, color="#555")
        plt.tight_layout(rect=(0, 0.02, 1, 1))
        fig.savefig(path, dpi=150)
```
