"""Hold N connections to the board's /events stream (NFR-PF-10, board CPU under 100 clients).

Usage: STORM_HOST_KEY=... python tools/sse_load.py --url http://localhost:8080 --clients 100

/events is admin-only (D-056), so the host key is read from the environment variable
STORM_HOST_KEY and sent in the X-Host-Key header. It is never printed or taken on the command
line (where shell history would keep it). Read-only otherwise. Exits 1 if any client failed or
got no frame, and 2 if the key is missing or refused.
"""

import argparse
import asyncio
import os
import sys
import time

import aiohttp


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Hold N Tap Storm /events connections.")
    p.add_argument("--url", required=True, help="base URL, e.g. http://localhost:8080")
    p.add_argument("--clients", type=int, default=100, help="connections (default 100)")
    p.add_argument("--duration", type=float, default=60.0, help="seconds to hold them")
    args = p.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        p.error("--url must start with http:// or https://")
    if args.clients < 1 or args.duration <= 0:
        p.error("--clients and --duration must be greater than zero")
    args.url = args.url.rstrip("/")
    return args


async def client(session, url, stop_at, result):
    """Count frames until stop_at. Sets result["failed"] if the stream breaks or ends early."""

    async def read():
        async with session.get(f"{url}/events") as resp:
            if resp.status != 200:
                result["status"] = resp.status
                return
            async for line in resp.content:
                if line.startswith(b"data:"):
                    result["frames"] += 1

    try:
        await asyncio.wait_for(read(), max(0.0, stop_at - time.monotonic()))
        result["failed"] = True  # the stream should outlast the run
    except asyncio.TimeoutError:
        pass
    except (aiohttp.ClientError, ValueError):
        result["failed"] = True


async def run(args, key):
    results = [{"frames": 0, "failed": False, "status": 200} for _ in range(args.clients)]
    stop_at = time.monotonic() + args.duration
    timeout = aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=15)
    async with aiohttp.ClientSession(
        timeout=timeout, connector=aiohttp.TCPConnector(limit=0), headers={"X-Host-Key": key}
    ) as session:
        await asyncio.gather(*(client(session, args.url, stop_at, r) for r in results))
    return results


def summary(results, duration):
    frames = [r["frames"] for r in results]
    failed = sum(1 for r in results if r["failed"] or not r["frames"])
    return (
        f"clients={len(results)} failed={failed} frames_min={min(frames)} "
        f"frames_max={max(frames)} avg_frames_per_s={sum(frames) / len(frames) / duration:.2f}"
    ), failed


def main(argv=None, environ=None) -> int:
    args = parse_args(argv)
    key = (os.environ if environ is None else environ).get("STORM_HOST_KEY", "")
    if not key:
        print("set STORM_HOST_KEY to the host key first: /events is admin-only (D-056)")
        return 2
    print(f"holding {args.clients} connections to {args.url}/events for {args.duration:g}s")
    try:
        results = asyncio.run(run(args, key))
    except KeyboardInterrupt:
        print("stopped by Ctrl+C")
        return 1
    refused = sorted({r["status"] for r in results if r["status"] != 200})
    if refused:
        print(f"the board refused the stream with HTTP {refused} (wrong key, or locked out)")
        return 2
    text, failed = summary(results, args.duration)
    print(text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
