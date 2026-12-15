# 7. System architecture

## 7.1 Architectural style

Tap Storm is a small **event-driven, two-service system on Kubernetes**. The `storm-api` service is stateless and horizontally scaled; all shared state lives in one Redis; the `storm-board` service is a single-replica aggregator that turns request events into a live view and owns the game rules. Everything runs in one namespace on a k3s cluster whose machines are created by Terraform. The only external service is S3.

Design principles that resolve most disagreements:

1. **Make the cloud's work visible.** If a feature does not help someone see autoscaling, it is optional.
2. **Prefer boring.** Plain HTML, FastAPI, Redis, k3s, Terraform; no framework without a reason in `decision.md`.
3. **One owner per piece of state.** The board owns the clock and phase; Redis owns players, scores and flags; Kubernetes owns pod counts.
4. **Fail visible, keep going.** If a dependency is down, show a banner and continue with what is left.
5. **Tunable by environment.** No constant that affects balance is hard-coded.

![Figure 7.1: System context](img/fig_context.svg)

## 7.2 Logical components

| Component | Responsibility | State | Scales how | Failure effect |
|---|---|---|---|---|
| Phone page | Join, fire, power-up, show phase | `localStorage` (player) | n/a | Player can reload and continue |
| Projector page | Render snapshots, host buttons | none | n/a | Reload reconnects |
| `storm-api` | Serve join/fire/power/health, burn CPU, publish events | none (cache of colours, 30 s) | HPA 2 to 10 pods | Lost requests in flight only |
| Redis | Players hash, score zset, rate-limit counters, power flags, event bus | in memory | one pod | Round state lost; board resubscribes |
| `storm-board` | Rules, p95, snapshots, SSE, host actions, S3 save, Kubernetes reads | memory (window, clock, phase) | exactly one pod | Round resets; pages reconnect |
| Traefik | Route `/api` and `/` inside the cluster | none | per node (k3s ships it) | Node unreachable behind the ALB |
| ALB | Single public entry, health checks | none | AWS | Whole site unreachable |
| EC2 Auto Scaling Group | Add or remove worker machines | AWS | policy | Pods stay Pending |
| S3 | Persist round results | objects | AWS | Save fails with an error toast |

## 7.3 Deployment view

![Figure 7.2: Deployment view](img/fig_deploy.svg)

Key points visible in the figure:

- Two public subnets in two zones, chosen only from zones that offer the instance type (FR-I-02).
- The server (control plane plus workloads) is fixed in subnet A. Workers come from the ASG and spread over both zones.
- The ALB target group contains **every node on port 80**. Each node runs the k3s `svclb` pod that forwards port 80 to Traefik, so any node can accept traffic for any pod (kube-proxy style forwarding handles the rest). This costs one extra hop and needs no AWS Load Balancer Controller (D-016).
- Admin access (SSH 22, Kubernetes API 6443) is open to one `/32` only.

## 7.4 Request flow of one tap

![Figure 7.3: Sequence of one tap](img/fig_sequence.svg)

| Step | Component | Behaviour | Failure mode | Visible symptom |
|---|---|---|---|---|
| 1 | Phone | Sends `POST /api/fire`, header `X-Player`, optional `X-Last-Rtt` | Network loss | Offline banner after 10 s |
| 2 | ALB | Picks a healthy node target | No healthy target | 503 |
| 3 | Node svclb and Traefik | Match `/api` prefix and send to Service `storm-api` | Missing Ingress | Plain-text 404 |
| 4 | API pod | Look up player (30 s cache), `INCR` rate counter, `EXISTS` heavy flag in one pipeline | Redis down | 500, banner on board |
| 5 | API pod | Reject at over 12 per second | | 429 |
| 6 | API pod | `burn_cpu(WORK_MS x mult)` using `time.thread_time()` | Pod CPU-throttled | Higher latency, the game itself |
| 7 | API pod | One pipeline: `ZINCRBY` score and `PUBLISH` event | Redis down | 500 |
| 8 | Redis | Delivers the event to the board's subscription | Subscriber down | Dots stop; recovers in 1 s |
| 9 | Board | Adds to the 10 s window and the dot queue; next snapshot includes it | Slow client | Per-client queue drops oldest |
| 10 | Projector | Animates the dot to the pod box | Reduced motion | Pulse instead |

## 7.5 Control loops

![Figure 7.4: The two scaling loops](img/fig_loops.svg)

| Loop | Sensor | Controller | Actuator | Period | Lag |
|---|---|---|---|---|---|
| Pods | metrics-server reads pod CPU | HPA v2 | Deployment replicas | 15 s sync | 30 to 60 s to a ready pod |
| Machines | CloudWatch worker CPU (1 min) | ASG target tracking | ASG desired capacity | alarm after about 3 min | about 5 to 6 min to a Ready node |
| Game | Events in 10 s window | Board rules | Phase and winner | 250 ms | none |

The pod loop decides games; the machine loop decides how much headroom the next minutes have. The finale (journey J3) exists to show the second loop on its own.

## 7.6 Technology stack and versions

| Layer | Choice | Version | Rejected alternative | Why |
|---|---|---|---|---|
| Language (services) | Python | 3.12 (image `python:3.12-slim`) | Node.js, Go | Fast to write; CPU burn and tests are simple; the course already uses Python (Flask) |
| Web framework | FastAPI + uvicorn | 0.115.6 / 0.32.1 | Flask (Week 8) | `async` health endpoint stays responsive while threads are busy; SSE streaming is built in |
| Redis client | `redis` (sync in API, asyncio in board) | 5.2.1 | aioredis | Official client |
| Kubernetes client | `kubernetes` | 31.0.0 | shelling out to kubectl | In-cluster config, typed objects |
| AWS SDK | `boto3` | 1.35.81 | CLI calls | Instance-role credentials work out of the box |
| QR code | `qrcode` | 8.0 | client-side library | Server renders SVG, no extra JS |
| Front end | Static HTML, CSS, vanilla JS in one file per page | n/a | React, Vue | No build step, nothing to break, tiny |
| Bot tool | `aiohttp` | latest 3.x | `locust`, `k6` | Labeled players need the game API, and 100 bots fit in one small script |
| Orchestration | k3s (stable channel) | 1.30+ | EKS, kind, minikube | See D-003 |
| Ingress | Traefik (bundled in k3s) | bundled | nginx-ingress, ALB controller | Already there; streams SSE untouched |
| IaC | Terraform | 1.5+ | CloudFormation, CDK | Course Lab 10 |
| Registry | Docker Hub (public) | n/a | ECR | No IAM or pull-secret work |
| State/event store | Redis | 7-alpine | DynamoDB, SQS | Pub/sub plus counters in one tiny pod |
| Tests | pytest, fakeredis, httpx, moto, Playwright (optional) | latest compatible | | See chapter 18 |
| Formatting | ruff | latest | black, flake8 | One tool |

## 7.7 Repository layout

```
tapstorm/
  CLAUDE.md  AGENTS.md  plan.md  decision.md  skills.md  README.md
  .claude/settings.json   .claude/skills/*/SKILL.md   .claude/agents/*.md   .claude/rules/*.md
  .githooks/pre-commit   scripts/verify.sh   scripts/check_secrets.sh
  docs/prd/            chapters of this PRD in Markdown, plus Tap_Storm_PRD.pdf
  services/api/        app.py  requirements.txt  Dockerfile  tests/
  services/board/      app.py  requirements.txt  Dockerfile  static/{play,board}.html  tests/
  tools/               bots.py  requirements.txt  results_graph.py  capacity_model.py
  infra/               main.tf variables.tf outputs.tf userdata-*.tpl terraform.tfvars.example
  k8s/                 00-namespace ... 60-networkpolicy (+ secrets.md instructions)
  dev/                 nginx.conf
  docker-compose.yml   .gitignore   .editorconfig   pyproject.toml (ruff: line length 100, docs excluded; pytest)
```

## 7.8 Cross-cutting concerns

| Concern | Approach |
|---|---|
| Configuration | Environment variables read once at start-up into a settings object; invalid values fail fast with a clear message |
| Logging | Plain text to stdout, one line per event of interest; Kubernetes collects it (`kubectl logs`) |
| Time | `time.time()` for wall time stamps, `time.perf_counter()` for durations, `time.thread_time()` for CPU burn |
| Concurrency | API: thread pool for taps (sync handlers), event loop for health. Board: asyncio tasks plus `asyncio.to_thread` for blocking clients (Kubernetes, boto3) |
| Error handling | HTTP errors with FastAPI's `{"detail": ...}` body; background tasks catch, log, sleep, continue |
| Identity | Opaque 10-hex-character player id; no sessions or cookies |
| Versioning | Image tags `1.0`, `1.1`, ... never reuse a tag (`imagePullPolicy: IfNotPresent`) |
| Documentation | PRD in `docs/prd/`, decisions in `decision.md`, tasks in `plan.md` |
