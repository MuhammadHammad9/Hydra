# decision.md: Tap Storm decisions

Decisions marked **Decided** are binding. Do not change behaviour that a Decided record covers without writing a new record that supersedes it. Rationale, alternatives and consequences for D-001 to D-041 are in `docs/prd/21-decision-log.md`; this file keeps the rule itself so it is always in context.

## Index of decisions from the PRD

| ID | Title | Status |
|---|---|---|
| D-001 | Product name is configurable | Decided (default `Tap Storm`, confirmed D-044) |
| D-002 | AWS region | Superseded by D-049 (`us-east-1`) |
| D-003 | k3s on EC2 instead of EKS | Decided |
| D-004 | Terraform in one folder with local state | Decided |
| D-005 | Python 3.12 with FastAPI for both services | Decided |
| D-006 | One Redis pod without persistence | Decided |
| D-007 | Server-sent events for the board, polling for phones | Decided (phone poll period superseded by D-042) |
| D-008 | No front-end framework and no build step | Decided |
| D-009 | Latency is measured at ASGI entry | Decided |
| D-010 | A board restart resets the round | Decided |
| D-011 | CPU burn uses thread CPU time | Decided (inner loop body changed by D-051) |
| D-012 | HPA targets 50 percent CPU | Decided |
| D-013 | Worker nodes scale on CPU with an Auto Scaling Group | Decided |
| D-014 | ASG health check type is EC2 | Decided |
| D-015 | Public subnets and no NAT gateway | Decided |
| D-016 | Traffic path: ALB to node port 80 to Traefik | Decided |
| D-017 | HTTP only | Decided |
| D-018 | No accounts; the host key travels in the query string | Superseded by D-056 (admin login) |
| D-019 | Fixed-window rate limit per player | Decided |
| D-020 | The API does not gate taps by game phase; the leaderboard freezes at OVER | Decided |
| D-021 | Scoring | Decided |
| D-022 | Power-up rules | Decided |
| D-023 | Bots are always labeled | Decided |
| D-024 | Container image hardening | Decided |
| D-025 | Node instance role with IMDSv2 and hop limit 2 | Decided |
| D-026 | Kubernetes RBAC | Decided |
| D-027 | NetworkPolicy isolates Redis | Decided |
| D-028 | Secrets | Decided |
| D-029 | Round results go to S3 | Decided |
| D-030 | Observability through the board and kubectl | Decided |
| D-031 | Testing stack | Decided |
| D-032 | Pinned dependencies | Decided (fastapi pin superseded by D-047) |
| D-033 | One repository with fixed folders | Decided |
| D-034 | Claude Code kit layout | Decided |
| D-035 | HPA scaling behaviour | Decided |
| D-036 | Probes are tolerant under load | Decided |
| D-037 | Accept the boundary burst of a fixed window | Decided |
| D-038 | Initial round constants | Decided (to be tuned) |
| D-039 | p95 rule | Decided |
| D-040 | Leaderboard shows the top 5 | Decided |
| D-041 | Board may list nodes (read-only) | Decided |
| D-042 | Phones poll `/lite` every 2 seconds | Decided (confirmed D-044) |
| D-043 | Plan coverage is checked by a script, and the kit gains a feature register | Decided |
| D-044 | Open questions Q-01 to Q-06 settled by the plan defaults | Decided (Q-06 superseded by D-048, Q-01 region by D-049) |
| D-045 | The API shortens the GIL switch interval and turns off the access log | Decided (confirm in T-051) |
| D-046 | Phone score and rank come from the phone and one stream frame, not from `/lite` | Decided (empty-poll rule superseded by D-052; rank and stream read superseded by D-058) |
| D-047 | fastapi 0.168.1 and starlette 1.10.0 replace fastapi 0.115.6 | Decided |
| D-048 | The repository Hydra is public from 2026-12-15 (supersedes the Q-06 default) | Decided |
| D-049 | Region is us-east-1; AWS access is an IAM user, pip is removed from images | Decided |
| D-050 | Nodes are t3.small | Decided |
| D-051 | `burn_cpu` hashes with SHA-256 so it releases the GIL | Decided (confirm on the pod in T-051) |
| D-052 | An empty player list makes the phone probe, not leave | Decided |
| D-053 | Board defaults follow D-050: `t3.small`, cost estimate $0.10 per hour | Decided (replace the estimate in T-024) |
| D-054 | `/host/start` answers 409 while a round runs | Decided |
| D-055 | The board stops within 3 s on SIGTERM even with open streams | Decided |
| D-056 | Admin login with a hashed password protects the projector, its stream and the host actions | Decided (supersedes D-018) |
| D-057 | Admin controls: join lock, remove a player, announcements, player list, admin log | Decided |
| D-058 | Game layer: live rank, awards, feed, countdown, lobby wall, session tally | Decided (supersedes part of D-046) |
| D-059 | Admin ports may allow a second /32 address | Decided |
| D-060 | An S3-triggered Lambda keeps a season leaderboard | Decided (confirm on AWS in T-045) |
| D-061 | Accurate readings: battle-only p95, cost rate from nodes, live power-up values | Decided (refines D-039 and D-053) |
| D-062 | Live CloudWatch dashboard, alarms to SNS, results bucket lifecycle, optional scheduled pre-warm | Decided (confirm on AWS in T-046) |
| D-063 | Incident timeline: the board measures self-healing (MTTD and MTTR) | Decided (confirm on AWS in T-062, T-063) |
| D-064 | A calibrated flash-sale simulator predicts each round before it is paid for | Decided ([M] model only) |
| D-065 | The admin adds bots from the console; phones count a tap when it is sent | Decided |
| D-066 | A round is 15 s of warm-up and 60 s of battle | Decided (balance tuned in D-068) |
| D-067 | The live stream is compressed; the admin console gets one snapshot per second | Decided |
| D-068 | Players win after 40 s of breach in a 60 s battle | Decided (supersedes `BREACH_SECONDS` of D-038) |
| D-069 | A placeholder pod reserves room for the control plane on the server | Decided |
| D-070 | Idle connections outlive the router, and API pods pause 5 s before they stop | Decided |
| D-071 | Redis and the board run on the server node | Decided |
| D-072 | Behind the ALB the login limiter counts per network path, not per visitor | Superseded by D-073 |
| D-073 | The board reads the visitor's address from the right of X-Forwarded-For; Traefik trusts private hops | Decided |

## The rules

- **D-001 Product name is configurable.** The display name is the setting `GAME_TITLE` (default `Tap Storm`). Repository and AWS resources use the `project_name` variable (default `tapstorm`).
- **D-002 AWS region (superseded by D-049: the region is `us-east-1`).** The preferred region is `ap-south-1` (Mumbai), set in `terraform.tfvars`. The default in `variables.tf` stays `us-east-1` because every account type, including Learner Lab, has it.
- **D-003 k3s on EC2 instead of EKS.** Kubernetes is k3s: one server node and workers from an Auto Scaling Group, all EC2.
- **D-004 Terraform in one folder with local state.** All AWS resources are in `infra/`, one root module, state stored in the local file `terraform.tfstate`.
- **D-005 Python 3.12 with FastAPI for both services.** Both services use Python 3.12, FastAPI and Uvicorn.
- **D-006 One Redis pod without persistence.** Redis 7 runs as one Deployment replica with no volume and no append-only file.
- **D-007 Server-sent events for the board, polling for phones.** The projector page opens one `EventSource` on `/events`. Phones poll `/lite` (period set by D-042: 2 seconds; the original text said 1 second).
- **D-008 No front-end framework and no build step.** Each page is one HTML file with inline CSS and plain JavaScript, served by the board.
- **D-009 Latency is measured at ASGI entry.** A pure ASGI middleware records the time when the request arrives and subtracts it when the response is ready. That value is `ms` in the event.
- **D-010 A board restart resets the round.** Phase, clock and breach counter live in board memory only. After a restart the phase is LOBBY; players and scores stay in Redis.
- **D-011 CPU burn uses thread CPU time.** `burn_cpu(ms)` loops until `time.thread_time()` has advanced by `ms` milliseconds. (D-051: the work inside the loop is SHA-256 hashing, which releases the GIL.)
- **D-012 HPA targets 50 percent CPU.** `storm-api` scales between 2 and 10 pods at 50 percent average CPU of the request (250 m).
- **D-013 Worker nodes scale on CPU with an Auto Scaling Group.** A target-tracking policy keeps average group CPU at 60 percent. No Cluster Autoscaler.
- **D-014 ASG health check type is EC2.** `health_check_type = "EC2"`, grace period 300 s, instance warm-up 180 s.
- **D-015 Public subnets and no NAT gateway.** Two public subnets; all nodes have public IPs; no NAT gateway or private subnets.
- **D-016 Traffic path: ALB to node port 80 to Traefik.** The ALB forwards HTTP port 80 to every node. The k3s service load balancer on each node forwards to Traefik, which routes by path.
- **D-017 HTTP only.** The ALB listens on port 80 only. No certificate and no domain.
- **D-018 No accounts; the host key travels in the query string (superseded by D-056).** Players are anonymous names. Host actions require `?key=` matching a Secret. (D-056: players stay anonymous; the admin logs in with a password, and scripts send the host key in an `X-Host-Key` header.)
- **D-019 Fixed-window rate limit per player.** Each player may send 12 taps per second: `INCR` a per-second key, set it to expire after 2 seconds, reject above 12 with 429.
- **D-020 The API does not gate taps by game phase; the leaderboard freezes at OVER.** `/api/fire` works in every phase. The board stops reading scores for the leaderboard when the phase becomes OVER.
- **D-021 Scoring.** A tap scores +1. A tap made while the power-up is active scores +`HEAVY_MULT` (5).
- **D-022 Power-up rules.** One per player per round, lasting `POWER_SECONDS` (10). Heavy taps cost `WORK_MS x HEAVY_MULT` of CPU. The one-use key includes the round id.
- **D-023 Bots are always labeled.** Every bot joins as `BOT-<tag>-NN`. The board shows the label. The video says when bots run.
- **D-024 Container image hardening.** Base `python:3.12-slim`; run as uid 10001; read-only root file system with an in-memory `/tmp`; all capabilities dropped; no privilege escalation; no service-account token for the API.
- **D-025 Node instance role with IMDSv2 and hop limit 2.** The workers and server use an instance profile that allows `s3:PutObject` on `results/*`. IMDSv2 is required; the hop limit is 2 so pod containers can reach it.
- **D-026 Kubernetes RBAC.** Only `storm-board` has a ServiceAccount with rights: `get`, `list`, `watch` on pods and `get`, `list` on HPAs, both in `storm`. The API pods do not mount a token.
- **D-027 NetworkPolicy isolates Redis.** Redis accepts ingress only from pods labeled `app=storm-api` or `app=storm-board`.
- **D-028 Secrets.** The host key is a Kubernetes Secret `storm-secrets` (key `host-key`) created by a command, never stored in files.
- **D-029 Round results go to S3.** Saving a finished round writes `results/round-<id>-<epoch>.json` using the instance role.
- **D-030 Observability through the board and kubectl.** The board is the dashboard. Evidence comes from `kubectl describe hpa`, ASG activity history and CloudWatch alarms.
- **D-031 Testing stack.** `pytest`, `httpx`, `fakeredis`, `moto`, `ruff`, `terraform validate`, `kubernetes-validate`, `pip-audit`; Playwright is optional for UI checks.
- **D-032 Pinned dependencies.** `fastapi==0.115.6`, `uvicorn==0.32.1`, `redis==5.2.1`, `kubernetes==31.0.0`, `boto3==1.35.81`, `qrcode==8.0`.
- **D-033 One repository with fixed folders.** `services/api`, `services/board`, `tools`, `infra`, `k8s`, `docs/prd`, `.claude`, plus root files.
- **D-034 Claude Code kit layout.** `AGENTS.md` is the neutral instruction file; `CLAUDE.md` imports it with `@AGENTS.md`; `plan.md`, `decision.md` and `skills.md` are root files; skills are in `.claude/skills/<name>/SKILL.md`; subagents in `.claude/agents/`; permissions in `.claude/settings.json`.
- **D-035 HPA scaling behaviour.** Scale up: no stabilization, up to the larger of 100 percent or 4 pods per 15 s. Scale down: stabilization 60 s, up to 2 pods per 15 s.
- **D-036 Probes are tolerant under load.** Readiness every 5 s, timeout 3 s, 3 failures; liveness after 10 s, every 10 s, timeout 5 s, 6 failures.
- **D-037 Accept the boundary burst of a fixed window.** A client can send up to 24 taps within a few milliseconds across a second boundary.
- **D-038 Initial round constants.** `ROUND_SECONDS` 150, `GRACE_SECONDS` 45, `THRESHOLD_MS` 500, `BREACH_SECONDS` 20, `WORK_MS` 50, `HEAVY_MULT` 5, `POWER_SECONDS` 10, `RATE_LIMIT` 12 per second, `MAX_PLAYERS` 300 are environment variables. The p95 window (10 s), minimum samples (5) and banner time (8 s) are code constants.
- **D-039 p95 rule.** p95 uses the nearest-rank index `round(0.95 x (n - 1))` over a 10-second window; fewer than 5 samples means undefined and resets the breach counter.
- **D-040 Leaderboard shows the top 5.** The board shows five rows; bots are included and labeled.
- **D-041 Board may list nodes (read-only).** A ClusterRole `storm-board-nodes` allows `get` and `list` on `nodes`, bound to the board's ServiceAccount.

## Rules for new decisions

1. Use the next free id (`D-042` onward). Never reuse an id.
2. Write: Decision, Alternatives considered, Why, Consequence and trade-off, Status, Date and task.
3. A change to an existing decision is a new record that says `Supersedes D-0xx`; mark the old one `Superseded by D-0yy`.
4. If a decision changes a contract (field, endpoint, key, constant), update the code, tests and the PRD chapter or Appendix C in the same commit.
5. A decision that spends money, opens a port or weakens a control needs a human yes first.
6. Use the `record-decision` skill.

## Decisions made during the build

(append new records here, newest last)

### D-042 Phones poll `/lite` every 2 seconds
- **Decision.** The phone page polls `GET /lite` every 2 seconds. Fire taps are not affected: they run on their own 100 ms loop.
- **Alternatives considered.** Poll every 1 second, as in D-007, Appendix C.3 and the kit's first AGENTS.md. Poll every 5 seconds to cut load further.
- **Why.** The PRD disagrees with itself. FR-P-05 (a MUST requirement), journey J1, section 8.5 and section 9.5 say 2 seconds; D-007, Appendix C.3 and the old agent notes say 1 second. 2 seconds halves the read load at 300 players (150 requests per second instead of 300) and the phone only needs phase, clock and winner, which change slowly. The requirement is a MUST and has a test; the 1 second text is in a decision record and an appendix, so the requirement wins by default and the human can still overrule it in T-003.
- **Consequence and trade-off.** A phone may show a phase change up to 2 seconds late (the projector is the main display and streams every 250 ms). The text of D-007, Appendix C.3 and the PRD PDF still say 1 second; `docs/prd/` is not edited without human approval, so this record is the override until T-003.
- **Status.** Decided (default). Partly supersedes D-007 (poll period only). Confirm or change in T-003.
- **Date and task.** 2026-12-15, plan preparation; confirm in T-003.

### D-043 Plan coverage is checked by a script, and the kit gains a feature register
- **Decision.** `scripts/check_plan_coverage.py` reads the requirement, test, goal, risk and evidence ids from the PRD and fails if any is not cited by a task in `plan.md`. `docs/features.md` is the feature register and must cite every FR and NFR. `docs/plan-traceability.md` is generated from the same data. `verify.sh` runs the check. Two skills are added to the kit (`plan-status`, `demo-day`), the plan grows from 36 to 43 tasks (T-039, T-043, T-063, T-071, T-083, T-084, T-093), and `.gitattributes` and `.editorconfig` are added.
- **Alternatives considered.** Keep the kit's 36-task plan and rely on the code-reviewer subagent to notice gaps. Write the traceability table by hand.
- **Why.** The first run of the checker against the kit's plan found 4 FR, 35 NFR, 8 TC, 5 goals, 18 risks and 21 evidence items uncited, including viva preparation, demo readiness and the pre-deploy dependency audit (FR-S-10) that the PRD wants before the first AWS deploy. A script cannot forget an id; a reviewer can. `.gitattributes` is needed because Git for Windows converts `.sh` and `.tpl` files to CRLF, which breaks bash and cloud-init.
- **Consequence and trade-off.** Total estimate rises from 44.0 to about 49 task-hours (A 38, B 34 with shared tasks counted for both), so the 5 day schedule has less slack; the contingency list (PRD 19.9) still applies. The checker is the only new code and has no dependencies beyond the Python standard library.
- **Status.** Decided.
- **Date and task.** 2026-12-15, plan preparation.

### D-044 Open questions Q-01 to Q-06 settled by the plan defaults
- **Decision.** The human kept every default in `plan.md` (Open questions): Q-01 personal AWS account, region `ap-south-1`; Q-02 Docker Hub, public images; Q-03 3-day plan and a 7 minute video; Q-04 no course container tool required (k3s justified in D-003); Q-05 `GAME_TITLE=Tap Storm` (the GitHub repository stays named Hydra); Q-06 the repository stays private until grading is over. D-042 (phone poll every 2 s) is confirmed.
- **Alternatives considered.** Change any default (another region, GHCR, another display name). Not chosen.
- **Why.** The human accepted the defaults when asked in T-003. `ap-south-1` is a preference (D-002); `variables.tf` keeps `us-east-1` as its default so Learner Lab accounts still work.
- **Consequence and trade-off.** If the account turns out to be Learner Lab (R-01), the region and the IAM role (`existing_instance_profile`) must change; that needs a new record. The visibility of the GitHub repository Hydra was not checked by Claude and is still the human's to confirm before the first push.
- **Status.** Decided. Settles D-001 and D-002 by default.
- **Date and task.** 2026-12-15, T-003.

### D-045 The API shortens the GIL switch interval to 0.5 ms and turns off the access log
- **Decision.** `storm-api` calls `sys.setswitchinterval(0.0005)` at start-up (`tune_gil()` in the lifespan handler) and runs uvicorn with `--no-access-log`.
- **Alternatives considered.** Leave Python's default 5 ms switch interval, as the PRD design implies (10.1). Run the health check in a separate process or port.
- **Why.** FR-A-01 needs `/api/health` under 50 ms while 40 worker threads spin. In a local test (Windows, 40 concurrent 200 ms taps) the default interval gave first health calls of 100 to 440 ms, which would fail a readiness probe; 0.5 ms gave 3 to 114 ms in the first samples and about 2 ms afterwards [P: local, not yet measured on the pod]. The access log is one line per request, which FR-A-13 and D-030 forbid.
- **Consequence and trade-off.** More thread switches per second, slightly more overhead per tap; it must be re-measured on the pod (T-051, NFR-PF-01) and the value is a tuning knob if it hurts throughput. The 5 ms default is not tested against the 500m limit yet.
- **Status.** Decided (to be confirmed by T-051 measurements).
- **Date and task.** 2026-12-15, T-010.

### D-046 Phone score and rank come from the phone and one stream frame, not from `/lite`
- **Decision.** The phone counts its own score from fire responses (`heavy` true gives +5, D-021), resets it when `/lite` shows a new round id, and learns the leaderboard and its own rank only when the round is over, by reading the first frame of `/events` once and closing the stream. During play it shows score and cloud p95, not rank. It also treats two empty `/lite` polls (`players` 0, more than 5 s after joining) as a player reset and shows P5, besides the 403 rule.
- **Alternatives considered.** Add `score` and `rank` to `/lite` (a contract change for 300 phones polling every 2 s, needs a Redis read per request). Keep an `EventSource` open on every phone (300 streams on the single board pod, against 9.5).
- **Why.** FR-P-09 is a Should; the PRD's `/lite` has no per-player data and 9.5 says phones poll only. The board sends the latest snapshot as the first frame, so one short read at OVER costs one request per phone per round. The empty-poll rule covers FR-P-11 "after a reset" for phones that are idle in the lobby.
- **Consequence and trade-off.** The local score can drift from the server score after dropped requests (429 or errors); the result screen shows the server's numbers. Rank during play is missing; add `score`/`rank` to `/lite` later if the human wants it (new record).
- **Status.** Decided.
- **Date and task.** 2026-12-15, T-034.

### D-047 fastapi 0.168.1 and starlette 1.10.0 replace fastapi 0.115.6
- **Decision.** `services/api/requirements.txt` and `services/board/requirements.txt` pin `fastapi==0.168.1` and `starlette==1.10.0` (starlette is now pinned on its own line). Supersedes the fastapi pin in D-032; every other D-032 pin stands.
- **Alternatives considered.** Keep `fastapi==0.115.6` and accept the advisories; write the exception in the report.
- **Why.** `pip-audit` with a full dependency resolve reported 6 advisories (PYSEC-2026-161, 248, 249, 1941, 1942, 2280, 2281) in `starlette 0.41.3`, which `fastapi 0.115.6` requires below 0.42. With the new pins the same audit reports none for both services. The human chose to bump and retest (asked in chat on 2026-12-15).
- **Consequence and trade-off.** All 140 tests pass on the new versions (35 API, 100 board, tools and manifests), run locally on Python 3.12. The images are not rebuilt yet, so the Docker build with the new pins is untested (T-013, T-038). PRD chapter 10, Appendix C and the PDF still say 0.115.6; `docs/prd/` is not edited without approval, so this record is the override. The pins are not tested on the pod (T-051 re-measures health latency, D-045).
- **Status.** Decided.
- **Date and task.** 2026-12-15, T-043.

### D-048 The repository Hydra is public from 2026-12-15
- **Decision.** The human confirmed in chat that the GitHub repository Hydra is public and asked for the work to be pushed. Commit `fc6a277` was pushed to `origin/main`. This supersedes the Q-06 default in D-044 (private until grading is over).
- **Alternatives considered.** Keep it private until grading; push anyway and make it private later.
- **Why.** The human's instruction. A secret scan and a staged-file check ran before the push: no key, state, tfvars, kubeconfig or `.env` file; `HOST_KEY=devkey` in `docker-compose.yml` is a documented local-only value.
- **Consequence and trade-off.** The PRD, plan, decisions and code are public, and history cannot be un-published once indexed. From now on never commit AWS keys, the host key, `*.pem`, state or tfvars; the pre-commit hook and `scripts/check_secrets.sh` stay on. Any key ever shown on screen must be rotated (T-093). Account ids, bucket names and IPs belong in tfvars and Terraform output only, never in tracked files.
- **Status.** Decided.
- **Date and task.** 2026-12-15, T-093 hygiene.

### D-049 Region us-east-1, IAM user access, pip removed from images
- **Decision.** The human chose `us-east-1` (supersedes the `ap-south-1` default of D-002/D-044; `variables.tf` already defaults to it). AWS work uses the IAM user `tapstorm-operator`, not root. Both Dockerfiles uninstall pip, setuptools and wheel after installing requirements.
- **Alternatives considered.** Keep `ap-south-1`; keep root credentials; a multi-stage build to shrink the API image.
- **Why.** The account's CLI default and quotas are in us-east-1, which every account type offers. Root keys bypass least privilege and the repo is public. Removing pip stops package installs at run time. It does not shrink the image (the base layers keep their own copy): measured 2026-12-16, unpacked layers are 156 MB (API) and 221 MB (board), while `docker images` with the containerd store shows 205 MB and 289 MB; which measure T-013 and T-038 mean is still open.
- **Consequence and trade-off.** `terraform.tfvars` must say `us-east-1`; `AWS_REGION` and `COST_PER_HOUR` in the manifests must match it (T-041). The IAM user holds AdministratorAccess for the project; narrow or delete it at teardown (T-092). No account id is stored in tracked files.
- **Status.** Decided.
- **Date and task.** 2026-12-15, T-002, T-013, T-038.

### D-050 Nodes are t3.small
- **Decision.** `instance_type` defaults to `t3.small` for the server and the workers.
- **Alternatives considered.** `t3.medium` (PRD): the account's Free plan refuses it. `c7i-flex.large`: same size as planned, about four times the price of `t3.small`. `t3.micro`: 1 GiB is too little for a k3s server.
- **Why.** The human asked for the minimum cost.
- **Consequence and trade-off.** Half the memory of the plan (2 GiB). CPU count is unchanged, so the game's two scaling loops keep their shape, but memory headroom and burst credits are smaller; if nodes run out of memory or throttle during tuning, move to `c7i-flex.large` with a new record. PRD cost figures no longer apply; `COST_PER_HOUR` must be measured.
- **Status.** Decided.
- **Date and task.** 2026-12-16, T-022.

### D-051 `burn_cpu` hashes with SHA-256 so it releases the GIL
- **Decision.** `burn_cpu(ms)` still loops until `time.thread_time()` has advanced by `ms` (D-011), but each turn of the loop is `hashlib.sha256` over a 64 KB buffer instead of the pure-Python arithmetic of PRD 9.3. CPython releases the GIL while it hashes a buffer this large.
- **Alternatives considered.** Keep the PRD loop and relax TC-A-01 (weakens FR-A-01, a Must). Cap the thread pool or put the burn behind a semaphore (changes the queueing the game is tuned on). Move health to its own process or port (more moving parts, and the probes would no longer test the serving process).
- **Why.** The PRD loop holds the GIL. With 40 threads burning, the event loop that answers `/api/health` waited 18 to 694 ms behind them (measured 2026-12-16 on a 4-core Linux container, with the API as a separate uvicorn process, so not a test artefact); TC-A-01 failed 7 of 7 runs, and on a 500m pod a slow health answer risks failed readiness probes under load (R-10). With the hashing loop the same measurement gave 3 to 21 ms, and TC-A-01 passed 8 of 8 runs. D-045's switch interval was not enough on its own.
- **Consequence and trade-off.** Every tap still costs exactly `WORK_MS` of the thread's CPU, so the HPA signal and the game tuning do not change: on the pod the 500m CFS limit binds long before the GIL did. On a machine without a CPU cap, the threads of one process can now use more than one core. The PRD 9.3 snippet and the PDF still show the old loop; `docs/prd/` is not edited without approval, so this record is the override. The health latency on the pod is re-measured in T-051 (NFR-PF-01).
- **Status.** Decided (confirm on the pod in T-051).
- **Date and task.** 2026-12-16, bug-fix pass (branch `claude/bug-free-prototype`), FR-A-01, TC-A-01.

### D-052 An empty player list makes the phone probe, not leave
- **Decision.** Supersedes the last sentence of D-046. When `/lite` shows `players` 0 for two polls in a row (more than 5 s after joining), the phone sends one probe tap to `/api/fire` and shows P5 only if the API answers 403; it probes again about every 32 s while the list stays empty. While the API is marked down the phone also sends one probe per poll. Network errors and 5xx answers from `/api/fire` and `/api/power` count toward the API outage streak, `/lite` failures toward the board streak; either streak shows the offline banner after 10 s (9.5).
- **Alternatives considered.** Keep D-046 (two empty polls remove the player). Add an endpoint that checks a player id without side effects (a contract change for the API).
- **Why.** An empty list does not prove a reset: a restarted board that cannot reach Redis also reports 0 players, and D-046 would then throw every phone out of a running game. The 403 from the API is the certain signal (FR-P-11). A probe is a real tap, but empty lists only happen in the lobby after Reset players, and Start deletes `storm:score`, so a probe never changes a round's result.
- **Consequence and trade-off.** After Reset players a phone can take up to about 30 s to show P5, because each API pod caches known players for 30 s (FR-A-11). The board no longer shows those cached taps as `?` rows (only scores of players that still exist reach the leaderboard).
- **Status.** Decided.
- **Date and task.** 2026-12-16, bug-fix pass, FR-P-11.

### D-053 Board defaults follow D-050: `t3.small`, cost estimate $0.10 per hour
- **Decision.** The board's `INSTANCE_TYPE` default is `t3.small` and `k8s/40-board.yaml` sets it; `COST_PER_HOUR` defaults to 0.10 in the code and the manifest.
- **Alternatives considered.** Keep 0.14 (the PRD's figure for 2 x `t3.medium` in `ap-south-1`) until T-024 measures the real rate.
- **Why.** After D-049 and D-050 the board still reported `t3.medium` in every saved result and a cost rate for the wrong region and size. The estimate [M] for `us-east-1` on-demand: 2 x `t3.small` $0.042, ALB about $0.031 with one LCU, 4 public IPv4 addresses $0.020, 40 GB gp3 $0.004, about $0.10 per hour with one worker and about $0.16 with three.
- **Consequence and trade-off.** The cost shown on the board is still an estimate, not a measurement; T-024 writes the measured rate to Measurements and the manifest value is replaced then. A manifest test now fails if the board's region or instance type differs from `infra/variables.tf`.
- **Status.** Decided (replace the estimate in T-024).
- **Date and task.** 2026-12-16, bug-fix pass.

### D-054 `/host/start` answers 409 while a round runs
- **Decision.** `POST /host/start` in WARMUP or BATTLE returns 409 `{"detail": "A round is already running; press Reset round first"}` and changes nothing. From LOBBY and OVER it starts a round as before.
- **Alternatives considered.** Keep accepting Start in any phase (the earlier code, recorded as a known gap in `progress.md`); rely on the projector disabling the button.
- **Why.** The state machine in PRD 4.2 allows Start only from LOBBY and OVER. The button is disabled in the other phases, but a second projector tab, a double click racing the next snapshot, or a curl command could restart a live round, wipe `storm:score` and hand every phone a new round id mid-battle. 409 is the code 9.2 already uses for "not in the right phase" (save before OVER).
- **Consequence and trade-off.** PRD 9.4 lists no 409 for `/host/start`; `docs/prd/` is not edited without approval, so this record adds it. To restart a running round the host presses Reset round, then Start. Two Starts sent at the same moment now give one round and one 409 (tested).
- **Status.** Decided.
- **Date and task.** 2026-12-16, bug-fix pass, FR-H-01, TC-B-07.

### D-055 The board stops within 3 s on SIGTERM even with open streams
- **Decision.** The board image runs uvicorn with `--timeout-graceful-shutdown 3`. When uvicorn then cancels an `/events` stream that has already started, the catch-all middleware ends the response with an empty final body and does not log a traceback; any other cancellation still propagates.
- **Alternatives considered.** Keep uvicorn's default (wait for every connection to close). Rely on Kubernetes sending SIGKILL after `terminationGracePeriodSeconds` (30 s).
- **Why.** A projector keeps `/events` open for the whole game, so uvicorn's default graceful shutdown never finished: measured 2026-12-16 on the local stack, the board was still alive more than 20 s after SIGTERM, its port stayed bound, and a restarted board could not start. On the cluster every rollout or board restart (TC-U-16, NFR-AV-03) would wait the full 30 s grace period. With the flag the process exits in 3 to 4 s and the client sees a clean end of stream, then reconnects using `retry: 2000`.
- **Consequence and trade-off.** A request that takes longer than 3 s is cut off at shutdown; the board has none besides the streams (saving to S3 is one small `PutObject`). Uvicorn still prints its own line "Cancel 1 running task(s)". The 4 s reconnect limit of TC-U-16 is to be timed on the pod in T-063.
- **Status.** Decided.
- **Date and task.** 2026-12-16, bug-fix pass, NFR-AV-03, TC-U-16.

### D-056 Admin login with a hashed password protects the projector, its stream and the host actions
- **Decision.** Supersedes D-018. The board has an admin login at `/admin`. The Secret `storm-secrets` gains a key `admin-password-hash` (env `ADMIN_PASSWORD_HASH`): a PBKDF2-SHA256 hash, 600,000 rounds, 16-byte random salt, stored as `pbkdf2_sha256$<rounds>$<salt>$<hash>` and made by `python services/board/admin_auth.py hash` (asks twice, at least 12 characters). The board refuses to start without a valid hash, refuses hashes under 100,000 rounds, and with `K8S_MODE=on` refuses the local-only hash of `docker-compose.yml` (its password is published there). `POST /admin/login` checks the password in constant time and sets the cookie `storm_admin`: `v1.<expiry>.<nonce>.<HMAC-SHA256>`, HttpOnly, SameSite=Strict, 8 hours, `Secure` when the request came over HTTPS. The signing key is derived from the host key and the password hash, so sessions survive a board restart and changing either logs every admin out. Every write (`POST /host/*`, logout) also needs the header `X-CSRF-Token` (an HMAC of the session nonce), and a POST whose `Origin` names another host is refused. Login limits: 5 failures from one client in 15 minutes lock that client for 15 minutes; 25 failures from anywhere stop all logins for 5 minutes; only one password check runs at a time. Scripts send the host key in an `X-Host-Key` header (compared with `hmac.compare_digest`); a wrong key counts as a failure under the same limits, and a locked-out client gets 429 for the key too; `?key=` is refused with a 403 that says to use the header. Behind the login: `/board` (302 to `/admin?next=board`), `/events`, every `/host/*`. Public: `/play`, `/lite`, `/info`, `/qr.svg`, `/healthz`, `/admin`, and the API. Pages carry `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and `nosniff`.
- **Alternatives considered.** Keep `?key=` (the key sits in the address bar, browser history, any screenshot of the projector and Traefik or ALB logs; anyone who once saw the projector URL had full control). HTTP Basic authentication (no logout, the browser caches it, no lockout, no CSRF protection). Sessions stored in Redis (more state; a Redis restart or Reset players would log the admin out). bcrypt or argon2 (a new dependency against D-032; PBKDF2-SHA256 is in the standard library and 600,000 rounds is the OWASP figure for it).
- **Why.** The humans asked for an admin side with a secure password so that only they can open the screen with the QR code and the controls, and players cannot restart or reset the game again and again (2026-12-16). The audience sees the projector, so a key in its address was the weakest point of the old design.
- **Consequence and trade-off.** The site is still plain HTTP (D-017): the password and the cookie can be read by anyone sniffing the same network, so the admin logs in over the team's own hotspot (runbook H.7 line). Logout revokes the session in memory only; after a board restart a logged-out cookie works again until it expires, so to cut every session at once the human changes the password (recreate the Secret, restart the board). Someone can stop new logins for 5 minutes with 25 wrong guesses (the first `X-Forwarded-For` entry can be forged, so the per-client limit alone is not enough); a logged-in admin keeps working, so the admin logs in before the audience arrives. FR-H-05, FR-H-06, PRD 9.4, TC-S-03 and Appendix C still describe `?key=`; `docs/prd/` is not edited without approval, so this record is the override, and the runbook's proof 3 now shows 302, 403, 403 (a wrong key, the first counted failure), then 401 four times and 429. The board image adds `admin_auth.py` (standard library only).
- **Status.** Decided.
- **Date and task.** 2026-12-16, T-044, FR-H-06, FR-S-03.

### D-057 Admin controls: join lock, remove a player, announcements, player list, admin log
- **Decision.** The admin console `/admin` (one HTML file, D-008) and these admin-only endpoints: `POST /host/lock {"locked": true|false}` sets or deletes the Redis key `storm:join_locked`, and while it exists `POST /api/join` answers 403 "Joining is closed by the host" (players who joined keep playing); `POST /host/kick {"id": ...}` deletes the player from `storm:players`, `storm:score` and `storm:heavy:<id>`, and sets `storm:kicked:<id>` for 60 s, which the API's fire pipeline reads so the next tap gets 403 at once despite the 30 s player cache (FR-A-11) and the phone shows P5; `POST /host/announce {"text": ...}` shows up to 80 characters (control characters removed) for 20 s on the projector and every phone, empty text clears it; `GET /host/players` lists names, colours, bot flags, scores and ids for the console; `GET /host/audit` returns the last 50 admin events (logins with success or failure and the client address, every host action), kept in memory and never containing a password or key.
- **Alternatives considered.** No controls beyond start, reset and save (the PRD). A permanent ban list (a removed player can join again under a new name, but the join lock covers the real case: close joining once the room is in). Store the audit log in Redis (it would survive a board restart, but Reset players and Redis restarts would wipe it anyway).
- **Why.** The humans asked for administration controls so that the game is not open to everyone to misuse. A projector in a classroom needs a way to remove an offensive name at once and to stop late joiners from flooding the leaderboard.
- **Consequence and trade-off.** Two new Redis keys and a new 403 on `/api/join` change the contract of PRD chapters 8 and 9, which are not edited without approval; this record is the override. The API's fire pipeline gains one `EXISTS` per tap, inside the existing pipeline (no extra round trip). A removed player's open power-up has no effect because their taps are refused. Removing is not a ban: lock joining to keep someone out.
- **Status.** Decided.
- **Date and task.** 2026-12-16, T-044, FR-H-01, FR-H-08.

### D-058 Game layer: live rank, awards, feed, countdown, lobby wall, session tally
- **Decision.** Supersedes the rank and stream parts of D-046 (the phone still counts its own score). The board keeps per-round stats from the event stream (taps, power-up points, slowest reply, taps while the breach counter runs; at most 2,000 players) and adds to the snapshot: `feed` (the last 6 callouts: power-up, team milestones at 1,000 to 100,000 taps, new players, scale up, Pending pods, a new node, a new leader; repeats throttled), `joined` (the 24 newest players for the lobby wall), `locked`, `announce`, and at OVER `awards`, `totals` and `tally`. Four awards: MVP (most points), Cloud Crusher (slowest reply caused), Overdrive (most power-up points) and Clutch (most taps while the cloud was breaking); a human always beats a labeled bot (D-023), a bot wins one only when no human earned it. `GET /lite` adds `locked` and `msg`; with the header `X-Player` of a ranked player it adds `you: {rank, of, score, gap}` (gap = points to pass the player above), and at OVER `podium` (top 3), `awards`, `totals`, `tally` and `you.awards`. Ranks come from the board's in-memory list, refreshed with the leaderboard, so `/lite` makes no Redis call per request. The Redis list `storm:history` keeps the last 20 rounds (round, winner, peak pods, MVP name, time) for the session tally; Reset players clears it. Player ids never appear in public data. `/events` is admin-only (D-056), so the phone no longer opens it at OVER. Pages: the projector gets a lobby hero with a large QR and the wall, feed callouts, a 3-2-1-GO countdown into BATTLE, breach calls at half-way and 5 s to go, rank-climb arrows, award cards and an optional sound (key M, off until pressed); the phone gets live rank and gap, milestone and lead toasts with vibration, the countdown, host announcements, a "your dots are this colour" chip, an invite QR on P2 and a result card with personal rank, points, badges, the podium and the awards. Reduced motion turns the countdown and toast animations off.
- **Alternatives considered.** Keep D-046 (no rank during play; a one-frame read of `/events` at OVER, now impossible without a session). Add `score` and `rank` to `/lite` from Redis for every request (300 phones every 2 s would add 150 Redis reads per second). Keep a stream open on each phone (against 9.5).
- **Why.** The humans asked for hooks that grab attention and make it feel like a proper game. A live rank with the gap to the next player, a countdown, callouts and awards give each player a reason to keep holding the key, which is what loads the cloud.
- **Consequence and trade-off.** Scoring (D-021), the rules engine, the p95 rule and the poll period (D-042) do not change; the API's load per tap does not change. The snapshot stays under the 8 KB limit of TC-B-14 (tested with full feed, wall and awards). Ranks during play lag by up to one leaderboard refresh and one 2 s poll; the phone shows the larger of its own count and the server's. The PRD's `/lite` and snapshot schemas (9.5, 10.2) are extended, not changed; this record is the override until the PRD is updated.
- **Status.** Decided.
- **Date and task.** 2026-12-16, T-044, FR-P-09, FR-B-09, FR-G-13.

### D-059 Admin ports may allow a second /32 address
- **Decision.** Ports 22 and 6443 accept `my_ip_cidr` and an optional `extra_admin_cidr`, both validated as single `/32` addresses. The second value is passed with `-var` at plan time and is never committed.
- **Alternatives considered.** One address only (kubectl fails whenever traffic leaves from the other); a phone hotspot; a wider range such as /16.
- **Why.** The operator's provider sends traffic from two public addresses. The human approved allowing both (2026-12-16).
- **Consequence and trade-off.** If the provider shares these addresses between customers, another customer can reach the two ports; the SSH key or cluster certificate is still required. A later apply without the `-var` removes the second rule.
- **Status.** Decided.
- **Date and task.** 2026-12-16, T-022.

### D-060 An S3-triggered Lambda keeps a season leaderboard
- **Decision.** When the board saves a round to `results/round-<id>-<epoch>.json` (D-029), S3 runs the Lambda function `<project>-season` (Python 3.12, 128 MB, 15 s, code `services/season/season.py`, standard library plus the runtime's boto3). It updates `season/season.json` in the same bucket: rounds played, wins per side, records (peak ready pods, peak requests per second, longest breach), the 10 best single-round scores, a tally of won rounds per MVP (up to 200 names; readers show the first 10), and the last 20 rounds. The MVP of a round is its best human, a labeled bot only when no human is on the board (as for the awards of D-058). It remembers the last 200 result keys and round ids (`round:<id>:<started_at>`), so a repeated S3 event or a second Save of the same round is not counted twice. A bad round file is logged and skipped; a stored season file in an older shape is merged section by section; a season file that is not JSON is kept as `season/corrupt-<epoch>.json` and a new season starts. Player names are untrusted: control characters are removed and they are cut to 40 characters, and any page that shows them must use `textContent`. Its role may `GetObject` on `results/*` and `season/*`, `PutObject` on `season/*`, `ListBucket` on the bucket (so a missing season file is 404, not 403; S3 checks this right without a prefix condition, which a `GetObject` does not carry, so the role can list key names in the bucket), and write to its own log group (7 days). Terraform adds 6 resources and the `hashicorp/archive` provider (zips the file); `enable_season_lambda` (default true) turns it off, and it is off when `existing_instance_profile` is set (Learner Lab cannot create roles).
- **Alternatives considered.** The board computes the season itself (no serverless part; its node role would need read rights). SQS between S3 and the Lambda (idea 7 in `docs/course-alignment.md`; more parts for a handful of rounds). A container image Lambda (needs ECR).
- **Why.** The course teaches serverless and event-driven design (week 7th, Lab 7) and the project had none. The humans chose this idea on 2026-12-16 (`docs/course-alignment.md`, idea 1). It also shows least privilege twice in one bucket: the nodes write `results/` only, the function writes `season/` only.
- **Consequence and trade-off.** Two saves in the same second could both read the old season file and one update would be lost; saves are human clicks minutes apart, so this is accepted (S3 conditional writes would fix it if needed). Cost is inside the free tier [M]. The board does not show the season yet; it is read with `aws s3 cp`. A new provider (`hashicorp/archive` ~> 2.4, locked at 2.8.1 for windows_amd64 and linux_amd64) is a new dependency, which AGENTS.md says the humans approve; it is not applied until they do. PRD chapters 13 and Appendix B do not list these resources; this record is the override, and the plan count becomes 33 (27 + 6), 24 with an existing profile.
- **Status.** Decided (confirm on AWS in T-045).
- **Date and task.** 2026-12-16, T-045.

### D-061 Accurate readings: battle-only p95, cost rate from nodes, live power-up values
- **Decision.** Refines D-039 and D-053. (1) In BATTLE the board computes p95 over taps that arrived after BATTLE began (`start + GRACE_SECONDS`), still the last 10 s and still undefined below 5 samples; in WARMUP it uses the plain 10 s window. The projector, `/lite` and the rule show the same number. (2) The snapshot gains `cost_rate`: `COST_PER_HOUR` (server plus one worker) plus `NODE_COST_PER_HOUR` (new setting, default 0.026 [M]: one more `t3.small` and its IPv4 address in `us-east-1`) for each further ready node; `cost` is the round's elapsed time times that rate. The projector shows it as "Cost (est.)" with three decimals and the hourly rate. (3) `/info` adds `heavy_mult` and `power_seconds`, which the phone uses instead of its built-in 5 and 10. (4) Display fixes with no contract change: the timer counts down to BATTLE during WARMUP, the p95 tile is labeled "Server p95", a removed player leaves the lobby wall, the phone's result never shows fewer points than it counted, and `tools/sse_load.py` sends the host key from `STORM_HOST_KEY` because `/events` is admin-only (D-056).
- **Alternatives considered.** Keep the full window and require 5 battle samples before the breach may start (two windows to explain). Keep the flat `COST_PER_HOUR` (the tile read $0.00 for whole rounds and ignored the finale's extra machines). Read node prices from the AWS Pricing API (another IAM right and a network call from the board).
- **Why.** The review of 2026-12-16 found that the first 10 s of BATTLE were judged on warm-up latencies, when pods had not yet scaled, so a breach could start before the battle had really begun: the first tuning set (T-060) cannot be judged fairly that way. PRD 4.2 says the breach counter starts from zero at BATTLE, which this makes true for its input as well. The other items make every number on the screens say what it is.
- **Consequence and trade-off.** For the first half second of BATTLE p95 is undefined, which resets the breach counter (as D-039 already says for fewer than 5 samples). The cost is still an estimate until T-024 measures it; tuned values of `HEAVY_MULT` and `POWER_SECONDS` must now also be set on the board (the manifest has both). The snapshot and `/info` gain fields; PRD 9.5 and 10.2 are not edited without approval, so this record is the override.
- **Status.** Decided (refines D-039 and D-053).
- **Date and task.** 2026-12-20, T-060 preparation.

### D-062 Live CloudWatch dashboard, alarms to SNS, results bucket lifecycle and an optional scheduled pre-warm


- **Decision.** Terraform (new file `infra/observability.tf`, plus small edits to `main.tf`, `variables.tf`, `outputs.tf`) adds:
  - a CloudWatch dashboard `<project>-live` for the projector side-screen: ALB `TargetResponseTime` p95 with a line at the game threshold (`game_threshold_ms`, default 500, drawn as 0.5 s because the metric is in seconds), `RequestCount`, `HealthyHostCount` and `UnHealthyHostCount`, `HTTPCode_Target_5XX_Count`, the worker group's `GroupInServiceInstances` and `GroupDesiredCapacity`, EC2 `CPUUtilization` averaged by `AutoScalingGroupName` with a line at the 60 percent target (D-013), and the season Lambda's `Invocations`, `Errors` and `Duration` only when the function exists (`local.season == 1`);
  - group metrics collection on `aws_autoscaling_group.agents` (`metrics_granularity = "1Minute"`, seven `Group*` metrics; an in-place update, no replacement);
  - an SNS topic `<project>-alerts`, an email subscription only when `alert_email` is set (default `""`, `sensitive`, validated as empty or an address, passed with `-var`, never committed);
  - four alarms, all named `<project>-...` and notifying the topic: `asg-scaled-out` (`GroupInServiceInstances` > 1 for 1 minute, the "second loop fired" signal, with an OK action), `alb-unhealthy-hosts` (`UnHealthyHostCount` > 0 for 2 minutes, with an OK action), `target-5xx` (more than 10 target 5XX in a minute) and `season-errors` (Lambda `Errors` > 0, only with the season function). All use `treat_missing_data = notBreaching`: these metrics send no data point when nothing happens (no 5XX, no invocation) or before group metrics start, and "no data" means "no problem" for each of them;
  - versioning (`Enabled`) and a lifecycle on the results bucket: `results/` to STANDARD_IA after 30 days and expired after 90; for the whole bucket, noncurrent versions expire after 30 days, expired delete markers are removed and incomplete multipart uploads are aborted after 7 days. `season/season.json` is never expired;
  - an optional flash-sale pre-warm: `prewarm_at` (default `""` = off, an RFC3339 UTC time) creates two one-time scheduled actions: at that time min = desired = `prewarm_workers` (default 2, 1 to 3) with max 3, and 30 minutes later min 1, desired 1, max 1 (the pinned state of runbook section 4);
  - outputs `dashboard_url` (console link with the region) and `alerts_topic_arn`.
  The alarms and the dashboard name the worker group and the season function by plain string (`local.asg_name`, `local.season_function_name`) rather than by resource reference, so they can be planned with `-target` without pulling in the worker group.
- **Alternatives considered.** Grafana and Prometheus in the cluster (more pods on 2 GiB `t3.small` nodes, D-050; and the board already shows the pod loop). CloudWatch Container Insights for k3s (CloudWatch agent DaemonSet, extra cost per metric, more IAM for the nodes). A composite alarm (one email instead of several; not worth it for four alarms). S3 Intelligent-Tiering instead of a fixed transition (monitoring fee per object; files are tiny). A recurring schedule with a cron expression for the pre-warm (the demo is one event, not a weekly pattern).
- **Why.** The board shows the pod loop from inside Kubernetes; nothing showed the cloud's own view (load balancer, machines, function) or told the operators when the second loop fired. A real operator watches managed metrics and gets paged; this is the course's monitoring topic made visible on the side screen during the finale, and the `asg-scaled-out` alarm gives a CloudWatch timestamp for evidence E-09 and E-10. Versioning plus a lifecycle is the standard pattern for a results store: an accidental overwrite or delete can be undone for 30 days while old data does not pile up. Scheduled scaling before a known spike is how ticket sales and flash sales avoid the 5 minute machine boot (T-061 measures it at 300 to 360 s [M]).
- **Consequence and trade-off.**
  - Resource count for a full plan with defaults (season on, no email, no pre-warm): **41** (33 + dashboard, topic, 4 alarms, versioning, lifecycle = 8). With an email 42; with a pre-warm 2 more. Season off: 33 - 6 + 7 = 34. With `existing_instance_profile` (no IAM, no season): 24 + 7 = 31.
  - Cost [M], us-east-1: dashboards, the first 3 per account are free; standard-resolution alarms $0.10 per alarm per month (4 alarms = $0.40/month, prorated hourly, so a few cents for a project that exists for days); SNS email, the first 1,000 per month free; ASG group metrics at 1-minute granularity free; versioning adds storage only for old versions of a few KB files. Effectively under $0.05 for the project.
  - `alb-unhealthy-hosts` fires for a few minutes after every apply (R-18) and while a new worker boots in the finale (its k3s agent is not yet serving); that is expected and said in the runbook.
  - S3 does not transition objects under 128 KB by default (rule of September 2024), and STANDARD_IA bills 128 KB minimum anyway, so typical round files (a few KB) stay in STANDARD until they expire at 90 days. The transition only acts on unusually large files. Results to keep must be downloaded before 90 days (runbook section 9 step 1 already does it).
  - The topic is not encrypted with the AWS-managed `aws/sns` key, because CloudWatch alarms cannot publish to a topic using it; it carries alarm names and states only.
  - Targeting `aws_autoscaling_group.agents` (needed for group metrics from Terraform) would undo the ASG pin, roll a newer Ubuntu image into the launch template and drop the second admin /32 (seen in a read-only plan on 2026-12-20). The runbook therefore turns group metrics on with `aws autoscaling enable-metrics-collection`, and the next full apply matches it. The pre-warm targets do reference the group, so they are for the finale day only.
  - A scheduled action may start up to 2 minutes late; the start time must be in the future at apply; the "down" action sets max 1, which matches the pin but not Terraform's max 3, so a later full apply raises the max again as before.
  - PRD chapter 13 and Appendix B do not list these resources; this record is the override.
- **Sources.**
  - AWS, "Scheduled scaling for Amazon EC2 Auto Scaling": https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html (scheduled actions set min, max and desired; dynamic policies keep working inside those limits; up to 2 minutes delay; UTC times).
  - AWS, "Transitioning objects using Amazon S3 Lifecycle": https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html (objects under 128 KB are not transitioned by default).
  - AWS, "Using Amazon CloudWatch alarms": https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html (alarm actions to SNS, `set-alarm-state` for testing, missing-data handling).

- **Status.** Decided (confirm on AWS in T-046).
- **Date and task.** 2026-12-20, T-046.

### D-063 Incident timeline: the board measures self-healing (MTTD and MTTR) from the cluster it reads

- **Decision.** The board tracks nodes and API pods across its Kubernetes reads (every `CLUSTER_POLL_S` = 2 s) in a pure module `services/board/board_incidents.py` (no I/O, time passed in) and records two kinds of incident.
  - `node_lost`: a node that was Ready becomes NotReady or disappears **and** the count of Ready nodes falls below the steady size (the largest Ready count seen in the board's first 2 minutes). Healed when that node is Ready again or the Ready count is back to the steady size (a replacement machine from the ASG). Nodes never seen Ready (stale NotReady entries left after a scale-in) never open one, and a machine that leaves above the steady size (ASG scale-in after the finale) is a scale-in, not an incident.
  - `pod_restart`: a Ready API pod whose container restart count rises, or that turns not Ready while not terminating; or a Ready pod that is deleted or terminating while the Ready pod count drops and the HPA's desired count did not drop (a deleted pod, TC-K-10). Healed when that pod is Ready again or the Ready pod count is back to what it was. Normal HPA scale-down and rollouts (surge keeps the count) are not counted; pods on a machine that is down are covered by the machine's incident.
  - Times: `lost_at` is the last read that saw the target healthy, `detected_at` the first read that saw it unhealthy or gone, `recovered_at` the read where capacity is back; `mttd_s = detected_at - lost_at`, `mttr_s = recovered_at - lost_at` (definitions in `docs/ideas-plan.md`).
  - Contract (fields only added, `schema_version` stays 1). Snapshot: `incidents`, at most 5, newest first, each `{"id", "kind", "target", "lost_at", "detected_at", "recovered_at", "mttd_s", "mttr_s", "state"}` with `state` `open` or `recovered`; `target` is a node short name or a pod name. Saved result: `incidents` (the round's, at most 20, oldest first) and `scaling_timeline`, rows `[t_s_since_start, ready_pods, desired_pods, ready_nodes]`, at most one per second and 400 rows, recorded in WARMUP and BATTLE. New admin-only read `GET /host/incidents` (same objects, the round's list) for the console. With `K8S_MODE=off` all three lists are empty. `map_cluster` adds `restarts` (sum of container `restart_count`) to each pod; the snapshot leaves it out.
  - Feed callouts through `push_feed`: "Machine lost: i-0abc...", "Pod down: xk9z2", "Self-healed in 4m 12s" (kinds `incident` and `healed`, at most one line per 5 s each).
  - Pages: the projector shows a small "Self-healing" card in the rail while an incident is open (up to 15 minutes) and for 60 s after it heals: target, a stopwatch since `lost_at`, then "Detected in Xs, healed in Ym Zs". The console lists the round's incidents. `textContent` only; the global reduced-motion rule stops the blink.
  - Memory is bounded: 10 open incidents, 20 per round and in the recent list, 200 pods and nodes remembered; an incident still open after 15 minutes stops being tracked (state stays `open`, `mttr_s` null) and, for a machine, the smaller cluster becomes the new steady size.
- **Alternatives considered.** Measure from AWS (ASG activity history and ALB `UnHealthyHostCount` in CloudWatch): closer to when the VM died, but the board would need new IAM rights and network calls, and the runbook already collects those as evidence (T-062, idea A of `docs/ideas-plan.md`). Watch Kubernetes events (`watch` on Events): more rights for the board's ServiceAccount (D-026) and noisy. Compute MTTR only after the round from the saved timeline: nothing to show live on the projector, which is the point of the demo.
- **Why.** Self-healing is a course topic (Lab 9 failover) and a plan task (T-062 machine self-healing, T-063 resilience), but so far it was proved only with stopwatches and `kubectl`. Time to detect and time to recover are the numbers real incident reviews report; Google's SRE guidance defines time to detect from when impact starts until an operator can see it, and also warns that averages of these times over few incidents are poor for trend decisions, so the board reports each incident's own times, not a mean [1]. The projector turns T-062 into something the audience can watch, and the saved `scaling_timeline` lets the flash-sale simulator (D-064) calibrate both scaling loops from a real round.
- **Consequence and trade-off.**
  - MTTD here measures what the cluster reports, not the instant a VM died. It is bounded below by the board's 2 s read and, for machines, by Kubernetes' `node-monitor-grace-period`, 50 s by default in current Kubernetes (it was 40 s before v1.32; k3s keeps the upstream default unless set) [2]: a node keeps reading Ready for up to about 50 s after it stops posting status, so `lost_at` can be that much later than the real failure and the measured MTTD looks short (about one read). For the viva: "detected" means "Kubernetes said so", and the ALB, with interval 10 s and unhealthy threshold 2 in `infra/main.tf`, takes about 20 s to stop sending traffic to a dead node [3], which is the number to compare with in T-062.
  - The steady-size rule means a machine that fails while the cluster is above its steady size (during the finale) is read as a scale-in and not counted; a board started while a worker is still joining learns the larger size only within its first 2 minutes.
  - Review fixes (2026-12-20): the steady size is capped at 2 nodes (server plus the ASG minimum, D-013), so a board restarted during the finale does not call the scale-in a lost machine; pods that leave within 30 s of a fall in the HPA's desired count are a scale-down, because the pod list and the HPA are separate reads. Known limits: with a pre-warm (D-062) the steady size is 3, so a lost machine above 2 is not counted; a pod incident can close early when an unrelated scale-up restores the ready count; during a Kubernetes read outage `lost_at` is the last read before it.
  - A pod that crashes and comes back between two reads still opens an incident (restart count rose) with MTTD = MTTR = one read.
  - TC-B-14's 8 KB limit: the worst case (60 dots, 18 pods, full feed, announcement and 5 incidents with 26-character pod names) is about 7.9 KB as the compact SSE frame the board sends; measured with `json.dumps` default spacing it would pass 8 KB. The new test measures the frame (`Board.encode`); the older size tests are unchanged.
  - Incidents opened between OVER and the next Start are added to the finished round's list (they appear in a later Save).
  - PRD 9.4, 10.2 and Appendix C do not list these fields or the endpoint; `docs/prd/` is not edited without approval, so this record is the override.
  - Nothing has run against a real cluster: every timing is [D] until T-062 and T-063.

- **Status.** Decided (confirm on AWS in T-062 and T-063).
- **Date and task.** 2026-12-20, T-047.

Sources:
1. Google SRE, "Incident Metrics in SRE" (Štěpán Davidovič): https://sre.google/resources/practices-and-processes/incident-metrics-in-sre/ ; time-to-detect definition also in "Seeking SRE", chapter 4: https://www.oreilly.com/library/view/seeking-sre/9781491978856/ch04.html
2. Kubernetes, kube-controller-manager reference, `--node-monitor-grace-period` (default 50s) and `--node-monitor-period` (default 5s): https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/
3. AWS, "Health checks for Application Load Balancer target groups": https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html

### D-064 A calibrated flash-sale simulator predicts each round before it is paid for

- **Decision.** Add `tools/flash_sim.py`, a discrete-time model (0.5 s steps) of one Tap Storm round, with tests in `tools/tests/test_flash_sim.py` and a guide in `docs/simulator.md`. It models closed-loop clients (bots with up to 3 taps in flight, phones with 1, the 12/s rate limit), power-ups, processor sharing on the 500m pod limit, node CPU, the HPA with metrics lag and the D-035 behaviour, pod start delay, Pending pods when node allocatable runs out, the worker ASG (target tracking or a step policy), the game rule of D-039 and D-061 (it uses the same `percentile` semantics as `board_rules.py`) and the D-061 cost rate. Commands: `run`, `calibrate` (grid search of pod start delay, metrics lag and the saturated latency factor against the T-060 tuning log format or saved round JSON, fair runs only), `whatif` (one PRD 15.3 knob at a time, plus `GRACE_SECONDS` from the PRD 15.2 risk note, for Run A and Run B, with the chance of meeting the stopping rule) and `compare` (reactive vs prewarm vs step scaling). Every output line says it is a model output [M]. Standard library only; matplotlib for an optional figure. The fitted defaults are pod start 15 s, metrics lag 37.5 s and latency factor 1.4 [M], fitted on the two fair runs of `evidence/T-060-tune-set1.log`. `tools/capacity_model.py` and its tests are unchanged.
- **Alternatives considered.** Keep only `tools/capacity_model.py` (PRD Appendix I): an open-queue model with a 3 x `WORK_MS / (1 - rho)` p95, no closed loop, no game window, no node packing, no calibration; it predicts p95 of 5,000 ms at saturation where the cluster measured about 800 ms. Use CloudSim itself (Java; models VMs and cloudlets, not an HPA, a p95 window or a game rule; far more setup than the question needs). Tune only on AWS (each Run A x3 plus Run B x4 set costs about 20 minutes of a running stack and, as set 1 showed, can be spoiled by pods left from the round before).
- **Why.** The course's weeks 10 and 11 teach simulation of cloud provisioning before paying for it (CloudSim), and real operators do the same before flash sales and ticket drops, where reactive autoscaling is too slow and capacity is pre-warmed with scheduled actions. The project had no way to try a knob without paying for a session. Calibrated on the real log, the model reproduces run 1's pod curve within 1 pod RMS and its first scale-up within 2 s, and run 7's p95 within 10 % [M]. It also explains set 1: the first new pod is Ready about 60 to 68 s after Start, so Run A is decided by the 45 + 20 s clock, not by the size of the load. Sources: Kubernetes HPA algorithm and defaults (https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/); AWS scheduled scaling for predictable load (https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html); AWS step scaling and instance warm-up (https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-simple-step.html); Calheiros et al., CloudSim, Software: Practice and Experience 41(1), 2011.
- **Consequence and trade-off.** Only 2 of 7 logged runs are fair, so the fit is weak: the data fixes pod start plus metrics lag (about 50 to 60 s) better than either part, the two fair runs disagree on saturated p95 (Run A about 800 ms, Run B 1,000 to 1,280 ms), and the model calls real run 1 for the players when the cloud won it by 1.3 s. Power-up latency is the weakest part (Run B rounds at 10 pods off by 82 to 128 % on p95). Its first recommendation [M] is `BREACH_SECONDS` 30 (or `GRACE_SECONDS` 55), with only about a 0.14 to 0.21 chance of meeting the stopping rule; T-060 decides on AWS, one knob at a time. No simulator number may be reported as measured; constants change only through the tuning protocol (PRD 15.3) and a decision that supersedes D-038. No new dependency, no AWS change, no service change. Recalibrate after every tuning session (the saved round's `scaling_timeline` from D-063 gives pod counts per second when present).

- **Status.** Decided (model output only; recalibrate after each tuning session).
- **Date and task.** 2026-12-20, T-048.

### D-065 The admin adds bots from the console; phones count a tap when it is sent
- **Decision.** (1) The admin console has a Bots panel: 0 to 250 labeled bots (`BOT-crew-NNN`), three speeds (4, 8 or 10 taps per second per bot) and one optional power-up per bot per round. The bots stay until the admin removes them or presses Reset players, and tap only while a round runs. `POST /host/bots {"count", "level", "power"}` and `GET /host/bots` are admin-only (D-056). The board writes the bot players to `storm:players` with `"crew": true`, keeps the speed in the Redis key `storm:crew`, and posts the plan twice a second to a new pod `storm-bots` (`k8s/45-bots.yaml`: the board image running `bot_crew.py`, no secret, no Redis, no Kubernetes token, reachable only from the board by NetworkPolicy). The bots tap through Traefik, so every tap is balanced over all API pods; without a plan for 5 s they stop. Bots plus people never pass 300 players. (2) The phone shows a tap, with its points, the moment it is sent and takes it back if the server refuses it; it allows 5 taps in flight instead of 3 (changes FR-P-06) and polls `/lite` every second while at most 60 players are in (changes D-042 for small games). The projector's dots fly 350 ms instead of 600 ms and names refresh every 0.5 s.
- **Alternatives considered.** Bots inside the board process (they would take CPU from the projector stream). Bots on the operator's laptop only (needs a terminal; the admin asked for the panel). Letting the bot pod read Redis (would widen the policy of D-027). Moving the stack to a region near the players (a full rebuild; D-049 stands).
- **Why.** The human asked on 2026-12-20 for bots in the admin panel, so a round can start without enough players, and reported that taps register late. Measured from Pakistan to `us-east-1`: about 400 ms per round trip on an idle server, so a score that waits for the answer is always late, and 3 taps in flight cannot reach 10 per second.
- **Consequence and trade-off.** Measured on the local stack with a 1,127 ms median answer, the score moved 4 ms after the press and all 21 taps were confirmed. The network distance itself is unchanged: the projector still shows a tap after it reaches the server and comes back. The PRD text of FR-P-06, 9.4 and 9.5 is not edited without approval; this record is the override.
- **Status.** Decided.
- **Date and task.** 2026-12-20, T-049.

### D-066 A round is 15 s of warm-up and 60 s of battle
- **Decision.** `GRACE_SECONDS` 15 and `ROUND_SECONDS` 75 (warm-up plus battle), in the code defaults, the manifest and Docker Compose. Supersedes these two values of D-038; the others stand until T-060 tunes them.
- **Alternatives considered.** Keep 45 s and 150 s (D-038).
- **Why.** The human asked for it on 2026-12-20.
- **Consequence and trade-off.** The HPA adds its first pods about 30 to 45 s after the load starts, so with `BREACH_SECONDS` 20 the players can win before the cloud has reacted: the first measured rounds (5 bots at 8 per second) ended so at 36 s. T-060 must tune this for the short round; results measured with the 150 s round no longer apply.
- **Status.** Decided (balance not tuned yet).
- **Date and task.** 2026-12-20, T-060.

### D-067 The live stream is compressed; the admin console gets one snapshot per second
- **Decision.** `/events` answers with `Content-Encoding: gzip` when the client accepts it, with one compressor per stream and a flush after every frame, so each snapshot leaves at once. `/events?slow=1`, used by the admin console, sends every fourth snapshot. The projector keeps its four per second.
- **Alternatives considered.** Fewer snapshots for the projector (less smooth, FR-B-04). Sending only differences (a new protocol in three places). Moving to a nearer region (a rebuild).
- **Why.** The human reported that requests appear late. Measured on 2026-12-20 from Pakistan to `us-east-1` with three open streams: a snapshot was 1.55 s old on arrival (median), 8.7 s at the 95th percentile and 13.9 s at worst, because frames queued in the connection faster than the link drained them.
- **Consequence and trade-off.** After the change, during a round on the same network: median 0.26 s, 95th percentile 0.37 s, maximum 0.77 s (285 snapshots). A little more board CPU per stream; the limit for 100 streams (NFR-PF-10) is to be measured in T-051. `tools/sse_load.py` does not ask for gzip and still reads plain frames.
- **Status.** Decided.
- **Date and task.** 2026-12-20, T-049.

### D-068 Players win after 40 s of breach in a 60 s battle
- **Decision.** `BREACH_SECONDS` is 40 (code default and manifest). `WORK_MS` 50, `HEAVY_MULT` 5, `THRESHOLD_MS` 500 and the HPA (2 to 10 pods) stay as in D-038.
- **Alternatives considered.** 20 s (D-038): players won every short round before the first new pod was ready. Lower `WORK_MS` or a higher threshold: changes what a tap costs, not needed.
- **Why.** Measured on AWS on 2026-12-20, ASG 1, each round started at 2 pods. With the limit out of the way the longest breach was 31 s (5 bots), 44 s (5 bots with power-ups) and 54 s (10 bots). With 40 s: 5 bots at 8 taps per second without power-ups, cloud won 3 of 3 (longest breach 33, 20 and 37 s); with one power-up each, players won 3 of 4 (the fourth reached 37 s). This meets the stopping rule of PRD 15.3 for Run A and Run B.
- **Consequence and trade-off.** The runs used 8 taps per second through the cluster's own ingress, not `tools/bots.py` at 10 per second. The two-power-ups-at-once case (TC-L-05) was not run for the short round. Ten or more steady players usually win; the first new pod came 26 to 42 s after Start, so luck still matters.
- **Status.** Decided.
- **Date and task.** 2026-12-20, T-060.

### D-069 A placeholder pod reserves room for the control plane on the server
- **Decision.** New manifest `k8s/05-reserve.yaml`: Deployment `server-reserve`, one pod of the pause image pinned to the server node, with requests and limits of 400m CPU and 800 MiB. It does nothing; its requests keep the scheduler from filling the server with API pods (5 instead of 7 fit). It has no probes: the pause program has no port and nothing depends on it.
- **Alternatives considered.** k3s `--kubelet-arg=system-reserved` and an eviction limit: the cleaner way, but user data runs only at first boot, so it needs a rebuild of the server; do it with the next rebuild (T-092). A larger server (`c7i-flex.large`): about four times the price (D-050). Keeping API pods off the server: leaves too little room for the pod loop in a normal round.
- **Why.** In the first finale (2026-12-20, 100 bots) the server ran k3s, Traefik and 7 API pods on 2 GiB. After 5 minutes the Kubernetes API and all three ALB targets stopped answering, and it did not recover when the load stopped; the server had to be rebooted. Lack of memory is the likely cause, not proven: no kernel log was saved. The node reports all of its memory as allocatable, so the scheduler did not know about the roughly 1 GiB k3s uses.
- **Consequence and trade-off.** In the second finale the server stayed at 50 to 67 percent memory under load (74 percent just after) and the cluster ran to the end: 12 API pods on two nodes and 8 Pending, then 20 on three nodes, no restarts. The finale now starts with fewer running pods (12 instead of 14). A normal round still fits on two nodes: 10 ready pods were seen after D-071 too. The pod only limits how many pods are placed on the server; it does not cap what they use, so the kubelet settings above stay the full fix.
- **Status.** Decided.
- **Date and task.** 2026-12-21, T-061.

### D-070 Idle connections outlive the router, and API pods pause 5 s before they stop
- **Decision.** Both images run uvicorn with `--timeout-keep-alive 120`. The API pod has a `preStop` sleep of 5 s and a grace period of 15 s (was 10 s).
- **Alternatives considered.** Retries in Traefik: a tap is a POST that burns CPU and adds a point, so repeating it is not safe. A shorter idle time in Traefik: needs a change to the packaged k3s chart.
- **Why.** In the second finale Traefik answered 502 to 170 (plus 2 answers of 500 from the API itself) of about 31,000 requests to the API. uvicorn closes an idle connection after 5 s by default, while Traefik reuses idle connections for up to 90 s, so a tap sent on a connection that had just been closed failed. A pod removed by the HPA could fail the same way while the router still knew it.
- **Consequence and trade-off.** Retested on 2026-12-21 with the new images: about 3,200 requests under load, including a round in which a pod was deleted, and no new 502 (the old rate would have given about 18). A pod now takes 5 s longer to stop. Each side holds idle connections longer, which costs a little memory.
- **Status.** Decided.
- **Date and task.** 2026-12-21, T-061.

### D-071 Redis and the board run on the server node
- **Decision.** `k8s/10-redis.yaml` and `k8s/40-board.yaml` carry a `nodeSelector` for the control-plane node.
- **Alternatives considered.** Let the scheduler choose (before): both ran on the only worker. Short tolerations so they move quickly: the round and all scores would still be lost, because both keep their state in memory (D-006, D-010).
- **Why.** Kubernetes moves pods off a dead node only after about 5 minutes, so terminating the worker would have stopped the whole game. The server is already a single point of failure (PRD 3.4), so this adds no new one.
- **Consequence and trade-off.** Measured on 2026-12-21: a worker terminated during a round, and the round ran to its end with scores intact. Most taps hung for about 45 s: Traefik kept sending requests to the dead machine's pods until Kubernetes marked the node NotReady (50 s by default, D-063). The bot driver `storm-bots` stays on the worker, so admin bots stop when that machine dies, until Kubernetes starts the pod again.
- **Status.** Decided.
- **Date and task.** 2026-12-21, T-062.

### D-072 Behind the ALB the login limiter counts per network path, not per visitor
- **Decision.** Keep D-056 as built, and record this limit. On AWS, Traefik does not trust the `X-Forwarded-For` header that the ALB sets, and the k3s service load balancer rewrites the source address. So the board sees a cluster-internal address for each path through the cluster, not the visitor's address.
- **Alternatives considered.** Configure Traefik to trust forwarded headers from the VPC and pod ranges, then take the entry the ALB added (not the first one, which a client can forge). This needs a `HelmChartConfig` for the packaged Traefik and a code change; it is the fix if the per-visitor lock matters.
- **Why.** Proof 3 on 2026-12-21 (`evidence/T-070-proof3.log`): one wrong host key and wrong passwords from one laptop gave 401 nine times, then 429 with `Retry-After` of about 15 minutes. The failures were spread over two paths, so each path reached its 5-failure lock only after about 10 attempts in total.
- **Consequence and trade-off.** Guessing stays limited: a path locks after 5 failures, and the global cap (25 failures stop all logins for 5 minutes) still applies. But a lock hits everyone on that path, the admin included, and the audit log shows internal addresses, not visitors. As D-056 already says, the admin logs in before the audience arrives, and a session keeps working through a lock.
- **Status.** Superseded by D-073.
- **Date and task.** 2026-12-21, T-070.

### D-073 The board reads the visitor's address from the right of X-Forwarded-For; Traefik trusts private hops
- **Decision.** Supersedes D-072. Two parts.
  - `k8s/system/traefik-config.yaml`, a k3s `HelmChartConfig`, sets `forwardedHeaders.trustedIPs` to `10.0.0.0/8` for the `web` entry point. Traefik then keeps the `X-Forwarded-For` header that the ALB sets, when the request comes from the VPC (10.20.0.0/16) or the pod network (10.42.0.0/16). The file lives outside `k8s/*.yaml` because the app's schema check does not know k3s resources; the runbook applies it once per cluster.
  - The board's `client_address` takes every hop of `X-Forwarded-For` plus the direct peer, and reads them from the right. It skips hops inside `TRUSTED_PROXIES` (new setting; default: the private IPv4 ranges, loopback and private IPv6) and returns the first hop outside them. If the direct peer is not trusted, a hop is not an address, or every hop is internal (Docker Compose), it returns the direct peer, which a client cannot choose. Ports, brackets and IPv4-mapped IPv6 forms are normalised; only the last 32 hops are read.
- **Alternatives considered.** Take the first entry (before): a client can write it. Set Traefik's `insecure` mode: it would keep a header from anyone who reaches a node. Use the ALB's PROXY protocol or `X-Forwarded-For` processing modes: they need Terraform changes to the ALB and the listener.
- **Why.** Before this, the lock took about 10 attempts and hit everyone on the same path (D-072), and the audit log showed internal addresses.
- **Consequence and trade-off.** Measured on AWS on 2026-12-21 with board 1.3.5 and again with 1.3.6 (`evidence/T-070-proof3-d073.log`): a wrong host key gave 403, four wrong passwords gave 401, the fifth failure gave 429, and a request with a forged `X-Forwarded-For` was still refused with 429. The board logged the laptop's public address. The safety rests on two facts: no visitor reaches the ALB from a private address, and a direct peer outside `TRUSTED_PROXIES` is never allowed to vouch for the header. If the cluster ever moves behind another proxy, add its range. The admin console now needs a fresh login from an address that is not locked.
- **Status.** Decided.
- **Date and task.** 2026-12-21, T-070.
