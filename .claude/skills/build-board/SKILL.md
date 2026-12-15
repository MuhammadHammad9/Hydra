---
name: build-board
description: Implement or change the storm-board service (rules engine, snapshots, SSE, host endpoints, Kubernetes reader, S3 save). Use for tasks T-030 to T-033, T-038 or any change under services/board outside static pages.
---
# Build storm-board

Read first: `docs/prd/04-game-design.md`, `08-data-model.md`, `09-api-spec.md` (9.4), `10-backend-design.md` (10.2 to 10.6), `15-scaling-capacity.md` (15.3 for the stopping rule only), `18-testing.md` (TC-B-*).

Rules:

- Four background tasks started from the `lifespan` handler: `consume_events`, `poll_cluster` (2 s), `refresh_players` (1 s), `build_snapshots` (250 ms). All cancel on shutdown. Each degrades by setting `redis_error` or `k8s_error`; the game continues.
- The rules engine takes an injectable clock so tests are deterministic (`tests/fake_clock.py`). Phases: LOBBY, WARMUP (45 s), BATTLE, OVER. Players win when p95 is at or above `THRESHOLD_MS` for `BREACH_SECONDS` in a row during BATTLE; if both conditions would end on one tick, players win.
- `percentile`: nearest rank, index `round(0.95 * (n - 1))`; fewer than 5 samples in the 10 s window returns `None`, which resets the breach counter (D-039).
- Leaderboard freezes when the phase becomes OVER (D-020). `/host/reset` keeps players; `/host/reset-players` clears them. Save returns 409 before OVER.
- Host key comes from `HOST_KEY`, compared with `hmac.compare_digest`; wrong key is 403.
- Each SSE client has a queue of size 4; a slow client drops old snapshots, never blocks others. Keep-alive comment every 15 s; header `X-Accel-Buffering: no`.
- The board's Kubernetes rights are read-only: pods, HPAs, and nodes via the ClusterRole (D-041). `K8S_MODE=off` must work for local Compose.
- Snapshot JSON fields are in chapter 8; add `v`, `nodes`, `spark`, `redis_error`, `banner_ms_left` as specified.
- Save writes `results/round-<id>-<epoch>.json` with `boto3` using the instance role. Never read or write AWS keys.

Done when: TC-B-01 to TC-B-15 pass; `ruff` clean; image under 250 MB, uid 10001.
