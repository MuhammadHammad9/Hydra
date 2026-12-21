"""Draw the report's data figures from the saved test logs and round files.

Run from the repository root:  python docs/report/make_figures.py
Inputs are the git-ignored files in evidence/; outputs go to docs/report/figures/.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "evidence"
OUT = ROOT / "docs" / "report" / "figures"
INK, GRID = "#1f2933", "#e4e7eb"
BLUE, ORANGE, GREEN, RED, GREY = "#2563eb", "#ea580c", "#16a34a", "#dc2626", "#6b7280"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.edgecolor": GREY,
        "axes.labelcolor": INK,
        "axes.titleweight": "bold",
        "axes.titlesize": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "xtick.color": INK,
        "ytick.color": INK,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
    }
)


def finale() -> None:
    rows = []
    pat = re.compile(
        r"t=(\d+) ready=(\d+) pending=(\d+) onServer=\d+ nodesReady=(\d+) .*?"
        r'srvMem=(\d+)% .*"p95":(null|\d+)'
    )
    for line in (EV / "T-061-finale3.log").read_text(encoding="utf-8").splitlines():
        m = pat.search(line)
        if m:
            t, ready, pend, nodes, mem, p95 = m.groups()
            rows.append((int(t) / 60, int(ready), int(pend), int(nodes), int(mem), p95))
    t = [r[0] for r in rows]
    fig, (a, b) = plt.subplots(2, 1, figsize=(8.6, 5.6), sharex=True, height_ratios=[3, 2])
    a.step(t, [r[1] for r in rows], where="post", color=BLUE, lw=2, label="API pods ready")
    a.step(t, [r[2] for r in rows], where="post", color=ORANGE, lw=2, label="pods Pending")
    a.set_ylabel("pods")
    a.set_title("Finale: 100 bots for 10 minutes, both scaling loops")
    a.axvspan(0, 10, color="#fef3c7", alpha=0.6, lw=0)
    a.text(0.2, a.get_ylim()[1] * 0.92, "load on", color="#92400e", fontsize=9)
    a.legend(loc="upper right", frameon=False)
    b.step(t, [r[3] for r in rows], where="post", color=GREEN, lw=2, label="nodes Ready")
    b.set_ylabel("nodes")
    b.set_ylim(0, 5)
    b.set_xlabel("minutes since the load began")
    ax2 = b.twinx()
    ax2.plot(t, [r[4] for r in rows], color=GREY, lw=1.2, ls="--", label="server memory %")
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("server memory %", color=GREY)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    h1, l1 = b.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    b.legend(h1 + h2, l1 + l2, loc="lower right", frameon=False)
    fig.savefig(OUT / "fig-finale.png")
    plt.close(fig)


def round_timeline(name: str) -> None:
    d = json.loads((EV / "final-2026-12-21" / "s3" / "results" / name).read_text(encoding="utf-8"))
    grace = d["settings"].get("GRACE_SECONDS", 15)
    thr = d["settings"].get("THRESHOLD_MS", 500)
    p = [x for x in d["p95_ms_over_time"] if x[1] is not None]
    s = d["scaling_timeline"]
    fig, (a, b) = plt.subplots(2, 1, figsize=(8.6, 5.2), sharex=True, height_ratios=[3, 2])
    a.plot([x[0] for x in p], [x[1] for x in p], color=BLUE, lw=2, label="server p95 (10 s window)")
    a.axhline(thr, color=RED, ls="--", lw=1.2, label=f"threshold {thr} ms")
    a.axvline(grace, color=GREY, ls=":", lw=1.2)
    a.text(grace + 0.8, a.get_ylim()[1] * 0.9, "battle starts", color=GREY, fontsize=9)
    a.set_ylabel("latency (ms)")
    a.set_title(f"Round {d['round']}: the {d['winner']} won")
    a.legend(loc="upper right", frameon=False)
    b.step([x[0] for x in s], [x[1] for x in s], where="post", color=GREEN, lw=2, label="ready")
    b.step(
        [x[0] for x in s],
        [x[2] for x in s],
        where="post",
        color=ORANGE,
        lw=1.5,
        ls="--",
        label="HPA desired",
    )
    b.set_ylabel("API pods")
    b.set_xlabel("seconds since Start")
    b.legend(loc="lower right", frameon=False)
    fig.savefig(OUT / "fig-round.png")
    plt.close(fig)


def recovery() -> None:
    labels = ["Pod deleted\n(TC-K-10)", "Worker terminated\n(TC-L-09)", "Board restart\n(TC-U-16)"]
    detect = [3.1, 2.0, 0.0]
    heal = [12.8, 29.6, 2.4]
    fig, ax = plt.subplots(figsize=(7.6, 3.0))
    y = range(len(labels))
    ax.barh(y, heal, color="#bfdbfe", label="time to recover (s)")
    ax.barh(y, detect, color=BLUE, label="time to detect (s)")
    for i, v in enumerate(heal):
        ax.text(v + 0.5, i, f"{v:g} s", va="center", color=INK)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_xlabel("seconds (measured on AWS, 21 Dec 2026)")
    ax.set_title("Self-healing, measured by the board")
    ax.legend(loc="lower right", frameon=False)
    ax.set_xlim(0, 36)
    fig.savefig(OUT / "fig-recovery.png")
    plt.close(fig)


def balance() -> None:
    fig, ax = plt.subplots(figsize=(7.6, 2.8))
    cases = ["5 bots, no power-ups", "5 bots with power-ups"]
    cloud, players = [3, 0], [0, 4]
    ax.barh(cases, cloud, color=BLUE, label="cloud won")
    ax.barh(cases, players, left=cloud, color=ORANGE, label="players won")
    for i, (c, p) in enumerate(zip(cloud, players)):
        ax.text(c + p + 0.1, i, f"{c}-{p}", va="center")
    ax.set_xlim(0, 5)
    ax.set_xlabel("rounds (15 s warm-up + 60 s battle, every round from 2 pods)")
    ax.set_title("Game balance after tuning (BREACH_SECONDS 40)")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="y", visible=False)
    fig.savefig(OUT / "fig-balance.png")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    finale()
    round_timeline("round-38-1797795226.json")
    recovery()
    balance()
    print("figures written to", OUT.relative_to(ROOT))
