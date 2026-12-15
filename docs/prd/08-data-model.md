# 8. Data model and message schemas

Everything the system stores or sends is defined here. Field names are part of the contract between the API, the board, the pages, the bots and the tests.

## 8.1 Redis keyspace

Redis holds only small, short-lived state. There is no persistence (`--save "" --appendonly no`).

| Key | Type | Written by | Read by | TTL | Contents | Size per item |
|---|---|---|---|---|---|---|
| `storm:players` | hash | api (join), board (reset) | api (lookup), board (refresh) | none | field = player id, value = JSON player record | about 90 B |
| `storm:player_seq` | string counter | api (`INCR`) | api | none | next colour index | 8 B |
| `storm:score` | sorted set | api (`ZINCRBY`), board (delete) | board | none | member = player id, score = points | about 40 B |
| `storm:round_id` | string counter | board (`INCR` at Start) | api (power-up key) | none | current round number | 8 B |
| `storm:rl:<player>:<epoch-second>` | string counter | api | api | 2 s | requests in that second | 8 B |
| `storm:heavy:<player>` | string | api (power) | api (fire) | 10 s (`POWER_SECONDS`) | `1` while the power-up is active | 8 B |
| `storm:power_used:<round>:<player>` | string, `SET NX` | api (power) | api | 3600 s | `1` once used this round | 8 B |
| `storm:events` | pub/sub channel | api (fire) | board | n/a | one JSON event per served tap | about 140 B |

Notes:

- `storm:round_id` is read by the API on every `power` call. It is **not** in the earlier handout's key table but was present in the prototype code **[P]**. If missing the API treats the round as `0`.
- Rate-limit keys use a fixed one-second window (D-019, D-037). A client that fires 12 at the end of one second and 12 at the start of the next gets 24 in about 2 ms. This is accepted; the load is real and bounded.
- Memory ceiling at 300 players is far below 1 MB; Redis is not a capacity concern. Its CPU (100m request) is shared by pub/sub at up to about 250 messages per second.

## 8.2 Player record

Stored as JSON in `storm:players[<id>]` and returned by `POST /api/join`.

```json
{ "id": "a1b2c3d4e5", "name": "Ali", "color": "#4dabff", "bot": false }
```

| Field | Type | Rules |
|---|---|---|
| `id` | string, 10 hex characters | `uuid4().hex[:10]`, unique for the lifetime of the Redis data |
| `name` | string, 1 to 16 characters | Regex `[A-Za-z0-9 _-]` after sanitising; bots always start with `BOT-` |
| `color` | string, `#rrggbb` | `PALETTE[(player_seq - 1) % 10]`; colours repeat after 10 players |
| `bot` | boolean | Set only by the client; cosmetic and used for the BOT label and the human count |

The stored hash value omits `id` (it is the field name); the join response adds it.

Palette (index 0 to 9): `#ff4d4d #4dabff #ffd24d #4dff88 #c84dff #ff8c4d #4dfff0 #ff4dc4 #b6ff4d #f5f5f5`.

## 8.3 Request event (Redis pub/sub)

Published by the API pod after each served tap. Schema version 1.

```json
{ "v": 1, "t": 1765800000.123, "p": "a1b2c3d4e5", "c": "#4dabff",
  "pod": "storm-api-7d9c-xk2lp", "node": "agent-i-0a1b2c3d4e5f6a7b8",
  "ms": 63.4, "rtt": 212.0, "h": false }
```

| Field | Type | Meaning |
|---|---|---|
| `v` | int | Schema version (new; consumers ignore unknown versions with a log line) |
| `t` | float | Pod wall clock when the tap finished (informational; the board uses its own receive time) |
| `p` | string | Player id |
| `c` | string | Player colour (saves the board a lookup) |
| `pod`, `node` | string | From the downward API |
| `ms` | float | Server-side latency per section 4.4, one decimal |
| `rtt` | float | The phone's last measured round trip in ms from header `X-Last-Rtt` (display only, 0 if absent) |
| `h` | boolean | True if the power-up was active |

## 8.4 Board snapshot (SSE, `GET /events`)

A full snapshot is sent every 250 ms. It is idempotent: a client that misses one loses only some dots.

| Field | Type | Meaning | New vs prototype |
|---|---|---|---|
| `v` | int | Snapshot schema version, 1 | new |
| `now` | float | Board time | |
| `round` | int | Current round id (0 before the first Start) | |
| `phase` | enum `lobby`, `warmup`, `battle`, `over` | Section 4.2 | |
| `time_left` | float or null | Seconds until the round ends, null in lobby | |
| `winner` | enum `players`, `cloud` or null | Set in OVER | |
| `banner_ms_left` | int | Milliseconds of winner banner remaining (8000 down to 0) | new |
| `breach` | float 0 to 1 | Breach progress (`seconds / BREACH_SECONDS`) | |
| `breach_seconds` | float | Seconds of continuous breach | new |
| `threshold` | int | `THRESHOLD_MS` | |
| `p95` | int or null | Window p95 in ms | |
| `rps` | float | Events per second over the last 2 s | |
| `players`, `humans` | int | Total players, humans only | |
| `heavy_now` | int | Players with an active power-up in the last 2 s | |
| `cost` | float | Dollars since round start (or since board start in lobby) | |
| `hpa` | object or null | `{current, desired, min, max, cpu}` | |
| `nodes` | array | `[{name, short, ready}]`, one per node that hosts API pods or exists in the cluster | new |
| `pods` | array | `[{name, node, state, reason, rps}]`; `state` is `ready`, `starting`, `pending` or `terminating` | `state`, `reason` new |
| `dots` | array | Up to 60 `{pod, c, h}` since the previous snapshot | |
| `leaders` | array | Top 5 `{name, color, bot, score}`; frozen in OVER | |
| `spark` | array | Last 60 one-second p95 values, null where undefined | new |
| `peak_pods` | int | Peak ready pods this round | new |
| `k8s` | boolean | True when Kubernetes reads are enabled | |
| `k8s_error` | string or null | Last cluster read error (max 200 chars) | |
| `redis_error` | string or null | Last Redis error | new |

Pod state mapping (from the Kubernetes API):

| Board state | Condition |
|---|---|
| `pending` | `spec.nodeName` empty (not scheduled); `reason` from the `PodScheduled` condition message, for example `0/2 nodes are available: 2 Insufficient cpu` |
| `starting` | Scheduled, container not yet Ready |
| `ready` | `Ready` condition True and no deletion timestamp |
| `terminating` | Deletion timestamp set |

Typical size: 18 pods x 90 B + 60 dots x 40 B + leaders and metadata is about 5 KB, below the 8 KB target (NFR-PF-05). Four snapshots per second per client is about 20 KB/s; 100 clients is about 2 MB/s, which the single board pod can serve.

## 8.5 Small endpoints

`GET /lite` (phones poll every 2 s):

```json
{ "phase": "battle", "time_left": 87.5, "winner": null, "p95": 640, "threshold": 500,
  "round": 3, "breach": 0.55, "players": 5 }
```

`GET /info`: `{ "join_url": "http://<host>/play", "title": "Tap Storm", "threshold": 500, "breach_seconds": 20 }`. The join URL uses `PUBLIC_URL` if set, otherwise the request's `Host` header.

`GET /api/health`: `{ "ok": true, "pod": "storm-api-...", "node": "agent-i-..." }`.

## 8.6 Saved result (S3)

`POST /host/save` writes `results/round-<round>-<epoch>.json`. Schema version 1.

```json
{ "schema_version": 1, "round": 3, "winner": "players",
  "started_at": 1765800000.0, "ended_at": 1765800111.2, "duration_s": 111.2,
  "peak_ready_pods": 10, "peak_requests_per_second": 72.5,
  "players": 6, "humans": 5, "bots": 1,
  "max_breach_seconds": 20.0,
  "leaderboard": [ {"name": "Sara", "color": "#ff4d4d", "bot": false, "score": 640} ],
  "p95_ms_over_time": [ [1.0, null], [2.0, 212.0] ],
  "settings": { "threshold_ms": 500, "breach_seconds": 20, "grace_seconds": 45,
                "round_seconds": 150, "work_ms": 50, "heavy_mult": 5,
                "region": "ap-south-1", "instance_type": "t3.medium" } }
```

| Field | Notes |
|---|---|
| `p95_ms_over_time` | Pairs `[seconds since start, p95 or null]`, one per snapshot second (the prototype stored one per snapshot, 4 per second; the schema now caps size at about 150 pairs) |
| `leaderboard` | The frozen top 5 |
| `settings` | Echo of tuning values so a result file is interpretable alone |
| `work_ms`, `heavy_mult` | Read by the board from an environment variable also set on the API Deployment; both must hold the same value, otherwise the file records the board's value |

## 8.7 Board in-memory structures

| Structure | Type | Size bound | Purpose |
|---|---|---|---|
| `events` | deque of `(recv_time, ms, player, pod, heavy)` | pruned to 10 s; at 250 events/s about 2,500 items | p95, rps, heavy count |
| `pending_dots` | deque, max 400 | 400 | Dots queued for the next snapshot; overflow is dropped on purpose |
| `players` | dict id to record | 300 | Names and colours for the leaderboard |
| `leaders` | list | 5 | Top 5 |
| `frozen_leaders` | list | 5 | Copy taken at OVER |
| `cluster` | dict | about 30 pods | Last Kubernetes read |
| `p95_history` | list of `(t, p95)` | 150 | For results |
| `spark` | deque, max 60 | 60 | For the sparkline |
| `subscribers` | set of `asyncio.Queue(maxsize=4)` | clients | SSE fan-out |
| `game` | dict | 1 | Round, start, end, winner, breach start, peaks |

## 8.8 Data retention and privacy

The only personal-looking data is the display name typed by the player. It lives in Redis until Reset players, Redis restart or stack destruction, and is copied into the results JSON in S3. No IP addresses, cookies, device identifiers or analytics are stored by the application. The ALB access logs are off.
