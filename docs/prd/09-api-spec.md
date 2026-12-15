# 9. API specification

All endpoints are plain HTTP. The phone and projector pages use relative URLs, so no CORS headers are needed (D-017). JSON responses carry `Cache-Control: no-store`; HTML pages carry `Cache-Control: no-cache`.

## 9.1 Conventions

| Topic | Rule |
|---|---|
| Base URL | `http://<alb-dns-name>`; locally `http://localhost:8080` through nginx |
| Content type | `application/json` for bodies and responses, except pages (`text/html`), QR (`image/svg+xml`) and SSE (`text/event-stream`) |
| Player identity | Header `X-Player: <id>` on `fire` and `power` |
| Host identity | Query parameter `key=<HOST_KEY>` on `/host/*` (compared with `hmac.compare_digest`) |
| Error body | FastAPI default: `{"detail": "<message>"}` for 4xx/5xx raised by the app; validation errors return 422 with FastAPI's `detail` list **[P]** |
| Idempotency | `join` is not idempotent (each call creates a player); `power` is idempotent per round (second call is 409) |
| Limits | Request body at most 1 KB; name at most 16 characters after sanitising |
| Time | `time_left`, `now` and durations are seconds (float) |

## 9.2 Status code catalogue

| Code | Used for | Phone behaviour |
|---|---|---|
| 200 | Success | |
| 302 | `/` redirects to `/play` | |
| 400 | Invalid name, save without bucket | Show message inline |
| 403 | Unknown player, wrong host key | Player: show P5. Host: toast |
| 409 | Power-up already used; save before OVER | Disable button |
| 422 | Missing `X-Player`, malformed body | Treated as a bug; log |
| 429 | Over `RATE_LIMIT` | Ignore silently (the loop continues) |
| 500 | Redis or code error | Retry on next tick |
| 502, 503, 504 | ALB or Traefik has no healthy target, pod hung, game full | Offline banner after 10 s |

## 9.3 `storm-api` endpoints

### `GET /api/health`

| Item | Value |
|---|---|
| Purpose | ALB target health check, Kubernetes readiness and liveness |
| Auth | none |
| Implementation | `async def`, so the event loop answers it even if all worker threads are busy |
| 200 | `{"ok": true, "pod": "<POD_NAME>", "node": "<NODE_NAME>"}` |
| Test | TC-A-01 |

### `POST /api/join`

| Item | Value |
|---|---|
| Request body | `{"name": "Ali", "bot": false}`; `bot` optional, default false |
| Processing | Remove characters outside `[A-Za-z0-9 _-]`, trim, cut to 16; if `bot`, force prefix `BOT-` (not doubled), cut to 16; fail if empty |
| 200 | `{"id": "a1b2c3d4e5", "name": "Ali", "color": "#4dabff", "bot": false}` |
| 400 | `{"detail": "Use letters or numbers in your name"}` |
| 503 | `{"detail": "The game is full"}` when `HLEN storm:players >= MAX_PLAYERS` |
| Side effects | `INCR storm:player_seq`, `HSET storm:players <id> <record>` |
| Example | `curl -s -X POST $ALB/api/join -H 'content-type: application/json' -d '{"name":"Ali"}'` |
| Tests | TC-A-02, TC-A-03 |

### `POST /api/fire`

| Item | Value |
|---|---|
| Headers | `X-Player` (required); `X-Last-Rtt` (optional float, ms) |
| Body | none |
| Flow | ASGI middleware records `t0`; look up player colour (30 s per-pod cache; 403 if absent); pipeline: `INCR rl-key`, `EXPIRE rl-key 2`, `EXISTS heavy-key`; 429 if count above `RATE_LIMIT`; `burn_cpu(WORK_MS x (HEAVY_MULT if heavy else 1))`; `ms = now - t0`; pipeline: `ZINCRBY storm:score <1 or HEAVY_MULT> <player>`, `PUBLISH storm:events <event>` |
| 200 | `{"pod": "...", "node": "...", "ms": 63.4, "heavy": false}` |
| 403 | `{"detail": "Unknown player, please join again"}` |
| 422 | Missing `X-Player` |
| 429 | `{"detail": "Slow down"}` |
| Handler type | Plain `def` (runs in the anyio thread pool, default 40 threads) so many taps share the pod's CPU |
| Tests | TC-A-04, TC-A-05, TC-A-06, TC-A-07, TC-A-08, TC-A-11, TC-A-12, TC-A-13 |

`burn_cpu(ms)` is the core of the product. It must loop on `time.thread_time()` (this thread's CPU time), not wall time, so every tap costs the same CPU however busy the pod is **[P]**:

```python
def burn_cpu(ms: float) -> float:
    end = time.thread_time() + ms / 1000.0
    x = 0.0
    while time.thread_time() < end:
        for _ in range(2000):
            x = x * 1.0000001 + 1.0
    return x
```

### `POST /api/power`

| Item | Value |
|---|---|
| Headers | `X-Player` (required) |
| Flow | 403 if unknown; `round = GET storm:round_id` (default `0`); `SET storm:power_used:<round>:<player> 1 NX EX 3600`; if not set, 409; else `SET storm:heavy:<player> 1 EX POWER_SECONDS` |
| 200 | `{"heavy_for_seconds": 10}` |
| 409 | `{"detail": "Power-up already used this round"}` |
| Tests | TC-A-09, TC-A-10, TC-A-15 |

## 9.4 `storm-board` endpoints

| Method and path | Auth | Purpose | Response |
|---|---|---|---|
| `GET /` | none | Convenience redirect | 302 to `/play` |
| `GET /play` | none | Phone page | `text/html` |
| `GET /board` | none (host bar only if URL has `?key=`) | Projector page | `text/html` |
| `GET /healthz` | none | Board liveness and readiness | `{"ok": true}` |
| `GET /qr.svg` | none | QR code of the join URL | `image/svg+xml` |
| `GET /info` | none | Join URL and settings | JSON, section 8.5 |
| `GET /lite` | none | Phase summary for phones | JSON, section 8.5 |
| `GET /events` | none | SSE stream of snapshots | `text/event-stream` |
| `POST /host/start` | key | Start a round | `{"round": 3, "seconds": 150}` |
| `POST /host/reset` | key | Back to LOBBY, keep players | `{"reset": true}` |
| `POST /host/reset-players` | key | Delete players and scores | `{"reset": true, "players": 0}` **Δ prototype**: the prototype's `/host/reset` deleted players; it is split so the host can restart cleanly without kicking everyone |
| `POST /host/save` | key | Save results to S3 | `{"saved": "s3://<bucket>/results/round-3-1765800111.json"}` |

Errors on host endpoints: 403 `{"detail": "Wrong host key"}`; save returns 400 when `RESULTS_BUCKET` is empty, 409 `{"detail": "Round is not over yet"}` before OVER, and 500 with the AWS error code on S3 failures (for example `AccessDenied`).

### `GET /events` (Server-Sent Events)

| Aspect | Specification |
|---|---|
| Headers | `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no` |
| First line | `retry: 2000` so the browser reconnects after 2 s |
| Message | `data: <snapshot json>` followed by a blank line, every 250 ms |
| Keep-alive | A comment line `: keep-alive` after 15 s without a message (stops proxies from closing an idle stream; the ALB idle timeout is 120 s) |
| Per-client queue | `asyncio.Queue(maxsize=4)`; when full, drop the oldest so a slow client never delays others |
| Disconnect | Detected with `request.is_disconnected()`; the queue is removed |
| Ordering | Snapshots are monotonic in `now`; clients ignore older ones |
| Proxy path | ALB, node svclb, Traefik; Traefik does not buffer SSE by default (FR-B-12 test TC-K-09) |

Error behaviour: if the board is not ready, the ALB returns 502 and `EventSource` reconnects.

## 9.5 Client contract: phone page

| Behaviour | Specification |
|---|---|
| Storage | `localStorage["tapstorm.player"] = {id, name, color}`; removed on 403 |
| Fire loop | While pressed: `setInterval` every 100 ms; skip a tick if 3 requests are in flight; each request sends `X-Player`, `X-Last-Rtt` (last measured round trip) and uses `fetch` with `keepalive: false` |
| Stop | `pointerup`, `pointercancel`, `pointerleave`, `visibilitychange` (hidden), `blur` |
| Status poll | `GET /lite` every 2 s; the poll uses its own timer, never blocks firing |
| Error handling | 429: ignore; 403: reset to P5; network error: count failures, show offline banner after 10 s, keep trying |
| Power-up | `POST /api/power` once per round id; track the round id from `/lite`; countdown 10 s locally |

## 9.6 Client contract: projector page

| Behaviour | Specification |
|---|---|
| Stream | One `EventSource("/events")`; on `onerror` show the reconnecting chip; the browser retries after 2 s |
| Render loop | `requestAnimationFrame` redraws only changed values; dots are `div` elements animated by the Web Animations API for 600 ms and removed on `finish` |
| Host bar | Shown only if `location.search` has `key=`; calls `fetch("/host/<action>?key=...", {method:"POST"})` and shows a toast with the result |
| Fullscreen | `F` toggles; `H` hides the host bar |
| Safety | Names inserted with `textContent`, never `innerHTML` (FR-S-07) |

## 9.7 Versioning and compatibility rules

1. Event and snapshot schemas carry `v`. Adding fields is allowed without a bump; renaming or removing a field requires a bump and a decision in `decision.md`.
2. The pages and the services ship in different images only for the board, which serves the pages; the API never depends on the pages.
3. Tests in `services/*/tests/` assert every field listed in chapter 8 so a contract change fails loudly.

## 9.8 Curl smoke sequence

```bash
ALB=http://<alb-dns-name>
curl -s $ALB/api/health
ID=$(curl -s -X POST $ALB/api/join -H 'content-type: application/json' -d '{"name":"Test"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X POST $ALB/api/fire  -H "X-Player: $ID"
curl -s -X POST $ALB/api/power -H "X-Player: $ID"
curl -s -X POST $ALB/api/power -H "X-Player: $ID"        # 409
curl -s $ALB/lite ; curl -s $ALB/info
curl -s -X POST "$ALB/host/start?key=wrong"             # 403
curl -N $ALB/events                                      # data: lines about 4 per second
```
