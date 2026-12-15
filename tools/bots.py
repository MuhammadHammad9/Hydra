"""Labeled load bots for Tap Storm (PRD 12.2). Every bot joins as BOT-<tag>-NN.

Usage: python tools/bots.py --url http://localhost:8080 --bots 5 --rate 10 --duration 150
Only the public API is used (join, fire, power). Plain text output, no colours.
"""

import argparse
import asyncio
import random
import secrets
import string
import sys
import time

import aiohttp

MAX_BOTS = 300
STATS_EVERY_S = 5.0


def tag_default() -> str:
    return "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(3))


def _positive(kind):
    def parse(text):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not a valid number") from None
        if value <= 0:
            raise argparse.ArgumentTypeError("must be greater than zero")
        return value

    return parse


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Labeled Tap Storm load bots (always BOT-<tag>-NN).")
    p.add_argument("--url", required=True, help="base URL, e.g. http://localhost:8080")
    p.add_argument("--bots", type=_positive(int), default=5, help="number of bots (default 5)")
    p.add_argument("--rate", type=_positive(float), default=8.0, help="taps per second per bot")
    p.add_argument("--duration", type=_positive(float), default=60.0, help="run length in seconds")
    p.add_argument("--max-in-flight", type=_positive(int), default=3, help="outstanding per bot")
    p.add_argument("--power", action="store_true", help="each bot uses its power-up once")
    p.add_argument("--tag", default=None, help="name tag (default: random 3 characters)")
    p.add_argument("--seed", type=int, default=None, help="random seed for reproducible timing")
    p.add_argument("--force", action="store_true", help=f"allow more than {MAX_BOTS} bots")
    args = p.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        p.error("--url must start with http:// or https://")
    args.url = args.url.rstrip("/")
    if args.bots > MAX_BOTS and not args.force:
        p.error(f"--bots above {MAX_BOTS} needs --force")
    args.tag = args.tag or tag_default()
    if not args.tag.replace("-", "").isalnum() or len(args.tag) > 8:
        p.error("--tag must be letters, numbers or hyphens, at most 8 characters")
    return args


class Stats:
    def __init__(self):
        self.sent = self.ok = self.too_many = self.errors = 0
        self.joined = 0
        self.latencies = []
        self.started = time.monotonic()

    def line(self):
        lat = sorted(self.latencies)
        median = f"{lat[len(lat) // 2]:.0f}" if lat else "-"
        p95 = f"{lat[round(0.95 * (len(lat) - 1))]:.0f}" if lat else "-"
        t = int(time.monotonic() - self.started)
        return (
            f"t={t}s sent={self.sent} ok={self.ok} 429={self.too_many} err={self.errors} "
            f"median_ms={median} p95_ms={p95}"
        )


def power_time(duration, rng):
    """A random moment in [10 s, duration - 20 s]; short runs use the middle of the run."""
    lo, hi = 10.0, duration - 20.0
    if hi < lo:
        lo, hi = duration * 0.2, duration * 0.8
    return rng.uniform(lo, hi)


async def join(session, args, stats, index):
    name = f"{args.tag}-{index:02d}"
    for attempt in range(3):
        try:
            async with session.post(
                f"{args.url}/api/join", json={"name": name, "bot": True}
            ) as resp:
                if resp.status == 200:
                    stats.joined += 1
                    return (await resp.json())["id"]
        except (aiohttp.ClientError, asyncio.TimeoutError):
            pass
        await asyncio.sleep(0.5 * (attempt + 1))
    return None  # a join that fails three times drops that bot


async def bot(session, args, stats, index, rng, stop_at):
    player = await join(session, args, stats, index)
    if player is None:
        stats.errors += 1
        return
    rejoined = False
    power_at = time.monotonic() + power_time(args.duration, rng) if args.power else None
    in_flight = 0
    tasks = set()

    async def post(path):
        nonlocal player, rejoined
        stats.sent += 1 if path == "/api/fire" else 0
        start = time.monotonic()
        try:
            async with session.post(f"{args.url}{path}", headers={"X-Player": player}) as resp:
                await resp.read()
                status = resp.status
        except (aiohttp.ClientError, asyncio.TimeoutError):
            stats.errors += 1
            return
        if path != "/api/fire":
            return  # power: a 409 is ignored and never retried
        if status == 200:
            stats.ok += 1
            stats.latencies.append((time.monotonic() - start) * 1000.0)
        elif status == 429:
            stats.too_many += 1
        elif status == 403 and not rejoined:
            rejoined = True
            new_id = await join(session, args, stats, index)
            if new_id:
                player = new_id
        else:
            stats.errors += 1

    def done(task):
        nonlocal in_flight
        in_flight -= 1
        tasks.discard(task)

    while time.monotonic() < stop_at:
        if power_at is not None and time.monotonic() >= power_at:
            power_at = None  # set first, so a power-up is never attempted twice
            task = asyncio.create_task(post("/api/power"))
            tasks.add(task)
        if in_flight < args.max_in_flight:
            in_flight += 1
            task = asyncio.create_task(post("/api/fire"))
            task.add_done_callback(done)
            tasks.add(task)
        await asyncio.sleep(rng.uniform(0.8, 1.2) / args.rate)
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def run(args, stats, out=print):
    """Run all bots for the duration; prints a summary every 5 s and totals at the end."""
    rng = random.Random(args.seed)
    stop_at = time.monotonic() + args.duration
    stats.started = time.monotonic()
    timeout = aiohttp.ClientTimeout(total=30)
    connector = aiohttp.TCPConnector(limit=0)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        out(
            f"starting {args.bots} bots as BOT-{args.tag}-NN against {args.url} "
            f"for {args.duration:g}s"
        )
        workers = [
            asyncio.create_task(
                bot(session, args, stats, i + 1, random.Random(rng.random()), stop_at)
            )
            for i in range(args.bots)
        ]

        async def reporter():
            while True:
                await asyncio.sleep(STATS_EVERY_S)
                out(stats.line())

        report = asyncio.create_task(reporter())
        try:
            await asyncio.gather(*workers)
        finally:
            for w in workers:
                w.cancel()
            report.cancel()
            await asyncio.gather(*workers, report, return_exceptions=True)
    out("totals: " + stats.line() + f" joined={stats.joined}/{args.bots}")


def main(argv=None) -> int:
    args = parse_args(argv)
    stats = Stats()
    try:
        asyncio.run(run(args, stats))
    except KeyboardInterrupt:
        print("stopped by Ctrl+C; totals: " + stats.line() + f" joined={stats.joined}/{args.bots}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
