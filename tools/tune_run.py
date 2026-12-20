"""Fair tuning rounds for T-060: each round starts from the HPA minimum of pods (PRD 15.3).

Usage: python tools/tune_run.py --url http://<alb> --runs A,A,A,B,B,B,B,D --log evidence/set2.log
Kinds: A = 5 bots at 10/s; B = the same with one power-up each at a random moment;
D = 3 bots plus two power-ups at the same moment (TC-L-05).
The host (or the admin console) presses Start when the bots arrive; this tool has no host key.
It reads /lite and `kubectl get hpa` and `get deploy` (KUBECONFIG must be set), and stops only
the bots it started. The log has the format that `tools/flash_sim.py calibrate` reads.
"""

import argparse
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
POWER_AT = 70


def commands(kind, url, tag):
    """The bot processes of one run kind, as argument lists."""
    bots = [sys.executable, str(HERE / "bots.py"), "--url", url, "--rate", "10", "--tag", tag]
    if kind == "A":
        return [[*bots, "--bots", "5", "--duration", "165"]]
    if kind == "B":
        return [[*bots, "--bots", "5", "--duration", "150", "--power"]]
    if kind == "D":
        double = [sys.executable, str(HERE / "double_power.py"), "--url", url]
        return [
            [*bots, "--bots", "3", "--duration", "165"],
            [*double, "--at", str(POWER_AT), "--duration", "165", "--tag", f"{tag}d"],
        ]
    raise ValueError(f"unknown run kind {kind!r}")


def summary(run, kind, samples, round_seconds, winner):
    """The RESULT line from samples (t, phase, p95, breach, pods)."""
    battle = [s for s in samples if s[1] == "battle"]
    p95s = [s[2] for s in battle if s[2] is not None]
    first = samples[0][4] if samples else None
    up = next((s[0] for s in samples if first is not None and s[4] > first), None)
    at60 = next((s[2] for s in samples if s[0] >= 60), None)
    return (
        f"RESULT run={run} kind={kind} winner={winner} "
        f"peak_pods={max((s[4] for s in samples), default=None)} "
        f"max_battle_p95={max(p95s, default=None)} first_scaleup_s={up} p95_at_60s={at60} "
        f"max_breach={max((s[3] for s in samples), default=0)} "
        f"battle_start_s={battle[0][0] if battle else None} end_s={samples[-1][0]}"
    )


def get_lite(url):
    with urllib.request.urlopen(f"{url}/lite", timeout=10) as resp:
        return json.load(resp)


def kubectl(*args):
    out = subprocess.run(
        ["kubectl", "-n", "storm", *args], capture_output=True, text=True, timeout=20
    )
    return out.stdout.strip()


def ready_pods():
    value = kubectl("get", "deploy", "storm-api", "-o", "jsonpath={.status.readyReplicas}")
    return int(value or 0)


def wait_idle(url, out, limit=600):
    """Until the HPA and the deployment are at the minimum and no tap is in the p95 window."""
    end = time.monotonic() + limit
    while time.monotonic() < end:
        try:
            spec = kubectl(
                "get", "hpa", "storm-api", "-o",
                "jsonpath={.spec.minReplicas} {.status.currentReplicas} {.status.desiredReplicas}",
            ).split()  # fmt: skip
            lite = get_lite(url)
            idle = lite["phase"] in ("lobby", "over") and lite["p95"] is None
            if len(set(spec)) == 1 and ready_pods() == int(spec[0]) and idle:
                return True
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            pass
        time.sleep(5)
    out("cluster did not return to the minimum in time")
    return False


def one_run(url, number, kind, out):
    out(f"# run {number} ({kind}): waiting for Start")
    procs = [
        subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for c in commands(kind, url, f"{kind.lower()}{number}")
    ]
    samples, started, winner, info = [], None, None, 150
    begin = time.monotonic()
    try:
        while time.monotonic() - begin < 240:
            try:
                lite = get_lite(url)
                pods = ready_pods()
            except (OSError, ValueError, subprocess.TimeoutExpired):
                continue
            phase = lite["phase"]
            if started is None:
                if phase not in ("warmup", "battle"):
                    if time.monotonic() - begin > 45:
                        out(f"# run {number}: nobody pressed Start, skipped")
                        return None
                    time.sleep(0.5)
                    continue
                started = time.monotonic() - (info - lite["time_left"])
            t = int(time.monotonic() - started)
            samples.append((t, phase, lite["p95"], lite["breach"], pods))
            out(f"  t={t:5d} {phase} p95={lite['p95']} breach={lite['breach']} pods={pods}")
            if phase == "over":
                winner = lite["winner"]
                break
            time.sleep(1.5)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.communicate(timeout=15)
    line = summary(number, kind, samples, info, winner) if samples else None
    if line:
        out(line)
    return line


def main(argv=None):
    p = argparse.ArgumentParser(description="Fair Tap Storm tuning rounds (T-060).")
    p.add_argument("--url", required=True)
    p.add_argument("--runs", required=True, help="comma-separated kinds, e.g. A,A,A,B,B,B,B,D")
    p.add_argument("--log", required=True, type=pathlib.Path)
    p.add_argument("--note", default="", help="constants and change, written to the log")
    args = p.parse_args(argv)
    kinds = args.runs.split(",")
    for k in kinds:
        commands(k, args.url, "x")
    with args.log.open("a", encoding="utf-8", newline="\n") as log:

        def out(line):
            log.write(line + "\n")
            log.flush()
            if not line.startswith("  t="):
                print(line, flush=True)

        out(f"# set {time.strftime('%Y-%m-%d %H:%M')} {args.note}")
        for number, kind in enumerate(kinds, 1):
            if not wait_idle(args.url.rstrip("/"), out):
                return 1
            one_run(args.url.rstrip("/"), number, kind, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
