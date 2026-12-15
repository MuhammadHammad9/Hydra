# 10. Backend design

## 10.1 `storm-api` internals

| Aspect | Design |
|---|---|
| Process model | One uvicorn worker per pod (`--workers 1`). Scaling is by pods, not processes, so the HPA sees real CPU per pod |
| Thread pool | FastAPI runs sync handlers in the anyio thread pool (40 threads by default). Keep the default; it bounds in-pod concurrency |
| Event loop | Serves only `/api/health` and the middleware |
| Redis client | Synchronous `redis.Redis.from_url(REDIS_URL, decode_responses=True)`, one shared connection pool, socket timeout 2 s |
| Colour cache | `dict[id] = (color, expires_at)`, 30 s TTL, invalidated on a miss |
| Settings | Read once at import into a frozen dataclass: `WORK_MS`, `HEAVY_MULT`, `RATE_LIMIT`, `POWER_SECONDS`, `MAX_PLAYERS`, `REDIS_URL`, `POD_NAME`, `NODE_NAME`; invalid numbers raise at start-up so the pod crashes loudly |
| Latency timer | Pure ASGI middleware (not `BaseHTTPMiddleware`, which adds overhead) stores `scope["state"]["t0"] = perf_counter()` before any other work |
| Body limit | Middleware rejects `content-length` above 1024 with 413 |
| Logging | One start-up line (settings and pod name); one line per unexpected exception; nothing per request |

### Why the API behaves the way it does under load

A pod limited to 500m CPU is throttled by the kernel scheduler: in each 100 ms period it may run for 50 ms of CPU time. When several taps arrive together, each thread still needs its own 50 ms of CPU, so the last tap in a burst of ten waits about ten times 50 ms divided by the CPU share it gets. That waiting is the measured latency. Python's global interpreter lock allows only one thread to run bytecode at a time, which means a pod cannot use more than about one core even if the limit were higher; the 500m limit is the binding constraint.

Two consequences are deliberate: (1) `time.thread_time()` counts only the thread's own CPU time, so waiting for the lock or the throttle does not shorten the burn; (2) the health endpoint is `async`, so liveness probes keep succeeding while threads are saturated and the pod is not killed in the middle of a battle.

### Failure handling in the API

| Failure | Behaviour |
|---|---|
| Redis unreachable | The call raises; FastAPI returns 500; no partial score update because the score and publish run in one pipeline |
| Redis slow (above 2 s) | Socket timeout raises the same way |
| Publish succeeded but the board is down | The score is counted; the event is lost (pub/sub is at-most-once); acceptable |
| Unknown player after a Redis restart | 403, phone shows P5 |
| CPU burn exceeds 5 s (extreme overload) | The call still completes; the ALB timeout is 120 s |

## 10.2 `storm-board` internals

![Figure 10.1: Board internals](img/fig_board_internals.svg)

### Background tasks

| Task | Period | Reads | Writes | On error |
|---|---|---|---|---|
| `consume_events` | continuous | Redis pub/sub `storm:events` | `events`, `pending_dots` | Log, set `redis_error`, sleep 1 s, resubscribe |
| `poll_cluster` | 2 s | Kubernetes pods (label `app=storm-api`) and the HPA `storm-api` | `cluster` | Log, set `k8s_error`, keep the last good data |
| `refresh_players` | 1 s | `HGETALL storm:players`, `ZREVRANGE storm:score 0 4 WITHSCORES` | `players`, `leaders` (unless frozen) | Log, set `redis_error`, keep last |
| `build_snapshots` | 250 ms | memory | `latest`, SSE queues, `spark`, `p95_history` | Log and continue |

All four start from FastAPI's `lifespan` handler (the deprecated `on_event` is not used) **[P]** and are cancelled on shutdown.

### Snapshot algorithm (every 250 ms)

1. `now = time.time()`; drop events older than 10 s from the left of `events`.
2. `rps = events in the last 2 s / 2`.
3. `p95 = percentile(window ms values, 95)`, nearest rank, `None` if fewer than 5 samples.
4. Per-pod rps from the last 2 s, used to size pod boxes.
5. Pods and nodes from `cluster`. In `K8S_MODE=off` the pod list is guessed from event pod names seen in the last 5 s and the single node is `local`.
6. `state = update_game(now, p95, ...)` for the rules (section 10.3).
7. Dots: up to 60 from `pending_dots`; the rest are cleared.
8. Cost: `(end - start) / 3600 * COST_PER_HOUR`, where `end` is the winner time or now.
9. Build the JSON, store it as `latest`, put it on every SSE queue (drop the oldest if full).

### Rules engine

```python
def update_game(now, p95, rps, ready_pods):
    if game.start is None:                     # LOBBY
        return phase("lobby")
    if game.winner is None:
        game.peak_pods = max(game.peak_pods, ready_pods)
        in_grace = now - game.start < GRACE_SECONDS
        if p95 is not None and p95 >= THRESHOLD_MS and not in_grace:
            game.breach_since = game.breach_since or now
            if now - game.breach_since >= BREACH_SECONDS:
                end_round("players", now)       # checked before the clock
        else:
            game.breach_since = None
        if game.winner is None and now >= game.end:
            end_round("cloud", now)
    return derive_phase_and_breach(now)
```

`end_round` records `winner_at`, copies `leaders` into `frozen_leaders`, and starts the banner clock (8 s). It is the only function that sets `winner`.

### Concurrency rules in the board

- All state mutation happens on the event loop thread. Blocking clients (Kubernetes, boto3) run through `asyncio.to_thread` and return plain data.
- Host actions take `async with state_lock` so two clicks cannot interleave.
- No background task awaits another; each sleeps and loops independently.
- Snapshots are built from a consistent read of the shared structures in one synchronous function, so there is no torn state.

## 10.3 Reading Kubernetes

| Item | Specification |
|---|---|
| Config | `config.load_incluster_config()` once; client objects cached on the function |
| Pods | `list_namespaced_pod(namespace, label_selector="app=storm-api")` |
| Node list | `list_node()` read-only. The board's ServiceAccount is bound to a small ClusterRole `storm-board-nodes` that allows only `get` and `list` on `nodes` (**Δ prototype / D-041**). Without it an empty new worker would stay invisible until its first API pod lands, and the finale's headline moment (a new node column appearing) would arrive 20 to 40 s late |
| HPA | `read_namespaced_horizontal_pod_autoscaler("storm-api")`; `cpu` from `status.current_metrics` |
| Pending reason | `status.conditions` entry `PodScheduled` with `reason Unschedulable`; truncate to 120 characters |
| Rate | At most one list call per 2 s; one extra API object read per 2 s; negligible load |

Reading node names and readiness is cluster-wide but harmless: no secrets, no logs, no writes. The proof `kubectl auth can-i` must show yes for `list nodes` and no for `get secrets` (TC-K-08).

## 10.4 Saving results

| Step | Detail |
|---|---|
| Preconditions | `RESULTS_BUCKET` set, phase OVER, key valid |
| Build | Result object per section 8.6 |
| Write | `asyncio.to_thread` runs `boto3.client("s3", region_name=AWS_REGION).put_object(...)` using the instance role through IMDSv2 with hop limit 2 |
| Response | `{"saved": "s3://bucket/key"}` |
| Errors | `botocore.exceptions.ClientError` becomes 500 with `detail` holding the AWS error code (for example `AccessDenied`) |

## 10.5 Board start-up and shutdown

| Phase | Behaviour |
|---|---|
| Start | Read settings, create the Redis client, start four tasks, serve. Readiness `/healthz` returns 200 as soon as the app is up (it does not wait for Redis, so a Redis outage never takes the pages down) |
| Shutdown | Cancel tasks, close queues; Kubernetes sends SIGTERM with a 30 s grace period |
| Restart | Round state is lost; players and scores remain in Redis; the next Start resets scores |

## 10.6 Static pages served by the board

`GET /play` and `GET /board` read their HTML once at start-up into memory and return it with `Cache-Control: no-cache`. Each page is one file with inline CSS and JavaScript so a single request loads the whole UI and a cached copy cannot drift from a newer API. The image has a read-only root filesystem, so nothing is written at run time.

## 10.7 Dockerfiles

| Property | `storm-api` | `storm-board` |
|---|---|---|
| Base | `python:3.12-slim` | `python:3.12-slim` |
| User | `useradd -u 10001 app`, `USER 10001` | same |
| Install | `pip install --no-cache-dir -r requirements.txt` | same, plus static files copied |
| Env | `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1` | same |
| Command | `uvicorn app:app --host 0.0.0.0 --port 8000 --workers 1` | same |
| Size target | under 200 MB | under 250 MB |
| Build | `docker buildx build --platform linux/amd64 -t USER/storm-api:1.0 --push services/api` | same for board |
| Health | Probes in the Deployment; no Docker `HEALTHCHECK` | same |

Pinned requirements: API `fastapi==0.115.6`, `uvicorn==0.32.1`, `redis==5.2.1`; board adds `kubernetes==31.0.0`, `boto3==1.35.81`, `qrcode==8.0`.

## 10.8 Local development mode

`docker-compose.yml` starts Redis, two `api` replicas, one `board` with `K8S_MODE=off`, `HOST_KEY=devkey`, and nginx on port 8080 that plays the Ingress: `/api/` to the API, `/events` to the board with buffering off and a long read timeout, everything else to the board. Short rounds for testing: `ROUND_SECONDS=60 GRACE_SECONDS=10 BREACH_SECONDS=10`. With no autoscaler locally, five bots at 8 requests per second make the players win; that is the expected local result.
