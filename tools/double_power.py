"""Two labeled bots fire and use their power-ups at the same moment (TC-L-05).

Usage: python tools/double_power.py --url http://<alb> --at 70
Start it right after the host presses Start. Run the other players separately, for example
`python tools/bots.py --url http://<alb> --bots 3 --rate 10 --duration 150`.
Only the public API is used (join, fire, power). Bots join as BOT-<tag>-NN.
"""

import argparse
import asyncio
import pathlib
import sys
import time

import aiohttp

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bots  # noqa: E402


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Two simultaneous Tap Storm power-ups.")
    p.add_argument("--url", required=True, help="base URL")
    p.add_argument("--at", type=float, default=70.0, help="seconds after launch (default 70)")
    p.add_argument("--rate", type=float, default=10.0, help="taps per second per bot")
    p.add_argument("--duration", type=float, default=150.0, help="run length in seconds")
    p.add_argument("--tag", default="dbl", help="name tag (default dbl)")
    args = p.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        p.error("--url must start with http:// or https://")
    if args.rate <= 0 or not 0 <= args.at < args.duration:
        p.error("--rate must be above zero and --at must be inside --duration")
    args.url = args.url.rstrip("/")
    return args


async def post(session, url, player):
    """HTTP status, or 0 on a network error."""
    try:
        async with session.post(url, headers={"X-Player": player}) as resp:
            await resp.read()
            return resp.status
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return 0


async def fire_loop(session, args, player, stop_at):
    pending = set()
    while time.monotonic() < stop_at:
        if len(pending) < 3:
            task = asyncio.create_task(post(session, f"{args.url}/api/fire", player))
            pending.add(task)
            task.add_done_callback(pending.discard)
        await asyncio.sleep(1 / args.rate)
    await asyncio.gather(*pending)


async def run(args, out=print):
    """Returns the two power-up statuses (200, 200 on success)."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
        start = time.monotonic()
        players = [await bots.join(session, args, bots.Stats(), i) for i in (1, 2)]
        if None in players:
            out("join failed")
            return [0, 0]
        out(f"joined BOT-{args.tag}-01 and -02; power-ups at t={args.at:g}s")
        firing = [
            asyncio.create_task(fire_loop(session, args, p, start + args.duration)) for p in players
        ]
        await asyncio.sleep(max(0.0, start + args.at - time.monotonic()))
        statuses = await asyncio.gather(
            *(post(session, f"{args.url}/api/power", p) for p in players)
        )
        out(f"power-up statuses at t={time.monotonic() - start:.1f}s: {statuses}")
        await asyncio.gather(*firing)
    return list(statuses)


def main(argv=None) -> int:
    try:
        statuses = asyncio.run(run(parse_args(argv)))
    except KeyboardInterrupt:
        print("stopped by Ctrl+C")
        return 1
    return 0 if statuses == [200, 200] else 1


if __name__ == "__main__":
    sys.exit(main())
