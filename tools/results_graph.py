"""Draw p95 over time from a saved round (PRD 12.5). matplotlib stays out of the service images.

Usage: python tools/results_graph.py round-3-1765800111.json --out p95.png
       aws s3 cp s3://<bucket>/results/<file> - | python tools/results_graph.py - --out p95.png
"""

import argparse
import json
import sys


def load(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    data = json.loads(text)
    if data.get("schema_version") != 1:
        raise SystemExit(f"unsupported schema_version {data.get('schema_version')!r}")
    return data


def draw(data, out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pairs = data["p95_ms_over_time"]
    xs = [p[0] for p in pairs]
    ys = [float("nan") if p[1] is None else p[1] for p in pairs]
    cfg = data["settings"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(xs, ys, color="#1f77b4", linewidth=2, label="cloud p95 (10 s window)")
    ax.axhline(cfg["threshold_ms"], color="#d62728", linestyle="--", label="threshold")
    ax.axvline(cfg["grace_seconds"], color="#7f7f7f", linestyle=":", label="end of warmup")
    ax.set_xlabel("seconds since round start")
    ax.set_ylabel("p95 latency (ms)")
    winner = "players" if data["winner"] == "players" else "the cloud"
    ax.set_title(f"Round {data['round']}: {winner} won after {data['duration_s']} s")
    ax.annotate(
        f"winner: {data['winner']}",
        xy=(data["duration_s"], cfg["threshold_ms"]),
        xytext=(-90, 25),
        textcoords="offset points",
        arrowprops={"arrowstyle": "->"},
    )
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Draw p95 over time from a saved round JSON.")
    p.add_argument("path", help="result JSON file, or - for standard input")
    p.add_argument("--out", default="p95.png", help="output PNG (default p95.png)")
    args = p.parse_args(argv)
    draw(load(args.path), args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
