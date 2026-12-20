"""Tests for tools/sse_load.py and tools/double_power.py against in-process fakes."""

import asyncio
import importlib.util
import pathlib

import pytest
from aiohttp import web

TOOLS = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sse = load("sse_load")
double = load("double_power")


async def with_server(routes, body):
    app = web.Application()
    app.add_routes(routes)
    runner = web.AppRunner(app, shutdown_timeout=0.1)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        return await body(f"http://127.0.0.1:{runner.addresses[0][1]}")
    finally:
        await runner.cleanup()


def test_nfr_pf_10_sse_load_holds_n_connections():
    open_now = peak = 0

    async def events(request):
        nonlocal open_now, peak
        assert request.headers.get("X-Host-Key") == "k"  # D-056: the stream is admin-only
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await resp.prepare(request)
        open_now += 1
        peak = max(peak, open_now)
        try:
            while True:
                await resp.write(b"data: {}\n\n")
                await asyncio.sleep(0.05)
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            open_now -= 1
        return resp

    async def body(url):
        args = sse.parse_args(["--url", url, "--clients", "20", "--duration", "1"])
        return await sse.run(args, "k")

    results = asyncio.run(with_server([web.get("/events", events)], body))
    text, failed = sse.summary(results, 1.0)
    assert failed == 0 and peak == 20 and "clients=20" in text
    assert all(r["frames"] >= 5 for r in results)


def test_nfr_pf_10_sse_load_reports_failures():
    async def body(url):
        args = sse.parse_args(["--url", url, "--clients", "3", "--duration", "1"])
        return await sse.run(args, "k")

    results = asyncio.run(with_server([], body))  # no /events route: 404
    assert sse.summary(results, 1.0)[1] == 3


def test_sse_load_needs_key_and_reports_refusal(capsys):
    assert sse.main(["--url", "http://127.0.0.1:9"], environ={}) == 2
    assert "STORM_HOST_KEY" in capsys.readouterr().out

    async def events(request):
        return web.Response(status=403)

    async def body(url):
        args = sse.parse_args(["--url", url, "--clients", "2", "--duration", "1"])
        return await sse.run(args, "wrong")

    results = asyncio.run(with_server([web.get("/events", events)], body))
    assert {r["status"] for r in results} == {403}


@pytest.mark.parametrize(
    "argv", [[], ["--url", "ftp://x"], ["--url", "http://x", "--clients", "0"]]
)
def test_sse_load_rejects_bad_options(argv):
    with pytest.raises(SystemExit):
        sse.parse_args(argv)


def test_tc_l_05_two_power_ups_at_once():
    names, powers, fires = [], [], []

    async def join(request):
        data = await request.json()
        assert data["bot"] is True
        names.append(data["name"])
        return web.json_response({"id": f"id{len(names)}"})

    async def fire(request):
        fires.append(request.headers["X-Player"])
        return web.json_response({"ok": True})

    async def power(request):
        powers.append((request.headers["X-Player"], asyncio.get_running_loop().time()))
        return web.json_response({"ok": True})

    routes = [web.post("/api/join", join), web.post("/api/fire", fire)]
    routes.append(web.post("/api/power", power))

    async def body(url):
        args = double.parse_args(["--url", url, "--at", "0.3", "--duration", "0.8"])
        return await double.run(args, out=lambda _line: None)

    assert asyncio.run(with_server(routes, body)) == [200, 200]
    assert names == ["dbl-01", "dbl-02"]
    assert sorted(p for p, _ in powers) == ["id1", "id2"]
    assert abs(powers[0][1] - powers[1][1]) < 0.2
    assert set(fires) == {"id1", "id2"}


def test_double_power_rejects_at_outside_run():
    with pytest.raises(SystemExit):
        double.parse_args(["--url", "http://x", "--at", "200"])
