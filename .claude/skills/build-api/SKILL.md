---
name: build-api
description: Implement or change the storm-api service (join, fire, power, health), its tests and Dockerfile. Use for tasks T-010 to T-013 or any change under services/api.
---
# Build storm-api

Read first: `docs/prd/08-data-model.md`, `09-api-spec.md` (sections 9.1 to 9.3), `10-backend-design.md` (10.1, 10.7), `05-functional-requirements.md` (FR-A-*), `18-testing.md` (TC-A-*).

Rules that are easy to get wrong:

- A pure ASGI middleware sets `t0 = perf_counter()` before anything else; `ms` in the event and response is measured from it (D-009). Do not use `BaseHTTPMiddleware`.
- `POST /api/fire` is a plain `def`; `GET /api/health` is `async def` and must answer in under 50 ms while taps are queued.
- `burn_cpu` loops on `time.thread_time()` (code in chapter 9). Cost is `WORK_MS`, times `HEAVY_MULT` while `storm:heavy:<player>` exists.
- Rate limit: `INCR storm:rl:<player>:<epoch-second>` then `EXPIRE 2` in one pipeline; above `RATE_LIMIT` return 429 `{"detail": "Slow down"}`.
- Score and event are written in one pipeline: `ZINCRBY storm:score` then `PUBLISH storm:events` with fields `v,t,p,c,pod,node,ms,rtt,h`.
- Power-up: key `storm:power_used:<round>:<player>` with `SET NX EX 3600`; round is `GET storm:round_id`, default `0`.
- Join: sanitise with `[^A-Za-z0-9 _-]`, trim, 16 characters; bots get `BOT-` once, never doubled; 503 at `MAX_PLAYERS`.
- Settings: one frozen dataclass; invalid values crash at start-up. No per-tap logs.
- Dockerfile: `python:3.12-slim`, uid 10001, `uvicorn app:app --workers 1`; image under 200 MB.

Done when: TC-A-01 to TC-A-15 pass with `fakeredis`; `ruff` clean; image builds for `linux/amd64` and runs as uid 10001.
