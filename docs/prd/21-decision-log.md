# 21. Decision log

Every technical decision of this PRD has an id. Claude Code must obey a decision marked **Decided**. It may propose a change by writing a new decision that supersedes the old one in `decision.md`; it must not change behaviour silently. Decisions marked **Open** have a safe default and need a human answer.

The log below is the authoritative copy. `decision.md` in the kit repeats it in the standard Architecture Decision Record style and gains new entries during the build.

## 21.1 Summary

| ID | Decision | Status | Chapters |
|---|---|---|---|
| D-001 | Product name is configurable | Open (Q-05) | 1, 7, 13 |
| D-002 | AWS region | Decided (default) | 13, 17 |
| D-003 | k3s on EC2 instead of EKS | Decided | 7, 13, 14 |
| D-004 | Terraform in one folder with local state | Decided | 13, 16 |
| D-005 | Python 3.12 with FastAPI for both services | Decided | 7, 10 |
| D-006 | One Redis pod without persistence | Decided | 8, 14 |
| D-007 | Server-sent events for the board, polling for phones | Decided | 7, 9, 11 |
| D-008 | No front-end framework and no build step | Decided | 11 |
| D-009 | Latency is measured at ASGI entry | Decided | 7, 9, 10 |
| D-010 | A board restart resets the round | Decided | 4, 6, 10 |
| D-011 | CPU burn uses thread CPU time | Decided | 10, 15 |
| D-012 | HPA targets 50 percent CPU | Decided | 14, 15 |
| D-013 | Worker nodes scale on CPU with an Auto Scaling Group | Decided | 13, 15 |
| D-014 | ASG health check type is EC2 | Decided | 13, 17 |
| D-015 | Public subnets and no NAT gateway | Decided | 13, 16 |
| D-016 | Traffic path: ALB to node port 80 to Traefik | Decided | 7, 13, 14 |
| D-017 | HTTP only | Decided | 9, 16 |
| D-018 | No accounts; the host key travels in the query string | Decided | 9, 16 |
| D-019 | Fixed-window rate limit per player | Decided | 8, 9 |
| D-020 | The API does not gate taps by game phase; the leaderboard freezes at OVER | Decided | 4, 9, 10 |
| D-021 | Scoring | Decided | 4 |
| D-022 | Power-up rules | Decided | 4, 15 |
| D-023 | Bots are always labeled | Decided | 12, 16 |
| D-024 | Container image hardening | Decided | 10, 14, 16 |
| D-025 | Node instance role with IMDSv2 and hop limit 2 | Decided | 13, 16 |
| D-026 | Kubernetes RBAC | Decided | 14, 16 |
| D-027 | NetworkPolicy isolates Redis | Decided | 14, 16 |
| D-028 | Secrets | Decided | 14, 16 |
| D-029 | Round results go to S3 | Decided | 8, 13 |
| D-030 | Observability through the board and kubectl | Decided | 17 |
| D-031 | Testing stack | Decided | 18 |
| D-032 | Pinned dependencies | Decided | 6, 10, 18 |
| D-033 | One repository with fixed folders | Decided | 19, Appendix G |
| D-034 | Claude Code kit layout | Decided | Appendix G |
| D-035 | HPA scaling behaviour | Decided | 14, 15 |
| D-036 | Probes are tolerant under load | Decided | 14 |
| D-037 | Accept the boundary burst of a fixed window | Decided | 8 |
| D-038 | Initial round constants | Decided (to be tuned) | 4, 15 |
| D-039 | p95 rule | Decided | 4, 15 |
| D-040 | Leaderboard shows the top 5 | Decided | 11 |
| D-041 | Board may list nodes (read-only) | Decided | 10, 14 |

## 21.2 Decision records

### D-001 Product name is configurable

- **Decision.** The display name is the setting `GAME_TITLE` (default `Tap Storm`). Repository and AWS resources use the `project_name` variable (default `tapstorm`).
- **Alternatives considered.** Hard-code a name; rename the repository when a name is chosen.
- **Why.** The name is still undecided (candidates: Tap Storm, Hydra, Crowd vs Cloud). A setting makes the decision free to change on demo day.
- **Consequence and trade-off.** Renaming touches one environment variable and one Terraform variable. Screenshots taken before the rename show the old name.
- **Status.** Open (Q-05). **Chapters:** 1, 7, 13.

### D-002 AWS region

- **Decision.** The preferred region is `ap-south-1` (Mumbai), set in `terraform.tfvars`. The default in `variables.tf` stays `us-east-1` because every account type, including Learner Lab, has it.
- **Alternatives considered.** `us-east-1` as the real choice (cheapest and widest service coverage); another Asian region.
- **Why.** Players are in Pakistan and Mumbai is the closest region. Server-side latency is measured at the pod, so distance does not change the game, only the phone's own round trip.
- **Consequence and trade-off.** About $0.01 per hour more than `us-east-1`. A Learner Lab account must keep a US region. The board's `AWS_REGION` and `COST_PER_HOUR` must match the chosen region.
- **Status.** Decided (default). **Chapters:** 13, 17.

### D-003 k3s on EC2 instead of EKS

- **Decision.** Kubernetes is k3s: one server node and workers from an Auto Scaling Group, all EC2.
- **Alternatives considered.** Amazon EKS; kind or minikube on one laptop; Docker Swarm.
- **Why.** EKS costs $0.10 per hour for the control plane, needs about 15 minutes to create, and requires IAM roles that some student accounts cannot create. k3s installs in about two minutes and ships Traefik, metrics-server, a service load balancer and a NetworkPolicy controller. The manifests are standard Kubernetes and port to EKS unchanged except for the Ingress class.
- **Consequence and trade-off.** The control plane is a single point of failure and is not what most employers run. Stated openly in the report and viva.
- **Status.** Decided. **Chapters:** 7, 13, 14.

### D-004 Terraform in one folder with local state

- **Decision.** All AWS resources are in `infra/`, one root module, state stored in the local file `terraform.tfstate`.
- **Alternatives considered.** Remote state in S3 with DynamoDB locking; many modules; CloudFormation; console clicks.
- **Why.** Two students, one operator at a time, a stack that lives for hours. Remote state needs a bootstrap stack that would itself need cleanup. The state contains the SSH private key and k3s token, so keeping it local and ignored by Git is safer than a shared bucket.
- **Consequence and trade-off.** Only one person can apply. Losing the state file orphans resources, which are found by the `Project` tag and deleted by hand. State must never be committed.
- **Status.** Decided. **Chapters:** 13, 16.

### D-005 Python 3.12 with FastAPI for both services

- **Decision.** Both services use Python 3.12, FastAPI and Uvicorn.
- **Alternatives considered.** Node.js with Express; Go with `net/http`.
- **Why.** Both students know Python, the `kubernetes`, `redis` and `boto3` clients are first class, and FastAPI gives typed validation and an ASGI hook for D-009. The service is small and the CPU load is deliberate, so raw speed is not a goal.
- **Consequence and trade-off.** Python images are larger than Go images. Per-pod throughput is low, which suits the game.
- **Status.** Decided. **Chapters:** 7, 10.

### D-006 One Redis pod without persistence

- **Decision.** Redis 7 runs as one Deployment replica with no volume and no append-only file.
- **Alternatives considered.** Amazon ElastiCache; Redis with Sentinel; Redis with a PersistentVolume; keeping state in the board process.
- **Why.** Scores and players are valid only for one session. ElastiCache adds cost, a subnet group and security group wiring. Pub/sub is needed so any number of API pods can publish to the single board.
- **Consequence and trade-off.** A Redis restart loses scores and players in the middle of a round. The NetworkPolicy and a liveness probe keep restarts rare; the board shows `redis_error` while it is down.
- **Status.** Decided. **Chapters:** 8, 14.

### D-007 Server-sent events for the board, polling for phones

- **Decision.** The projector page opens one `EventSource` on `/events`. Phones poll `/lite` every 1 second.
- **Alternatives considered.** WebSockets for everything; long polling; polling for the board as well.
- **Why.** The board needs frequent one-way pushes; SSE works through the ALB, reconnects by itself and needs no library. Phones need only phase and a few numbers, so polling avoids holding hundreds of connections open.
- **Consequence and trade-off.** Some proxies buffer streams. The response sets `X-Accel-Buffering: no`, sends keep-alive comments every 15 s, and the ALB idle timeout is 120 s. If a venue network still buffers, the host uses a hotspot.
- **Status.** Decided. **Chapters:** 7, 9, 11.

### D-008 No front-end framework and no build step

- **Decision.** Each page is one HTML file with inline CSS and plain JavaScript, served by the board.
- **Alternatives considered.** React, Vue or Svelte with a bundler; HTMX.
- **Why.** Two small pages, no routing, and a coding agent can edit one file without a toolchain. No Node build in the image and no dependency audit for the browser.
- **Consequence and trade-off.** Manual DOM updates. The rule is `textContent`, never `innerHTML`, for any player-supplied string (XSS control).
- **Status.** Decided. **Chapters:** 11.

### D-009 Latency is measured at ASGI entry

- **Decision.** A pure ASGI middleware records the time when the request arrives and subtracts it when the response is ready. That value is `ms` in the event.
- **Alternatives considered.** Time inside the handler (the prototype); client round-trip time; ALB access logs.
- **Why.** Timing inside the handler misses the time a request waits for a free worker thread. Under saturation that wait is almost the whole latency, and it is exactly what the game is about. Client round-trip time includes the phone and radio network and cannot be trusted.
- **Consequence and trade-off.** The value excludes the ALB and the network. It is therefore a lower bound of what a player feels. The client round-trip is also recorded as `rtt` for comparison only.
- **Status.** Decided. **Chapters:** 7, 9, 10.

### D-010 A board restart resets the round

- **Decision.** Phase, clock and breach counter live in board memory only. After a restart the phase is LOBBY; players and scores stay in Redis.
- **Alternatives considered.** Persist the phase in Redis; run two boards with leader election.
- **Why.** A board restart is rare and takes about 15 seconds. State in Redis would need locking between replicas and a clock that survives restarts.
- **Consequence and trade-off.** A restart in the middle of a battle ends it. The host starts a new round. Documented in the runbook.
- **Status.** Decided. **Chapters:** 4, 6, 10.

### D-011 CPU burn uses thread CPU time

- **Decision.** `burn_cpu(ms)` loops until `time.thread_time()` has advanced by `ms` milliseconds.
- **Alternatives considered.** `time.sleep` (uses no CPU); a wall-clock busy loop; a fixed number of hash iterations.
- **Why.** Sleeping would never raise CPU, so the HPA would never react. A wall-clock loop stops early when the thread is descheduled, so it burns less CPU when the pod is overloaded, which hides the effect. Thread time makes every tap cost exactly `WORK_MS` of CPU.
- **Consequence and trade-off.** Under a CPU limit the wall time of a tap grows with throttling. That growth is the latency the game measures.
- **Status.** Decided. **Chapters:** 10, 15.

### D-012 HPA targets 50 percent CPU

- **Decision.** `storm-api` scales between 2 and 10 pods at 50 percent average CPU of the request (250 m).
- **Alternatives considered.** 70 percent target; custom metric (requests per second); KEDA.
- **Why.** metrics-server already runs in k3s. 50 percent leaves headroom while new pods start (about 15 to 20 seconds). CPU is the resource the game burns on purpose.
- **Consequence and trade-off.** More pods than strictly needed at moderate load. The cap of 10 is limited by node CPU, which is the point of the finale.
- **Status.** Decided. **Chapters:** 14, 15.

### D-013 Worker nodes scale on CPU with an Auto Scaling Group

- **Decision.** A target-tracking policy keeps average group CPU at 60 percent. No Cluster Autoscaler.
- **Alternatives considered.** Cluster Autoscaler for k3s; Karpenter (EKS only); scheduled scaling; step scaling.
- **Why.** The course teaches ASG policies. Cluster Autoscaler on k3s needs extra credentials and configuration that cost more time than the benefit.
- **Consequence and trade-off.** CPU is a proxy: Pending pods use no CPU, so the group reacts after nodes are busy, with a delay of about 3 to 5 minutes. Rounds are 150 seconds, so the machine loop is shown in a longer finale (100 bots for 10 minutes). Stated honestly.
- **Status.** Decided. **Chapters:** 13, 15.

### D-014 ASG health check type is EC2

- **Decision.** `health_check_type = "EC2"`, grace period 300 s, instance warm-up 180 s.
- **Alternatives considered.** Health check type `ELB`.
- **Why.** With `ELB` the group would terminate every worker while the app is not deployed yet or while Traefik answers 404, creating an endless replace loop.
- **Consequence and trade-off.** A worker whose pods are broken is not replaced automatically. Machine failure is still detected.
- **Status.** Decided. **Chapters:** 13, 17.

### D-015 Public subnets and no NAT gateway

- **Decision.** Two public subnets; all nodes have public IPs; no NAT gateway or private subnets.
- **Alternatives considered.** Private subnets with a NAT gateway; VPC endpoints; SSM Session Manager.
- **Why.** A NAT gateway costs about $0.045 per hour plus data and extra setup. Nodes must reach the internet for k3s and image downloads.
- **Consequence and trade-off.** Largest conscious security weakness. Security groups restrict inbound traffic to the ALB and one operator address (T9 in chapter 16).
- **Status.** Decided. **Chapters:** 13, 16.

### D-016 Traffic path: ALB to node port 80 to Traefik

- **Decision.** The ALB forwards HTTP port 80 to every node. The k3s service load balancer on each node forwards to Traefik, which routes by path.
- **Alternatives considered.** Network Load Balancer; NodePort with a high port; AWS Load Balancer Controller.
- **Why.** No extra software; the path is the k3s default; any node can accept traffic for any pod.
- **Consequence and trade-off.** Health checks pass through Traefik and a pod, so a node without a ready API pod shows unhealthy. This is acceptable because the API is spread over nodes.
- **Status.** Decided. **Chapters:** 7, 13, 14.

### D-017 HTTP only

- **Decision.** The ALB listens on port 80 only. No certificate and no domain.
- **Alternatives considered.** HTTPS with ACM and a purchased domain; self-signed certificate.
- **Why.** No domain budget. ACM certificates need a domain you control.
- **Consequence and trade-off.** The host key travels in clear text in the URL (T1, T10). Mitigated by one-time keys per deployment and a mobile hotspot.
- **Status.** Decided. **Chapters:** 9, 16.

### D-018 No accounts; the host key travels in the query string

- **Decision.** Players are anonymous names. Host actions require `?key=` matching a Secret.
- **Alternatives considered.** Header `X-Host-Key`; HTTP basic authentication; OIDC login.
- **Why.** One host, one laptop, one URL that can be bookmarked and opened on a projector. Nothing sensitive is protected.
- **Consequence and trade-off.** The key appears in browser history. Never log full URLs with `key=`. Compared in constant time.
- **Status.** Decided. **Chapters:** 9, 16.

### D-019 Fixed-window rate limit per player

- **Decision.** Each player may send 12 taps per second: `INCR` a per-second key, set it to expire after 2 seconds, reject above 12 with 429.
- **Alternatives considered.** Sliding window; token bucket in a Lua script; no limit.
- **Why.** The cap only stops scripted floods. Two Redis commands in one pipeline are enough.
- **Consequence and trade-off.** See D-037 for the boundary burst.
- **Status.** Decided. **Chapters:** 8, 9.

### D-020 The API does not gate taps by game phase; the leaderboard freezes at OVER

- **Decision.** `/api/fire` works in every phase. The board stops reading scores for the leaderboard when the phase becomes OVER.
- **Alternatives considered.** Refuse taps outside BATTLE.
- **Why.** Practice taps in LOBBY and the long finale (100 bots for 10 minutes) both need load outside a round. Gating would add a Redis read on every tap.
- **Consequence and trade-off.** Taps after OVER still burn CPU and change the Redis score. The frozen leaderboard hides them from the audience.
- **Status.** Decided. **Chapters:** 4, 9, 10.

### D-021 Scoring

- **Decision.** A tap scores +1. A tap made while the power-up is active scores +`HEAVY_MULT` (5).
- **Alternatives considered.** Score by latency inflicted; time-based scoring.
- **Why.** The leaderboard is a social feature, not a balance mechanism. Simple points are visible and fair to a first-time player.
- **Consequence and trade-off.** Power-up users lead the board. This is intended: they also cause the most load.
- **Status.** Decided. **Chapters:** 4.

### D-022 Power-up rules

- **Decision.** One per player per round, lasting `POWER_SECONDS` (10). Heavy taps cost `WORK_MS x HEAVY_MULT` of CPU. The one-use key includes the round id.
- **Alternatives considered.** Cooldown-based power-up; unlimited use; team power-up.
- **Why.** Staggered power-ups create a close finale; one use per round prevents spam; the round id re-enables it in the next round without a reset.
- **Consequence and trade-off.** Two power-ups at once overwhelm the cloud (scenario C in chapter 15). Balance depends on players spreading their use.
- **Status.** Decided. **Chapters:** 4, 15.

### D-023 Bots are always labeled

- **Decision.** Every bot joins as `BOT-<tag>-NN`. The board shows the label. The video says when bots run.
- **Alternatives considered.** Unlabeled bots that look like players.
- **Why.** Honesty in the demo, video and report; examiners can separate human and simulated load.
- **Consequence and trade-off.** The leaderboard contains bot names. Report numbers state how many players were human.
- **Status.** Decided. **Chapters:** 12, 16.

### D-024 Container image hardening

- **Decision.** Base `python:3.12-slim`; run as uid 10001; read-only root file system with an in-memory `/tmp`; all capabilities dropped; no privilege escalation; no service-account token for the API.
- **Alternatives considered.** Distroless; Alpine; running as root.
- **Why.** Slim keeps glibc wheels and a shell for debugging. The settings cost nothing and are standard checks.
- **Consequence and trade-off.** A shell inside the container is available for debugging; an attacker would also have it. Distroless would remove it at a debugging cost.
- **Status.** Decided. **Chapters:** 10, 14, 16.

### D-025 Node instance role with IMDSv2 and hop limit 2

- **Decision.** The workers and server use an instance profile that allows `s3:PutObject` on `results/*`. IMDSv2 is required; the hop limit is 2 so pod containers can reach it.
- **Alternatives considered.** Access keys in a Secret; IRSA (EKS only); kube2iam.
- **Why.** No long-lived keys exist anywhere.
- **Consequence and trade-off.** Any pod on a node can use the role (T5, T12). The role is write-only on one prefix.
- **Status.** Decided. **Chapters:** 13, 16.

### D-026 Kubernetes RBAC

- **Decision.** Only `storm-board` has a ServiceAccount with rights: `get`, `list`, `watch` on pods and `get`, `list` on HPAs, both in `storm`. The API pods do not mount a token.
- **Alternatives considered.** Default service account; cluster-admin.
- **Why.** Least privilege; the board needs only to read.
- **Consequence and trade-off.** A new read need requires a manifest change (see D-041).
- **Status.** Decided. **Chapters:** 14, 16.

### D-027 NetworkPolicy isolates Redis

- **Decision.** Redis accepts ingress only from pods labeled `app=storm-api` or `app=storm-board`.
- **Alternatives considered.** No policy; install Calico.
- **Why.** k3s includes a policy controller. A policy gives a simple on-camera proof (chapter 16).
- **Consequence and trade-off.** A compromised API pod can still reach Redis.
- **Status.** Decided. **Chapters:** 14, 16.

### D-028 Secrets

- **Decision.** The host key is a Kubernetes Secret `storm-secrets` (key `host-key`) created by a command, never stored in files.
- **Alternatives considered.** Sealed Secrets; SOPS; AWS Secrets Manager with a CSI driver.
- **Why.** Smallest working solution; no key in Git.
- **Consequence and trade-off.** The Secret is stored unencrypted in k3s's datastore. Acceptable for a short-lived demo.
- **Status.** Decided. **Chapters:** 14, 16.

### D-029 Round results go to S3

- **Decision.** Saving a finished round writes `results/round-<id>-<epoch>.json` using the instance role.
- **Alternatives considered.** DynamoDB; RDS; local file; no persistence.
- **Why.** S3 is a course service, gives the least-privilege proof, and needs no schema.
- **Consequence and trade-off.** No query capability. The report graph script reads the JSON by hand.
- **Status.** Decided. **Chapters:** 8, 13.

### D-030 Observability through the board and kubectl

- **Decision.** The board is the dashboard. Evidence comes from `kubectl describe hpa`, ASG activity history and CloudWatch alarms.
- **Alternatives considered.** kube-prometheus-stack; CloudWatch Container Insights.
- **Why.** Prometheus and Grafana need memory the small nodes do not have, and time.
- **Consequence and trade-off.** No historical metrics beyond the saved round JSON.
- **Status.** Decided. **Chapters:** 17.

### D-031 Testing stack

- **Decision.** `pytest`, `httpx`, `fakeredis`, `moto`, `ruff`, `terraform validate`, `kubernetes-validate`, `pip-audit`; Playwright is optional for UI checks.
- **Alternatives considered.** Real Redis in tests; no automated UI tests.
- **Why.** Fast tests need no network. The real stack is covered by scripted platform tests.
- **Consequence and trade-off.** Fakes may differ from real services, so every fake-based test has a platform counterpart.
- **Status.** Decided. **Chapters:** 18.

### D-032 Pinned dependencies

- **Decision.** `fastapi==0.115.6`, `uvicorn==0.32.1`, `redis==5.2.1`, `kubernetes==31.0.0`, `boto3==1.35.81`, `qrcode==8.0`.
- **Alternatives considered.** Unpinned or range-pinned dependencies.
- **Why.** Repeatable builds; the tested prototype used these versions.
- **Consequence and trade-off.** Security updates are manual. `pip-audit` runs before release.
- **Status.** Decided. **Chapters:** 6, 10, 18.

### D-033 One repository with fixed folders

- **Decision.** `services/api`, `services/board`, `tools`, `infra`, `k8s`, `docs/prd`, `.claude`, plus root files.
- **Alternatives considered.** Separate repositories per service.
- **Why.** Two students and one agent: one place to read and one commit history.
- **Consequence and trade-off.** No independent versioning of services (not needed).
- **Status.** Decided. **Chapters:** 19, Appendix G.

### D-034 Claude Code kit layout

- **Decision.** `AGENTS.md` is the neutral instruction file; `CLAUDE.md` imports it with `@AGENTS.md`; `plan.md`, `decision.md` and `skills.md` are root files; skills are in `.claude/skills/<name>/SKILL.md`; subagents in `.claude/agents/`; permissions in `.claude/settings.json`.
- **Alternatives considered.** One large `CLAUDE.md`; the PDF as the only context; only Markdown notes.
- **Why.** Claude Code loads `CLAUDE.md` and the `.claude` folder; it does not load a bare `AGENTS.md`, `skills.md` or `agents.md`. Skills load on demand, which keeps the always-loaded context small.
- **Consequence and trade-off.** Root `skills.md` is only a human index. Other tools that read `AGENTS.md` also work.
- **Status.** Decided. **Chapters:** Appendix G.

### D-035 HPA scaling behaviour

- **Decision.** Scale up: no stabilization, up to the larger of 100 percent or 4 pods per 15 s. Scale down: stabilization 60 s, up to 2 pods per 15 s.
- **Alternatives considered.** Kubernetes defaults (scale down stabilization 300 s).
- **Why.** A 150-second game and a short video need visible scale-up and scale-down within a few minutes.
- **Consequence and trade-off.** Scale down may flap if the load oscillates. 60 seconds smooths that.
- **Status.** Decided. **Chapters:** 14, 15.

### D-036 Probes are tolerant under load

- **Decision.** Readiness every 5 s, timeout 3 s, 3 failures; liveness after 10 s, every 10 s, timeout 5 s, 6 failures.
- **Alternatives considered.** Tight probes; no liveness probe.
- **Why.** A saturated pod answers `/api/health` slowly. Tight liveness probes restart it and make the problem worse.
- **Consequence and trade-off.** A really hung pod is killed after about 60 seconds.
- **Status.** Decided. **Chapters:** 14.

### D-037 Accept the boundary burst of a fixed window

- **Decision.** A client can send up to 24 taps within a few milliseconds across a second boundary.
- **Alternatives considered.** Replace the limit with a sliding window.
- **Why.** The burst is 24 taps of 50 ms, far below any capacity concern with the 300-player cap.
- **Consequence and trade-off.** Documented so nobody reports it as a bug.
- **Status.** Decided. **Chapters:** 8.

### D-038 Initial round constants

- **Decision.** `ROUND_SECONDS` 150, `GRACE_SECONDS` 45, `THRESHOLD_MS` 500, `BREACH_SECONDS` 20, `WORK_MS` 50, `HEAVY_MULT` 5, `POWER_SECONDS` 10, `RATE_LIMIT` 12 per second, `MAX_PLAYERS` 300 are environment variables. The p95 window (10 s), minimum samples (5) and banner time (8 s) are code constants.
- **Alternatives considered.** Hard-coded values.
- **Why.** Long enough for the HPA to react; short enough for a video.
- **Consequence and trade-off.** The numbers are estimates. They are tuned in milestone M6 by changing one value at a time; the final values are recorded in `decision.md`.
- **Status.** Decided (to be tuned). **Chapters:** 4, 15.

### D-039 p95 rule

- **Decision.** p95 uses the nearest-rank index `round(0.95 x (n - 1))` over a 10-second window; fewer than 5 samples means undefined and resets the breach counter.
- **Alternatives considered.** Mean latency; p99; median.
- **Why.** p95 is a common service objective. It ignores one slow outlier but reacts to a sustained problem, and works with five players.
- **Consequence and trade-off.** Small samples are noisy; the minimum of 5 and the reset prevent false wins.
- **Status.** Decided. **Chapters:** 4, 15.

### D-040 Leaderboard shows the top 5

- **Decision.** The board shows five rows; bots are included and labeled.
- **Alternatives considered.** Top 10; all players.
- **Why.** Readable on a projector at a distance.
- **Consequence and trade-off.** Players below fifth place see their rank on the phone only.
- **Status.** Decided. **Chapters:** 11.

### D-041 Board may list nodes (read-only)

- **Decision.** A ClusterRole `storm-board-nodes` allows `get` and `list` on `nodes`, bound to the board's ServiceAccount.
- **Alternatives considered.** Drop the node column; give the board broader rights.
- **Why.** FR-B-07 needs the node name and readiness. Nodes are cluster-scoped, so a namespaced Role cannot grant them.
- **Consequence and trade-off.** The board can see node names and labels cluster-wide, which is harmless in this stack.
- **Status.** Decided. **Chapters:** 10, 14.

## 21.3 Rules for new decisions

1. Use the next free id (`D-042`, `D-043`, ...). Never reuse an id.
2. Write the same five parts: decision, alternatives, why, consequence, status.
3. A change to an existing decision is a new record that says "Supersedes D-0xx"; the old record keeps its text and gets the status `Superseded by D-0yy`.
4. A decision that changes a requirement id, a field name, an endpoint or a constant also updates the matching chapter or Appendix C in the same commit.
5. A decision that spends money or opens a port needs a human yes before it is applied.
