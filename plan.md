# plan.md: Tap Storm build plan

This file is the memory of the project. Claude Code reads it at the start of every session and updates it at the end. Humans read it to see progress.

Every requirement, test case, goal, risk and evidence item in the PRD is cited by at least one task below, and `python scripts/check_plan_coverage.py` proves it. Feature view: `docs/features.md`. Requirement-by-requirement view: `docs/plan-traceability.md` (generated).

## How to use this file

1. Work on the **first unchecked task** only. Tasks are listed in build order. Do not start a later task unless the human says so.
2. A task is done when its acceptance checks pass (test ids are defined in `docs/prd/18-testing.md`), `bash scripts/verify.sh` passes, and the `code-reviewer` subagent has no blocking findings (PRD 18.9).
3. Tick the box and write the date and one evidence line: `- [x] T-010 (2026-12-16) TC-A-01..03 pass`. A dropped task becomes `[~]` with the reason.
4. Put numbers in the Measurements table, not in prose. Mark anything not measured as `[M]` or `[D]`.
5. New decisions go to `decision.md` (skill `record-decision`); blockers go to Handover below.
6. Owners: A is the cloud operator, B is the application developer, A+B both. Hours are estimates. Tag `[AWS]` means the live stack is needed: the human runs every command that changes AWS or the cluster and Claude guides.
7. After editing this file run `python scripts/check_plan_coverage.py`; it must print `plan coverage: COMPLETE`.

## Status

- Current milestone: M0 to M4 offline work done and tested locally; next is push images, `terraform apply`, deploy (T-021 to T-024, T-041)
- Current task: the AWS stack was rebuilt on 2026-12-21 for the report and is running (about $0.10 per hour; destroy with runbook section 9); report in `docs/report/`; what is left is in `docs/submission-checklist.md`; open: which size measure counts for T-013 and T-038, one real phone for T-037, cold UI read for T-039
- Last updated: 2026-12-21 (finale, recovery and security runs on AWS, D-069 to D-071). Before that: 2026-12-16 (T-044 admin login, admin controls and game layer on branch `claude/gracious-wozniak-mqbr94`, built on the bug-fix branch `claude/bug-free-prototype`; both merged to `main` on 2026-12-16 at the humans' request: D-051 to D-058; 203 tests, ruff, manifest validation, `terraform fmt -check` and `validate`, plan coverage and the secret scan pass; local stack and browser runs pass)
- Open questions for the humans: Q-01 to Q-06 are settled (D-044, D-048, D-049). Still open: which image size measure counts for T-013 and T-038 (the board image is now 290 MB by `docker image inspect`).

## Roadmap at a glance

Phases keep the PRD's milestone ids M0 to M9 so every reference in the PRD still works. Day numbers are from PRD 19.10; day 5 is buffer.

| Phase | Day | Owner | Delivers | Exit proof | Goals |
|---|---|---|---|---|---|
| M0 Repository and tooling | 1 | A+B | Repo hygiene, secret-scan hook, tools, budget alarm, open questions settled | ruff and pytest run; `sts get-caller-identity` works; budget exists | G7 |
| M1 API service | 1 | B | storm-api: join, fire (CPU burn), rate limit, power-up, health, events, amd64 image | TC-A-01 to TC-A-15 | G2 |
| M2 Terraform base | 1-2 | A | VPC, security groups, ALB, k3s server, worker ASG, S3, IAM role, outputs, clean destroy | TC-I-01 to TC-I-10 | G6 |
| M3 Board, pages, bots, local compose | 2 | B and A | Rules engine, SSE, host actions, S3 save, phone page, projector page, bots, compose, UI audit | TC-B, TC-U, TC-T, TC-E-01 | G1 |
| M4 Manifests and first deploy | 2-3 | A (+B) | Manifests, runbook, pre-deploy gate, images pushed, app behind the ALB | TC-K-01 to TC-K-04, TC-K-09 | G6 |
| M5 First game on AWS | 3 | A+B | A real round with phones; baseline numbers | TC-E-03, TC-K-08, TC-K-12 | G2 |
| M6 Tuning and the two-loop finale | 4 | A+B | Balanced constants, finale with Pending pods and a new worker, self-healing, resilience | TC-L-01 to TC-L-10, TC-K-05 to TC-K-07, TC-K-10, TC-K-11 | G2, G3, G4 |
| M7 Security proofs | 4 | A | Three on-camera proofs and supporting checks | TC-S-01 to TC-S-10 | G5 |
| M8 Rehearsal, video, viva, demo day | 4-5 | A+B | Ten rehearsal rounds, recorded video, viva crib, demo-day checklist | TC-L-04, TC-E-02, TC-E-04 | G1, G3 |
| M9 Report, evidence, teardown | 5 | A+B | Evidence pack, report, rebuild from scratch, destroy, hand-in package | TC-E-05, TC-E-06, TC-I-09 | G6, G7 |

## Rules that apply to every phase

- **Order.** M1 and M2 run in parallel (different students). M3 runs beside T-040 and T-042. M7 can run while M6 waits for people. M5 needs M4, M6 needs M5, M8 needs M6, M9 needs M8 (PRD 19.5).
- **Gates (PRD 19.8).** Commit: ruff, pytest, secret scan. Milestone: its exit tests and the reviewer subagent. Before apply: `terraform fmt -check`, `validate`, a human reads the plan, budget alarm exists. Before deploy: T-043. Before demo: T-084.
- **Review rule (PRD 19.6).** The person who did not write or generate a part reads it before the milestone is closed.
- **Tuning (M6).** One variable at a time; record every run.
- **Evidence while working.** Collect each E-item when it is produced (tracker below).
- **Never dropped (PRD 19.9).** Security proofs, the two-loop finale, labeled bots, destroy and empty-list checks.
- **Cost.** The stack exists only during `[AWS]` tasks; every AWS session ends with `terraform destroy` and the empty-list checks (NFR-CO-03).
- **Stop conditions.** A requirement conflicts with another, a command needs credentials, or the same check fails twice: write a Handover note and ask.

## Phases and tasks

### M0 Repository and tooling  (owner A+B, day 1)

**Goal.** Empty but runnable repo; tools installed; accounts ready.  
**Exit criteria.** `ruff` and `pytest` run on an empty project; `aws sts get-caller-identity` works; budget alarm exists; Q-01 to Q-06 answered.  
**Watch.** R-09 secrets in Git, R-13 scope creep, R-16 one student away, R-17 tool versions move.

- [ ] **T-001** (A+B, 0.5 h) Start the repository from the kit: enable the hook (`git config core.hooksPath .githooks`), confirm `.editorconfig`, `.gitattributes` (LF for scripts), `.gitignore` and `pyproject.toml`, install ruff and pytest, first commit  
  Progress 2026-12-15: kit files copied into the repo root; `.gitattributes` and `.editorconfig` added; hook enabled and shown to block a staged kubeconfig file (the fake `.pem` variant was not run: the project's own rule denies creating `*.pem`). Python 3.12.10 installed (winget, user scope); `.venv` built with it; ruff 0.17.7 and pytest 9.2.0 installed; `ruff check` and `ruff format --check` pass (the checker script needed formatting fixes); pytest finds no tests yet. Left: kit smoke test in a fresh `claude` session (human), first commit (human approval pending). Log: `progress.md`.  
  Requirements: FR-S-04, NFR-MT-04, NFR-MT-05, NFR-SC-03, R-13, R-14. Acceptance: `git status` shows no ignored files; `ruff check .` passes; `bash scripts/verify.sh` runs (checks without inputs are skipped); a staged fake `.pem` is blocked by the hook (early run of TC-S-04); `python scripts/check_plan_coverage.py` prints COMPLETE; kit smoke test in a fresh `claude` session: `/memory` shows CLAUDE.md with AGENTS.md, plan.md and decision.md imported, `/agents` lists code-reviewer, infra-checker and test-writer, and the skills list shows all 16 skills (scope creep and drift are caught by these files and the reviewer, so they must load).
- [ ] **T-002** (A+B, 1 h) [AWS] Install and verify tools (Git, Python 3.12, Docker with buildx, Terraform, AWS CLI v2, kubectl, OBS); verify AWS identity; create the budget alarm at $5 with email  
  Laptop check 2026-12-15 (the machine this plan was prepared on): present Git, Docker Desktop, kubectl, Node, Python 3.14 and 3.11; missing Terraform, AWS CLI v2, ruff, pytest; OBS not checked. Build the venv with Python 3.12 (`py -3.12 -m venv .venv`) to match the images; the pinned stack of D-032 is not tested on 3.14. Windows install commands: PRD Appendix H.2.  
  Requirements: NFR-CO-02, NFR-CO-04, NFR-MT-05, G7, R-08, R-17. Acceptance: every version command in H.2 succeeds; `aws sts get-caller-identity` prints the right account; the budget exists and emails at $5. Evidence: E-05.
- [x] **T-003** (A+B, 0.5 h) Answer open questions Q-01 to Q-06, confirm or change D-042 (phone poll period), record each in `decision.md`  
  Done 2026-12-15: the human kept every default; recorded as D-044; D-001 and D-002 settled. The repo visibility of Hydra is still for the human to confirm before the first push.  
  Requirements: PRD 3.6 and 20.2, D-001, D-002. Acceptance: D-001 and D-002 settled or explicitly defaulted; Q-06 answered before anything more is pushed to GitHub (is the repo private?); `GAME_TITLE` chosen (the GitHub repo is already named Hydra, one of the candidates in Q-05).

### M1 API service  (owner B, day 1)

**Goal.** `storm-api` passes all TC-A tests locally.  
**Exit criteria.** TC-A-01 to TC-A-15 pass against fakeredis; image builds for linux/amd64 and runs as uid 10001.  
**Watch.** R-07 image architecture, R-10 probe tightness depends on this code, R-14 agent drifts from the PRD.  
**Files.** `services/api/app.py`, `requirements.txt`, `Dockerfile`, `tests/`.

- [x] **T-010** (B, 1 h) API: settings object, ASGI latency middleware, 1 KB body limit, `GET /api/health`, `POST /api/join`  
  Requirements: FR-A-01, FR-A-02, FR-A-03, FR-A-10, FR-A-12, FR-A-14, FR-S-08, FR-S-09, NFR-PF-01, NFR-MT-01, NFR-MT-02. Acceptance: TC-A-01, TC-A-02, TC-A-03, TC-A-14 pass; health answers in under 50 ms while threads are busy.
  Done 2026-12-15 (reviewed, fixes applied): TC-A-01, TC-A-02, TC-A-03, TC-A-14 pass; health under 50 ms with 40 busy threads (needs the 0.5 ms GIL switch interval, D-045). Local run, fakeredis; not yet on the pod.
- [x] **T-011** (B, 1.5 h) API: `POST /api/fire` with `burn_cpu`, rate limit, one-pipeline score and publish, 30 s player cache; no per-tap logging; the API never gates by phase  
  Requirements: FR-A-04, FR-A-05, FR-A-06, FR-A-07, FR-A-08, FR-A-11, FR-A-13, FR-G-07, FR-G-14, NFR-PF-02, NFR-PF-06. Acceptance: TC-A-04 to TC-A-08 and TC-A-11 to TC-A-13 pass; a unit test proves the fire path logs nothing (static half of TC-K-12; the live half is in T-051).
  Done 2026-12-15 (reviewed, fixes applied): TC-A-04 to TC-A-08, TC-A-11 to TC-A-13 pass; fire path logs nothing (test_fr_a_13). Local run, fakeredis; not yet on the pod.
- [x] **T-012** (B, 0.5 h) API: `POST /api/power` with round id and NX key  
  Requirements: FR-A-09, FR-G-08. Acceptance: TC-A-09, TC-A-10, TC-A-15 pass.
  Done 2026-12-15 (reviewed, fixes applied): TC-A-09, TC-A-10, TC-A-15 pass. Local run, fakeredis; not yet on the pod.
- [x] **T-013** (B, 1 h) API: `requirements.txt` (pinned), Dockerfile (python:3.12-slim, uid 10001), local amd64 build  
  Requirements: FR-K-12, NFR-MT-03, NFR-SC-04, D-024, D-032. Acceptance: image under 200 MB; built with `--platform linux/amd64`; `docker run` as uid 10001; `/api/health` answers.
  Progress 2026-12-16: compose image is linux/amd64, runs as uid 10001, health answers. Size: 156 MB unpacked layers, but `docker image inspect` and `docker images` report 205 MB (over 200) with the containerd store, which also counts the compressed copy. Unticked until the human says which measure counts.
  Done 2026-12-16: rebuilt with `--no-compile`; linux/amd64, uid 10001, `/api/health` answers in the compose stack; image reports 194.7 MB (148 MB unpacked), under 200. Not yet pushed or run on the pod.

### M2 Terraform base  (owner A, days 1-2)

**Goal.** Whole AWS stack builds and destroys cleanly.  
**Exit criteria.** TC-I-01 to TC-I-10 pass; `kubectl get nodes` shows server and one worker Ready; destroy leaves nothing.  
**Watch.** R-01 Learner Lab cannot create IAM roles, R-06 bootstrap fails on a fresh account, R-08 forgotten stack, R-17 provider changes, R-18 ALB unhealthy at first apply (expected).  
The files in `infra/` are reference drafts: parsed, never planned. Expect small fixes; record each in Handover.

- [x] **T-020** (A, 1 h) Terraform: provider, variables with validation, lookups (zones that offer the type, Ubuntu 24.04 AMI), VPC, subnets, route table  
  Requirements: FR-I-02, NFR-MT-06. Acceptance: `terraform fmt -check` and `validate` pass; plan shows network resources only; the infra-checker subagent has no blocking findings.
  Done 2026-12-15: `terraform fmt -check` and `validate` pass (after `terraform init -backend=false`); independent review found no blocking issues and its fixes are applied (AMI drift guard, IAM profile dependency, IPv4-only /32 check, project name rule, userdata curl checks). `terraform plan` needs AWS credentials and was not run, so 'plan shows network resources only' and the 27/24 resource counts are unverified.
- [ ] **T-021** (A, 1 h) [AWS] Terraform: security groups, key pair and sensitive file, S3 bucket and public access block, gated IAM role and profile  
  Requirements: FR-I-03, FR-I-08, FR-I-09, FR-I-11, FR-S-05, FR-S-06, NFR-SC-01, NFR-SC-02. Acceptance: TC-I-03 and TC-I-07 pass after apply; TC-I-10 passes (plan with `existing_instance_profile` set shows 24 resources and no IAM); the S3 policy has no wildcard.
  Progress 2026-12-16: `terraform plan` run (read-only): 27 to add; 22 and 6443 only from the operator /32, port 80 public on the ALB only, nodes take 80 from the ALB only, IMDSv2 required hop limit 2, ASG 1/1/3 with EC2 health checks, S3 public access blocked, IAM `s3:PutObject` on `results/*`, no NAT. vCPU quota 16 (8 needed). Not applied: no AWS budget exists yet (T-002).
- [ ] **T-022** (A, 1 h) [AWS] Terraform: k3s token, server instance with user data, ALB, target group, server attachment, listener  
  Requirements: FR-I-04, FR-I-07, R-06. Acceptance: bootstrap log `/var/log/tapstorm-bootstrap.log` read if the node does not join; TC-I-04 (IMDSv2 required, hop limit 2) and TC-I-06 (listener 80, health path `/api/health`, idle timeout 120) pass; server Ready; `curl` to the ALB returns 503 (no healthy target yet; expected, R-18).
  Progress 2026-12-16: first apply failed on `t3.medium` (Free plan), retried with `t3.small` (D-050) and a second admin /32 (D-059): 5 added, 1 changed; server Ready; listener and target group serve `/api/health`. TC-I-04 and TC-I-06 not run by their exact steps.
- [ ] **T-023** (A, 1 h) [AWS] Terraform: launch template, Auto Scaling Group, target-tracking policy, outputs  
  Requirements: FR-I-05, FR-I-06, FR-I-10. Acceptance: TC-I-05 and TC-I-08 pass; one `agent-i-...` node Ready. Evidence: E-02.
  Progress 2026-12-16: applied; one `agent-i-...` node Ready next to the server within about a minute (k3s v1.37.3+k3s1), ASG and CPU policy created. TC-I-05 and TC-I-08 not run by their exact steps.
- [ ] **T-024** (A, 1 h) [AWS] Run the full cycle once: plan (33 resources with the season Lambda of D-060, 27 without), apply, connect kubectl, destroy, empty-list checks  
  Requirements: FR-I-01, FR-I-12, NFR-CO-01, NFR-CO-03, G6, G7, R-15. Acceptance: the real time M2 took is compared with its 5 h estimate (more than twice means start dropping items per the contingency list); TC-I-01, TC-I-02 (subnet zones come from the offerings lookup) and TC-I-09 pass; plan count, apply time and cost rate written to Measurements. Evidence: E-01.

### M3 Board, pages, bots, local compose  (owner B and A, day 2)

**Goal.** A full round plays locally with bots and a phone.  
**Exit criteria.** TC-B-01 to TC-B-15, TC-U-01 to TC-U-20 (local), TC-T-01 to TC-T-04 and TC-E-01 pass.  
**Watch.** R-11 players do not understand the game, R-12 bots mistaken for people, R-13 scope creep, R-14 drift from the PRD.  
**Files.** `services/board/` (app.py, static/play.html, static/board.html, tests/), `tools/`, `docker-compose.yml`, `dev/nginx.conf`.

- [x] **T-030** (B, 1 h) Board: settings, state structures, `percentile`, rules engine with an injectable clock, test helpers (`tests/fake_clock.py`, `tests/load_profile.py`)  
  Requirements: FR-G-01, FR-G-02, FR-G-03, FR-G-04, FR-G-05, FR-G-06, FR-G-12, NFR-MT-01. Acceptance: TC-B-01 to TC-B-05 pass; the percentile tests pin n=5, n=21 (index 19) and the half-way cases n=11 and n=31 of Python's `round()` so a refactor cannot change them (D-039).
  Done 2026-12-15 (reviewed, fixes applied): TC-B-01 to TC-B-05 pass (percentile pins n=5, 11, 21, 31; rules engine on a fake clock). Local run with fakeredis and moto; not yet on the cluster.
- [x] **T-031** (B, 1.5 h) Board: background tasks, snapshot builder with peak tracking, SSE endpoint with bounded queues, `/lite`, `/info`, `/qr.svg`, `/healthz`  
  Requirements: FR-B-04, FR-B-12, FR-G-11, NFR-PF-03, NFR-PF-05, NFR-PF-10. Acceptance: TC-B-08 to TC-B-11, TC-B-14, TC-B-15 pass; peak ready pods and peak requests per second are in the snapshot; board CPU under 100 SSE clients is measured on AWS in T-051.
  Done 2026-12-15 (reviewed, fixes applied): TC-B-08 to TC-B-11, TC-B-14, TC-B-15 pass (SSE framing, slow client, snapshot under 8 KB, QR, info, lite). Board CPU with 100 clients is still to be measured in T-051. Local run with fakeredis and moto; not yet on the cluster.
- [x] **T-032** (B, 0.5 h) Board: Kubernetes reader (pods, HPA, nodes) with `K8S_MODE=off` fallback; degraded-state data for the banners  
  Requirements: FR-B-05, FR-B-08, FR-B-13, NFR-AV-03, NFR-AV-04. Acceptance: TC-B-12 passes (Kubernetes read fails: game continues with `k8s_error`; Redis stops: `redis_error`, resubscribe within 1 s).
  Done 2026-12-15 (reviewed, fixes applied): TC-B-12 passes (Kubernetes read failure keeps the game running with `k8s_error`; Redis outage sets `redis_error` and resubscribes in about 1 s). `read_cluster` itself is untested against a real API server. Local run with fakeredis and moto; not yet on the cluster.
- [x] **T-033** (B, 0.5 h) Board: host endpoints (start, reset, reset-players, save to S3), leaderboard freeze, result schema  
  Requirements: FR-H-01, FR-H-02, FR-H-03, FR-H-04, FR-H-06, FR-H-07, FR-G-09, FR-G-10, FR-G-14, FR-R-01, FR-R-02, FR-R-03, FR-R-04, FR-S-03, FR-S-09. Acceptance: TC-B-06, TC-B-07, TC-B-13 pass; scores keep rising after OVER while the frozen leaderboard stays; the host key never appears in a log line; key compared with `hmac.compare_digest`.
  Done 2026-12-15 (reviewed, fixes applied): TC-B-06, TC-B-07, TC-B-13 pass (moto S3; host key via constant-time compare, never logged by the app; the Dockerfile turns the uvicorn access log off). Local run with fakeredis and moto; not yet on the cluster.
- [x] **T-034** (B, 1 h) Phone page: P1 to P5, fire loop, power-up, offline handling, wake lock, polls `/lite` every 2 s (D-042)  
  Requirements: FR-P-01, FR-P-02, FR-P-03, FR-P-04, FR-P-05, FR-P-06, FR-P-07, FR-P-08, FR-P-09, FR-P-10, FR-P-11, FR-P-12, FR-P-13, FR-P-14, FR-G-13, FR-S-07, NFR-UX-01, NFR-UX-02, NFR-UX-03, NFR-UX-04, NFR-UX-05, NFR-UX-08. Acceptance: TC-U-01 to TC-U-10 and TC-U-20 pass on an emulated phone (360x640 and 390x844).
  Done 2026-12-15: driven in the browser pane at 375x812 against a local stack (fake Redis, real API and board, K8S off): TC-U-01 (join, inline errors), -02 (reload keeps player), -03 (phase follows host), -04 (21 requests in 2 s, 1 in flight at most, none after release, context menu blocked), -06 (power-up 10 s then USED), -07 (removed player gets P5), -08 (offline banner at 13 s, recovers, player kept), -09 (result screen), -20 (XSS name shown as text) behave as specified. Not run: 360x640, 390x844 and 320x568 sizes, real touch input, iOS Safari, wake lock (TC-U-05 rank is partly met: score is counted on the phone, rank appears on the result screen only; see D-046). Two static checks added to the board tests.
- [x] **T-035** (A, 1.5 h) Projector page: layout, pod boxes by state, dots, leaderboard, sparkline, breach bar, HPA line, degraded banner, host bar, winner banner, reduced motion, shortcuts  
  Requirements: FR-B-01, FR-B-02, FR-B-03, FR-B-04, FR-B-05, FR-B-06, FR-B-07, FR-B-08, FR-B-09, FR-B-10, FR-B-11, FR-B-12, FR-B-13, FR-B-14, FR-B-15, FR-B-16, FR-H-05, FR-H-08, FR-G-13, FR-S-07, NFR-UX-04, NFR-UX-05, NFR-UX-06, NFR-UX-07, NFR-UX-09, NFR-UX-10. Acceptance: TC-U-11 to TC-U-20 pass locally; no scroll at 1920x1080 and 1280x720; DOM never above 300 dots.
  Done 2026-12-15 (local, browser pane): live stream checked with 8 labeled bots (leaderboard, sparkline, header, host buttons by phase); layout, pod states (ready, starting, pending, terminating), node columns, HPA line, finale card, degraded banner, winner banner (shown while `banner_ms_left` > 0), dot cap (400 sent, 300 in the DOM) checked with synthetic snapshots at 1920x1080 and 1280x720: no scroll. Not run: F/H shortcuts, reduced-motion emulation, QR from a real host, reconnect after killing the board (TC-U-16 is a platform test), fullscreen, delay from tap to dot (needs the pod, T-051). Static page checks added to the board tests.
  Progress 2026-12-16: re-run on the compose stack: TC-U-11 (1920x1080 and 1280x720, no scroll, QR in lobby), TC-U-12 (empty in lobby and warmup, fills in battle), TC-U-18 `H` only, TC-U-19 (hidden without `?key=` seen earlier; buttons follow phase; Reset players asks to confirm) pass; 6 bots: at most 19 dots in the DOM; the page reconnected after a board restart (checked 8 s later, the 4 s limit was not timed). Not run: `F` fullscreen, TC-U-17 with real reduced-motion emulation, tap-to-dot delay.
- [x] **T-036** (A, 0.5 h) Bot tool, results graph script, `tools/requirements.txt`  
  Requirements: FR-T-01, FR-T-02, FR-T-03, FR-T-04, FR-T-05, FR-T-06, FR-T-07, FR-T-08, FR-R-05, R-12. Acceptance: TC-T-01 to TC-T-04 pass; every bot appears as `BOT-<tag>-NN`; matplotlib is kept out of the service images; TC-E-06 is run later in T-090.
  Done 2026-12-15: TC-T-01 to TC-T-04 pass against an in-process fake of the public API; TC-E-06 figure written from a sample result (PNG). Bots only use join, fire and power; the server forces the `BOT-` prefix. Not yet run against the real API over HTTP (needs T-037 compose or the pod); FR-T-07 (100 bots at 2/s) is for T-061.
- [ ] **T-037** (B, 1 h) `docker-compose.yml`, `dev/nginx.conf`; play a full local round with 6 bots and one phone  
  Requirements: PRD 10.8, NFR-MT-05. Acceptance: TC-E-01 passes; with no autoscaler locally, 5 bots at 8 requests per second make the players win (expected local result); runs from PowerShell and Git Bash.
  Progress 2026-12-15: `docker-compose.yml` and `dev/nginx.conf` written (two API replicas with distinct pod names, nginx playing the Ingress, SSE unbuffered); YAML parsed, nginx and compose NOT run (Docker paused), so TC-E-01 is unverified. A reviewer's wording and pod-name findings are fixed.
  Progress 2026-12-16: stack runs from PowerShell; API containers capped at 0.5 CPU like the pods; a round with 5 bots at 8/s ended with the players winning (2026-12-16), without the cap the cloud won. Left: one real phone, the same run from Git Bash. Offline banner checked in the browser pane (API stopped: banner after about 15 s of holding, clears on recovery).
  Progress 2026-12-16 (later): 6 labeled bots run from Git Bash against the compose stack: players won, 999 taps, 0 errors (TC-E-01 bot half). Still left: one real phone.
- [ ] **T-038** (B, 0.5 h) Board Dockerfile, pinned requirements, amd64 build  
  Requirements: FR-K-12, NFR-MT-03, NFR-SC-04, D-024, D-032. Acceptance: image under 250 MB; runs as uid 10001; built with `--platform linux/amd64` (R-07).
  Progress 2026-12-16: linux/amd64, uid 10001, `--no-compile` added. Size: 221 MB of unpacked layers; `docker images` showed 289 MB (over 250). Unticked for the same question as T-013.
  Progress 2026-12-16 (later): rebuilt; 220.5 MB unpacked, `docker image inspect` reports 289 MB. Unticked: the human decides which measure the 250 MB limit means.
- [ ] **T-039** (A+B, 1 h) UI quality and accessibility pass over both pages  
  Requirements: NFR-UX-01, NFR-UX-02, NFR-UX-03, NFR-UX-04, NFR-UX-05, NFR-UX-06, NFR-UX-07, NFR-UX-08, NFR-UX-09, NFR-UX-10, FR-P-13, FR-P-14, FR-B-14, FR-B-16, FR-S-07, R-11. Acceptance: the 8-item checklist of PRD 11.10 is ticked; TC-U-02, TC-U-08, TC-U-17, TC-U-18 re-run; contrast at least 4.5:1; layout holds at 320x568 and in landscape; someone who did not write the pages plays P1 to P5 cold (dry run of TC-E-02, G1). Evidence: E-07 (local screenshots), E-17.
  Progress 2026-12-15 (automated half only): phone page fits 320x568 without scroll (fire button 204 px, 64 percent of the width), has a landscape layout (button left, stats right, 568x320, no scroll); contrast of every text pair computed: all at least 4.5:1 after fixing white-on-red (3.3:1) on the BATTLE chip and the offline banner (now dark text, 6.0:1; the PRD wireframe says white text, NFR-UX-04 wins); board: `H` hides the host bar, host bar absent without `?key=`, QR visible in lobby at 1280x720, no scroll. Left open: the cold read by someone who did not write the pages (needs a person), reduced-motion emulation, `F` fullscreen, Playwright-free checklist items 1 and 7 on a real phone, E-17 screenshots.
  Progress 2026-12-16: 320x568 phone page: no scroll, fire button 216 px; TC-U-02 reload keeps the player. Left: cold read by another person, real phone, reduced-motion emulation, `F`, E-17 screenshots.

- [x] **T-044** (A+B, 4 h) Admin login and console, admin controls, game layer on both pages (asked for by the humans on 2026-12-16; D-056, D-057, D-058)  
  Requirements: FR-H-01, FR-H-05, FR-H-06, FR-H-08, FR-S-03, FR-P-04, FR-P-09, FR-B-04, FR-B-09, FR-G-13, NFR-SC-05, NFR-UX-04. Acceptance: the D-056, D-057 and D-058 tests pass with the rest of `pytest`; `/board`, `/events` and `/host/*` refuse a caller without a session (TC-S-03 locally); `?key=` is refused; the login locks a client after 5 failures; a removed player's next tap gets 403; joining is refused while locked; snapshot under 8 KB with feed, wall and awards; no player id in `/lite` or the snapshot; local stack run in a browser: login, projector redirect, lobby wall, countdown, rank on the phone, result card with awards; no scroll at 1920x1080, 1280x720 and 320x568; the code-reviewer subagent has no blocking findings.
  Done 2026-12-16 (branch `claude/gracious-wozniak-mqbr94`, local only): 203 tests pass (D-056 to D-058 included), ruff, manifest validation, plan coverage and the secret scan pass. Browser run on a local stack (Redis, 2 API replicas, board, nginx): 36 of 36 checks pass (login and lockout message, `/board` redirect, cookie HttpOnly and SameSite=Strict, lobby QR and wall, join lock, announcement on both pages, countdown, live rank and gap, Remove sends the phone to P5 at once, result card with podium and awards, feed callouts, admin log, logout; no scroll at 1920x1080, 1280x720 and 320x568). Board image builds for linux/amd64, runs as uid 10001 and refuses to start without the hash. code-reviewer: no blocking findings; its should-fix items are fixed (non-ASCII cookie, CSRF token or password gave 500, now refused; wrong `X-Host-Key` guesses now count toward the login limits, checked live: 403 five times, then 429; the board refuses the published compose hash with `K8S_MODE=on`; the secret scan matches only full hashes and allows only the documented local one). Not run: a real phone, the ALB and the cluster (T-041, T-050).

- [ ] **T-045** (A+B, 2 h) [AWS] Season leaderboard: S3-triggered Lambda updates `season/season.json` from each saved round (D-060; course alignment idea 1, week 7th and Lab 7)  
  Requirements: FR-R-01, FR-R-02, FR-S-01, G5. Acceptance: the 17 tests in `services/season/tests` pass; `terraform validate` passes and a plan shows 6 to add for the season resources; after a targeted apply, Save to S3 on a finished round makes `season/season.json` appear within 10 s with `rounds` 1; the function log has one line per round and no player id; the role cannot write `results/` (an `aws s3 cp` with the function's policy simulated or `iam simulate-principal-policy` shows deny).
  Progress 2026-12-16: handler, 17 tests (pass), Terraform (log group, role, policy, function, permission, bucket notification) and lock file written; `terraform validate` passes; `terraform plan` read-only: 6 to add for the season resources. infra-checker: one blocking finding fixed (a prefix condition on `ListBucket` would have turned a missing season file into 403); code-reviewer: no blocking findings, should-fix items fixed (bad or old season files, a second save of one round, MVP rule, wins tally). Not applied; the new `hashicorp/archive` provider needs the humans' yes.
  Progress 2026-12-20: applied at the human's request: 6 added, 0 changed. `simulate-principal-policy`: `results/` denied, `season/` allowed. Re-copying saved round 4 in place fired the S3 event and season.json appeared in about 3 s; rounds 6, 7 and 10 were added by `aws lambda invoke`; a second invoke of the same rounds was not counted twice (rounds 4, cloud 3, players 1). Left: Save to S3 on a newly finished round.
  Progress 2026-12-21: Save to S3 on a newly finished round (round 38) updated `season/season.json` 9 s later.

- [ ] **T-046** (A, 1.5 h) [AWS] Live CloudWatch dashboard, alerts and results-bucket lifecycle (D-062; course alignment idea 2, monitoring)  
  Requirements: FR-I-06, FR-I-08, FR-R-01, NFR-CO-03, NFR-AV-02, G4, G6, R-05. Acceptance: `tools/tests/test_infra_static.py` passes; `terraform validate` passes; the targeted plan of runbook 8C shows `8 to add, 0 to change, 0 to destroy`; a test alarm (`set-alarm-state`) emails the operator; `asg-scaled-out` goes to ALARM in the finale and its time is in Measurements; after destroy the alarm, dashboard and topic lists are empty.
  Progress 2026-12-20: `infra/observability.tf` (dashboard, SNS topic, 4 alarms, versioning, lifecycle, optional pre-warm schedule), 14 static tests and runbook 8C written; read-only targeted plan: 8 to add, 0 to change. Not applied.
  Progress 2026-12-20 (later): applied: 8 added, 0 changed; group metrics turned on by CLI; 4 alarms OK; versioning and both lifecycle rules in place. Left: alert email address, test alarm, finale.
- [ ] **T-047** (A+B, 2 h) Incident timeline on the board: self-healing measured live as MTTD and MTTR, saved scaling timeline (D-063)  
  Requirements: FR-B-07, FR-B-08, FR-R-02, NFR-AV-01, NFR-AV-02, G4. Acceptance: the 21 `test_d_063_*` tests pass; snapshot frame under 8 KB with 5 incidents; T-062 and T-063 show a machine and a pod incident with times on the projector and in the saved round.
  Progress 2026-12-20: `board_incidents.py`, the projector card, the console panel and `GET /host/incidents` written; 21 tests pass; a board-made round with a simulated lost node recorded MTTD 1 s and MTTR 31 s and a 66-row timeline. Not run on the cluster.
  Progress 2026-12-20 (later): deployed in image 1.2. The board Dockerfile did not copy `board_incidents.py` (crash at start, found in the compose stack); fixed, with `tools/tests/test_dockerfiles.py` as guard. Incident times on the cluster still wait for T-062 and T-063.
- [ ] **T-048** (A+B, 1 h) Flash-sale simulator: predict and tune a round before paying for it (D-064; course weeks 10 and 11, cloud simulation)  
  Requirements: G2, G3, R-02, R-03, R-15. Acceptance: `tools/tests/test_flash_sim.py` passes; `calibrate` reads the T-060 log and a saved round file; `whatif` and `compare` print tables marked [M]; recalibrated after each AWS tuning set.
  Progress 2026-12-20: `tools/flash_sim.py`, 25 test cases and `docs/simulator.md` written; calibrated on the two fair runs of tuning set 1 (pod start 15 s, metrics lag 37.5 s); first [M] suggestion `BREACH_SECONDS` 30 or `GRACE_SECONDS` 55, to be decided on AWS in T-060.

- [ ] **T-049** (B, 2 h) [AWS] Admin-controlled bots and instant taps (asked for by the human on 2026-12-20; D-065, D-066)
  Requirements: FR-T-02, FR-P-06, FR-P-09, FR-H-01, NFR-UX-01. Acceptance: the `test_d_065_*` tests pass; the admin sets, changes and removes bots from the console on AWS; a round is 15 s of warm-up and 60 s of battle; the phone's score moves at once on a press.
  Progress 2026-12-20: built, reviewed (no blocking findings) and deployed as board image 1.3.1 with the new `storm-bots` pod. Local Chrome run: score moved 4 ms after the press while the server took 1,127 ms. On AWS: 2 rounds with 5 admin bots, no failed taps. Projector lag found and fixed (D-067, image 1.3.2): snapshot age in play fell from 1.55 s median and 13.9 s worst to 0.26 s and 0.77 s.
  Progress 2026-12-21: 50 admin bots in a round on AWS: 1,179 taps, 2 client timeouts, no 502 (board image 1.3.4).

### M4 Manifests and first deploy  (owner A, B pushes images, days 2-3)

**Goal.** App runs in the cluster behind the ALB.  
**Exit criteria.** TC-K-01 to TC-K-04 and TC-K-09 pass; ALB targets healthy; `curl $ALB/api/health` returns JSON.  
**Watch.** R-04 venue network buffers SSE, R-07 image architecture, R-10 probes, R-18 ALB unhealthy until pods are ready.  
The files in `k8s/` are reference drafts: schema-checked, never applied.

- [x] **T-040** (A, 2 h) Check and finish manifests 00 to 60 (RBAC, ClusterRole for nodes, probes, security contexts, NetworkPolicy); write `k8s/secrets.md`; validate  
  Requirements: FR-K-01, FR-K-02, FR-K-03, FR-K-04, FR-K-05, FR-K-06, FR-K-07, FR-K-08, FR-K-09, FR-K-10, FR-K-11, FR-K-12, FR-K-13, NFR-SC-02, NFR-SC-04, NFR-MT-06, R-10. Acceptance: probe numbers equal D-036; `kubernetes-validate --strict -k 1.31.0 k8s/*.yaml` passes; TC-K-02 passes statically (no `replicas:` on the API, requests 250m, limits 500m); infra-checker has no blocking findings; placeholders listed for the human, never invented.
  Done 2026-12-15: `kubernetes-validate --strict -k 1.31.0` passes on all 7 manifests (run per file); 19 static tests in `tools/tests/test_manifests.py` pass (no `replicas` on the API, 250m/500m, probes equal D-036, RBAC verbs, NetworkPolicy, hardening); `k8s/secrets.md` written. Reviewer notes kept: Redis runs as uid 999 with a read-only root file system [D], so a CrashLoop in T-041 means try removing `readOnlyRootFilesystem`; `AWS_REGION` and `COST_PER_HOUR` must be checked against the real region before apply. infra-checker-style review done by an independent agent; nothing applied.
- [ ] **T-042** (A, 1 h) Operator runbook `docs/ops/runbook.md`: start, demo and end checklists, ASG pin and finale commands (bash and PowerShell), tuning commands, troubleshooting links  
  Requirements: PRD 17.3, 13.5, 14.10, NFR-CO-03, NFR-CO-04, R-08. Acceptance: a second person can follow it without help; the Windows variants of PRD Appendix H.3 are included (HPA patch by file edit, Secret by `[guid]`).
  Progress 2026-12-15: `docs/ops/runbook.md` written with bash and PowerShell variants and who runs each command; reviewer findings fixed (no host-key read-back, `WORK_MS` set on both deployments, post-finale ASG pin needs desired capacity, wider empty-list checks). Left open: a second person has not followed it, and every command is [D] until the live stack exists.
- [ ] **T-043** (A, 0.5 h) Pre-deploy gate (PRD 19.8): dependency audit, secret check, placeholders, image architecture  
  Requirements: FR-S-04, FR-S-10, NFR-SC-03, R-07, R-09. Acceptance: TC-S-10 (`pip-audit` on the pinned requirements) and TC-S-04 (no ignored file tracked, scan passes) pass; `grep -n "YOUR_\|REPLACE_" k8s/*.yaml` lists only what the human will fill; `docker image inspect` shows linux/amd64 for both images; budget alarm exists; the human has read `terraform plan`.
  Progress 2026-12-15: `pip-audit` full-resolve audit clean after D-047 (it found 6 advisories in starlette before); `check_secrets.sh` OK. Left: `grep YOUR_|REPLACE_` list for the human (see `k8s/secrets.md`), `docker image inspect` (Docker paused), budget alarm, human reads `terraform plan`.
  Progress 2026-12-16: read-only review (4 agents) of infra, manifests, runbook and app done and confirmed findings fixed; 140 tests, ruff, manifest validation and `terraform validate` pass. `terraform plan` stops: `project_name` and `my_ip_cidr` have no value (human creates `infra/terraform.tfvars`).
  Progress 2026-12-16: gate run: `pip-audit` on both requirements files finds no known vulnerabilities, secret scan OK, both images linux/amd64, only the three expected placeholders, $5 budget exists with alerts, `terraform plan` read (27 to add). Left: the human reads the plan before apply.
- [ ] **T-041** (A+B, 2 h) [AWS] Push images (B), fill placeholders, create the Secret by command, deploy, check every layer with the curl sequence  
  Requirements: FR-K-14, FR-A-14, FR-K-01, FR-K-11, FR-B-12. Acceptance: TC-K-01, TC-K-03, TC-K-04, TC-K-09 pass (SSE through the ALB arrives about 4 per second); ALB targets healthy. Evidence: E-03, E-04, E-06.
  Progress 2026-12-16: images `hammad420/storm-api:1.1` and `storm-board:1.1` pushed (linux/amd64, uid 10001); placeholders filled in a copy outside the repo; Secret created by the human (host key and admin hash); all pods Running, both ALB targets healthy, HPA 2 pods at 1% CPU. Through the ALB: `/api/health`, `/play`, `/admin`, `/lite`, `/info`, `/qr.svg`, `/healthz` answer 200; `/board` and `/board?key=` redirect to `/admin`; `/events` and `/host/start` answer 403 without a session; 3 labeled bots for 20 s: 332 taps, 0 errors, 0 429, client median 390 ms (mostly network from Pakistan). Not run yet: TC-K-09 SSE rate (needs an admin session), TC-K-03 and TC-K-04 by their exact steps.
  Progress 2026-12-20: images 1.2 pushed and rolled out (API 2 pods on 2 nodes, board 1); stale NotReady node entry deleted; both ALB targets healthy; 3 labeled bots for 20 s through the ALB: 224 taps, 0 errors; no error lines in the pod logs. Roll out before Start: a rollout can add a pod incident to the round.

### M5 First game on AWS  (owner A+B, day 3)

**Goal.** A real round with real phones on AWS; baseline numbers recorded.  
**Exit criteria.** TC-E-03 and TC-K-08 pass; baseline p95 and pod counts written to Measurements.  
**Watch.** This is the riskiest block: code, images and cluster meet for the first time. Protect it.

- [ ] **T-050** (A+B, 2 h) [AWS] Play the first real round on AWS with phones; fix wiring problems found  
  Requirements: FR-G-01, FR-G-02, FR-G-03, FR-G-04, FR-B-04. Acceptance: TC-E-03 passes; the QR code shows the ALB address (set `PUBLIC_URL` if not). Evidence: E-07 (lobby, battle, over).
  Progress 2026-12-16: first round on AWS with 2 phones (Hammad, Hehe), 1.1 images, ASG at 1 worker. Admin login, QR join and Start worked; warm-up 45 s, battle 150 s. HPA went 2 to 4 pods about 3 s into the battle and 6 pods 15 s later; p95 peaked at 826 ms (breach counter 0.4 s), then fell to about 100 ms with 6 pods. Cloud won; 1,726 taps, peak 15.5 req/s; podium and four awards shown. Timeline: `evidence/T-050-round1-timeline.log` (5 s samples). Left: confirm the QR showed the ALB address, Save to S3, E-07 screenshots.
  Progress 2026-12-16 (round 2): phones plus 12 labeled bots `BOT-R2-NN` at 8 taps/s with power-ups, started at warm-up. p95 rose to about 2,000 ms within 15 s of warm-up; HPA 2 to 5 to 8 pods by the end of warm-up and 10 (the maximum) 10 s into battle; no Pending pods, still 2 nodes. Players won about 20 s into the battle. Bots: 10,181 taps, 0 errors, 0 429, client p95 1,735 ms. The game is far too easy for the players at this load, which T-060 tunes (one knob at a time). Logs: `evidence/T-050-round2-*.log`.
- [ ] **T-051** (A+B, 1 h) [AWS] Record baseline numbers: time to first scale-up, peak pods, p95 at 60 s, tap cost, health latency, dot delay, board CPU with 100 SSE clients, ALB and SSE behaviour; RBAC proofs  
  Requirements: NFR-PF-01, NFR-PF-02, NFR-PF-04, NFR-PF-08, NFR-PF-10, FR-A-13, G2. Acceptance: TC-K-08 (four `auth can-i` answers) and TC-K-12 (no per-tap log lines in `kubectl logs`) pass; all numbers in Measurements. Evidence: E-17.
  Progress 2026-12-21: TC-K-08 (yes, yes, no, no) and TC-K-12 (0 tap lines) pass. `/api/health` under load: median 41 ms, p99 181 ms inside a busy pod, so the 50 ms target is missed at p99; no probe failed because of it. Left: dot delay, board CPU with 100 streams (needs the host key).

### M6 Tuning and the two-loop finale  (owner A+B, day 4)

**Goal.** The game is close; both loops demonstrated and timed.  
**Exit criteria.** TC-L-01 to TC-L-03, TC-L-05 to TC-L-10, TC-K-05 to TC-K-07, TC-K-10, TC-K-11 pass; timings recorded.  
**Watch.** R-02 unbalanced game, R-03 model wrong, R-05 ASG does not add a machine in time, R-10 pods restart under load, R-15 estimates too low.

- [ ] **T-060** (A+B, 2.5 h) [AWS] Pin the ASG to 1; Run A and Run B; tune one knob at a time until the stopping rule of PRD 15.3 is met  
  Requirements: FR-G-03, FR-G-04, FR-G-12, FR-K-05, G2, G3, R-02, R-03, R-10. Acceptance: TC-L-01, TC-L-02, TC-L-03, TC-L-05, TC-K-05, TC-K-06, TC-K-07 pass; final constants recorded and a decision superseding D-038 written; manifests match what was tested. Evidence: E-07, E-08, E-11.
  Progress 2026-12-16: first recorded set, ASG 1, constants of D-038 (`evidence/T-060-tune-set1.log`): Run A x3 all cloud; Run B x4 cloud 3, players 1. Not usable for the stopping rule: rounds 2 to 5 started with 8 to 10 pods still up from the round before (only rounds 1, 6 and 7 started at 2 pods: cloud, cloud, players). No constant changed. Next set: wait until the HPA is back at 2 pods before each Start, and fix the warm-up samples counting toward the breach first.
  Progress 2026-12-20: warm-up fix done (D-061: BATTLE p95 uses battle taps only), with the other accuracy fixes from the 2026-12-16 review (cost rate from ready nodes, warm-up countdown, live power-up values on the phone, kicked player off the lobby wall, `sse_load.py` sends the host key). 227 tests; not yet deployed (images 1.2 not built: Docker engine would not start).
  Progress 2026-12-20 (later): tuned for the 15 s + 60 s round (D-066, D-068): `BREACH_SECONDS` 40; 5 admin bots, every round from 2 pods: no power-ups cloud 3 of 3, with power-ups players 3 of 4. TC-L-05 run 2026-12-21: 3 bots at 10/s plus 2 bots that used their power-ups at the same second (round 38): cloud won, peak p95 4.8 s. Recheck after D-069 to D-071: cloud 3 of 3 without power-ups, players 4 of 4 with them.
- [ ] **T-061** (A+B, 1.5 h) [AWS] Finale: raise ASG max and HPA max, 100 bots for 10 minutes, record Pending pods, the new machine and scale-in times  
  Requirements: FR-B-07, FR-B-08, FR-K-14, FR-T-07, NFR-PF-07, NFR-PF-09, G4, R-05. Acceptance: TC-L-06, TC-L-07, TC-L-08, TC-L-10 pass; timings recorded; ASG pinned back to 1 and stale nodes deleted. Evidence: E-09, E-10.
  Progress 2026-12-21: finale run twice (`evidence/T-061-finale*.log`). Run 1: 14 pods, 6 Pending; after 5 minutes the server stopped answering and had to be rebooted (fixed by D-069). Run 2: 12 pods and 8 Pending (insufficient CPU), new worker Ready about 47 s after its launch and 400 s after the load began, 20 pods on 3 nodes, no pod restarts, `asg-scaled-out` in ALARM. TC-L-06 and TC-L-07 pass. Run 3 (2026-12-21, after D-069 to D-071, `evidence/T-061-finale3*.log`): 9 Pending; a new worker launched 4.3 min after the load began, Ready at 5.3 min; 19 to 20 pods on 4 nodes; server memory at most 82 percent; no pod restarts; of 39,043 bot taps 103 failed on the client (30 s timeout or the laptop link). Traefik counted no 500, 502 or 504 answers for taps; the ALB counted 67 target 5XX in that window, cause not found. Pods were back to 2 about 3.5 min after the load ended; the extra workers left after 18 and 19 min (TC-L-08 wants 10 to 15). In run 2 TC-L-10 failed: 744 of 30,955 bot taps failed, 171 of them on the server side (502, fixed by D-070), the rest with the laptop's internet link, which dropped during the run. Left: one clean 10 minute run from a steady network, and the natural scale-in time (TC-L-08).
- [ ] **T-062** (A, 1 h) [AWS] Machine self-healing: terminate one worker, time the ALB reaction and the replacement  
  Requirements: FR-I-05, NFR-AV-02. Acceptance: TC-L-09 and TC-K-11 pass (ALB target unhealthy in about 20 s, game continues, ASG launches a replacement); times recorded.
  Progress 2026-12-21: worker terminated during a round (`evidence/T-062-machine-loss.log`): the round went on to its end with scores intact; most taps hung for about 45 s; new worker Ready after at most 86 s and healthy in the ALB after at most 122 s. Board incident: detected in 2 s, healed in 29.6 s, counted from when Kubernetes marked the node NotReady. TC-L-09 passes. Left: the ALB showed the old target healthy until it was removed (30 to 37 s), so the 20 s of TC-K-11 was not seen.
- [x] **T-063** (A+B, 1 h) [AWS] Resilience runs: delete one API pod mid-round, restart Redis, restart the board  
  Requirements: NFR-AV-01, NFR-AV-03, NFR-AV-04. Acceptance: TC-K-10 passes (no visible outage, new pod within 30 s); platform runs of TC-B-12 (board resubscribes within 1 s) and TC-U-16 (pages reconnect within 4 s) pass.
  Done 2026-12-21: TC-K-10: pod deleted mid-round, detected in 3.1 s, healed in 12.8 s, no 502. TC-B-12: after a Redis restart the board was connected again within 4 s of the first error, and within about 1 s of each failure. TC-U-16: page back 2.4 s after a board restart.

### M7 Security proofs  (owner A, day 4)

**Goal.** Three proofs plus supporting checks captured.  
**Exit criteria.** TC-S-01 to TC-S-10 pass or have a documented Learner Lab exception.  
**Watch.** R-01 Learner Lab profile is broader than the proof expects: say so and show the Terraform policy.

- [ ] **T-070** (A, 1.5 h) [AWS] The three on-camera proofs: S3 least privilege, NetworkPolicy isolates Redis, protected host buttons  
  Requirements: FR-S-01, FR-S-02, FR-S-03, FR-I-09, FR-K-10, FR-H-06, G5, R-01. Acceptance: TC-S-01, TC-S-02, TC-S-03 pass (or the Learner Lab exception is stated on camera); commands run exactly as in PRD 16.4; clips or screenshots saved. Evidence: E-12, E-13, E-14.
  Progress 2026-12-21: proof 1 (`AccessDenied` on list, saving works) and proof 2 (a foreign pod is refused by Redis, the API pod gets `True`) pass. Proof 3: `/board` 302 to `/admin`, `/host/start` 403 without a login and 403 with a wrong key; wrong passwords got 401 nine times, then 429 with `Retry-After` of about 15 minutes. That was later than the documented 5 because the limiter counted per path (D-072). Fixed by D-073 and checked again on AWS: 403 for the wrong key, 401 four times, 429 on the fifth failure, and 429 for a forged `X-Forwarded-For`. Left: recording all three on camera.
- [ ] **T-071** (A, 1 h) [AWS] Supporting security checks: secrets in Git, admin ports, container hardening, IMDSv2, public access block, data stored, dependency audit, XSS  
  Requirements: FR-S-04, FR-S-05, FR-S-06, FR-S-07, FR-S-08, FR-S-09, FR-S-10, NFR-SC-01, NFR-SC-02, NFR-SC-03, NFR-SC-04, NFR-SC-05, R-09. Acceptance: TC-S-04 to TC-S-10 pass or each exception is noted; the public surface is exactly ALB port 80 plus SSH and 6443 from one /32 (NFR-SC-05). Evidence: E-15, E-16.
  Progress 2026-12-21: TC-S-05 (22 and 6443 only from the two admin /32, 80 only from the ALB), TC-S-06 (`10001 False`, read-only root, drop ALL), TC-S-07 (401 without a token, asked from a pod), TC-S-08 (four flags true), TC-S-09 (only the documented keys; names and colours only) pass; TC-S-04 and TC-S-10 run locally.

### M8 Rehearsal, video, viva, demo day  (owner A+B, days 4-5)

**Goal.** Ten rehearsal rounds, a recorded demo video, both students ready for the viva and the live demo.  
**Exit criteria.** TC-L-04, TC-E-02 and TC-E-04 pass; video of about 7 minutes exists; viva crib written.  
**Watch.** R-04 venue network, R-11 players do not understand the game, R-12 bots mistaken for people, R-16 one student away.

- [ ] **T-080** (A+B, 2 h) [AWS] Rehearse with 2 to 4 real people; ten rounds; keep win counts in the Rehearsal log  
  Requirements: G1, G3, R-11. Acceptance: TC-L-04 (each side wins at least 3 of 10) and TC-E-02 (a first-time player scans and fires within 30 s) pass. Evidence: E-18.
- [ ] **T-081** (A+B, 2 h) [AWS] Video script, OBS layout, several takes with labeled bots (PRD H.5)  
  Progress 2026-12-21: a live round on AWS was recorded from three screens at once (phone, projector, admin console; `video/scripts/film.mjs`, Chrome DevTools screencast) with 12 labeled bots and one person: players won round 3, saved to S3. TC-E-04 not run.
  Requirements: FR-T-02, NFR-AV-06, R-12. Acceptance: TC-E-04 passes; one complete take exists before the live demo (fallback); caption "BOT" on screen whenever bots run; no key, host key or `.pem` visible.
- [ ] **T-082** (B, 1 h) Edit the video to about 7 minutes with captions that say when bots run  
  Progress 2026-12-21: edited in Remotion (`video/`, render with `npx remotion render TapStormDemo`) to `video/out/tap-storm-demo.mp4` (local file, kept out of Git), about 3 min 54 s: 11 sections with title cards, real terminal output (terraform apply, kubectl, the three security proofs, verify.sh), the recorded round with cursor clicks and zooms, the finale chart from `evidence/T-061-finale3.log`, CloudWatch graphs; a BOTS RUNNING badge whenever bots play. Shorter than the 7 minutes planned and has no narration yet.
  Progress 2026-12-21 (later): extended to 7 min 19 s and 13 sections (block diagram, the life of one tap, tuning results, time to detect and recover, cost and limits added); voice-over from `video/narration.json` with a synthetic neural voice (`edge-tts`, not a human recording), word-by-word subtitles, and an original music score; `video/scripts/build_audio.py` fits scene lengths to the voice. Left: both students watch it end to end; replace the voice with a recording of one of them if the course expects a human voice.
  Requirements: FR-T-02, NFR-AV-06. Acceptance: exported and watched once end to end; scenes follow PRD H.5. Evidence: E-20.
- [ ] **T-083** (A+B, 1 h) Viva crib `docs/viva.md`: answers to PRD 20.4 Q1 to Q16 with measured numbers; mock viva both ways  
  Requirements: PRD 20.4 and Appendix H (viva readiness), NFR-AV-05, R-16. Acceptance: each student answers all 16 questions in about 30 seconds each; no number tagged [M] is presented as measured; the single control plane, HTTP only, one Redis and the node-wide role are named as conscious shortcuts (PRD 3.4).
  Progress 2026-12-15: `docs/viva.md` drafted for all 16 questions with evidence ids and honest tags ([U] unit-tested against fakes, [D], [M]); shortcuts, changes from the PRD and a blank numbers table included; independent review fixed (no overstated isolation claims, no rehearsal claimed as done). Left open: fill the numbers after T-051, T-060 and T-061, and the mock vivas with both students.
- [ ] **T-084** (A+B, 1 h) [AWS] Demo-day readiness (PRD H.7): stack applied the day before, rehearsal on the venue network, hotspot, ASG pinned, finale commands in a text file, fallback video on the laptop  
  Requirements: NFR-AV-06, R-04, R-05, R-08. Acceptance: every H.7 item ticked; `curl -N $ALB/events` shows steady chunks on the venue network (not bursts); host key typed on the host laptop only. Skill: `/demo-day`.

### M9 Report, evidence, teardown  (owner A+B, day 5)

**Goal.** Deliverables complete; stack destroyed and rebuilt once.  
**Exit criteria.** TC-E-05, TC-E-06 and TC-I-09 pass; evidence checklist (PRD Appendix H) is complete.  
**Watch.** R-08 forgotten stack, R-09 key or state pushed to Git.

- [ ] **T-090** (A+B, 1.5 h) Collect all evidence items and generate the results graph from S3  
  Requirements: FR-R-05, NFR-PF-04. Acceptance: TC-E-06 passes (figure matches the saved JSON); every item of the tracker below is have or not-applicable with a reason. Evidence: E-01 to E-21 reviewed; E-11, E-17.
- [ ] **T-091** (A+B, 2 h) Write the report from the outline in PRD Appendix H.6  
  Progress 2026-12-21: `docs/report/report.html` and `Tap-Storm-Report.pdf` (25 pages) written from Measurements and saved files, with diagrams, charts (`make_figures.py`), screenshots and CloudWatch graphs from a rebuilt stack (42 resources in 180 s; a round with one person and 10 bots, players won, saved to S3, season updated). Left: both students read it and can explain every section.
  Progress 2026-12-21 (later): rewritten in plain language with new sections (why the cloud falls behind at first, the life of one tap, glossary); GIKI title page with registration numbers and the course and lab instructors; Aptos font; every section starts on a new page; page numbers bottom right; contents entries link to their sections and the PDF has bookmarks; 33 pages. Left: both students read it; the cover's submission date (20 December) is a day before the rebuilt-stack run it reports (21 December).
  Requirements: PRD H.6, NFR-AV-05, NFR-CO-01, G1, G2, G3, G4, G5, G6, G7. Acceptance: both students can explain every section; every number in sections 6 to 9 comes from Measurements or a saved file; limitations (PRD 3.4 and 20.3) are listed honestly.
- [ ] **T-092** (A, 1 h) [AWS] Destroy and rebuild from the written steps only, then final destroy and empty-list checks  
  Requirements: FR-I-12, NFR-CO-03, NFR-CO-04, G6, G7, R-08. Acceptance: TC-E-05 (rebuild in under 25 minutes using only the runbook) and TC-I-09 (both lists print `[]`) pass; total cost written to Measurements. Evidence: E-19, E-21.
  Progress 2026-12-21: final destroy done after a last check (API 1.3, board 1.3.6, 288 of 288 taps through the ALB): 42 destroyed, every empty-list check returns `[]`, Terraform state empty. Results and season saved first. Not done: the timed rebuild from the runbook (TC-E-05) and the total cost from the Billing page.
- [ ] **T-093** (A+B, 0.5 h) Hand-in package and final hygiene (PRD H.1 and H.8)  
  Requirements: FR-S-04, NFR-SC-03, R-09. Acceptance: repository, video, report and evidence pack are in place; `git ls-files` shows no `.pem`, state, tfvars, kubeconfig or key; any key ever shown on screen is rotated or deleted; the repo's visibility matches the answer to Q-06.

## Stretch backlog (COULD, not scheduled)

Not tasks. Start one only when a human asks, after M9 is safe. Drop order under time pressure is PRD 19.9.

- S-01 GitHub Actions CI running ruff, pytest, terraform fmt and validate, kubernetes-validate and the secret scan, with no secrets (PRD 2.5).
- S-02 Playwright UI tests replacing the manual TC-U checklist (D-031; first thing dropped in 19.9).
- S-03 Practice taps on P2 in the lobby (PRD 11.5; FR-P-08 keeps the button disabled until then).
- S-04 Terraform variables `worker_min`, `worker_max`, `asg_target_cpu` (PRD 13.2).
- S-05 Remote Terraform state (PRD 13.7).
- S-06 Pre-baked AMI if `get.k3s.io` is unreachable (assumption A-04).
- S-07 Egress NetworkPolicy blocking 169.254.169.254 for API pods (threat T12).

## Contingency: what to drop, in order (PRD 19.9)

1. Playwright UI tests (use the manual checklist). 2. `results_graph.py` and the report graph (FR-R-05, Could). 3. Reduced motion and keyboard shortcuts on the board (FR-B-14, FR-B-16). 4. Sparkline (FR-B-10). 5. Machine self-healing test T-062 (argue it in the viva). 6. Rebuild from scratch T-092 (TC-E-05). If M2 takes more than twice its estimate, start dropping at once. **Never dropped:** security proofs, the finale, labeled bots, destroy and empty-list checks.

## Open questions and PRD conflicts

Defaults apply until a human answers; Claude records the assumption and does not stop for these.

| ID | Question | Default used | Settled in |
|---|---|---|---|
| Q-01 | AWS account type and region | Personal account; region `us-east-1` (D-049, replaced the `ap-south-1` default) | T-003 |
| Q-02 | Docker Hub or GHCR | Docker Hub, public | T-003 |
| Q-03 | Deadline, report format, video length | 3-day plan, 7 minute video | T-003 |
| Q-04 | Course container unit tool | Not required; k3s justified in D-003 | T-003 |
| Q-05 | Display name (Tap Storm, Hydra, Crowd vs Cloud); the GitHub repo is already called Hydra | `GAME_TITLE=Tap Storm` | T-003 |
| Q-06 | Public repository required for grading | Was private until grading; now public, D-048 | T-003 |
| C-1 | PRD conflict: phones poll `/lite` every 2 s (FR-P-05, J1, 8.5, 9.5) or every 1 s (D-007, Appendix C.3, old AGENTS.md) | 2 s, recorded as D-042 | T-003 |
| C-2 | The kit's permission rules are written for the Bash tool; this machine also has a PowerShell tool, so `.claude/settings.json` carries mirrored PowerShell rules [D: not yet exercised] | Mirrored rules kept; test one blocked command | T-001 |
| C-3 | Local Python is 3.14; the pinned stack (D-032) targets 3.12 | Build the venv with Python 3.12 | T-002 |

## Measurements

Fill in during M2, M5, M6, M7. Leave blank until measured.

| When | What | Value | How measured | Task |
|---|---|---|---|---|
| 2026-12-16 | Terraform plan resource count (expect 27 before D-060, 33 after, 41 with D-062; 31 with an existing profile) | 27 to add, 0 change, 0 destroy | `terraform plan`, us-east-1, not applied | T-024 |
|  | Time from `apply` to second node Ready |  |  | T-024 |
|  | Cost rate with 1 worker ($/h, expect about 0.10 for `t3.small`, D-053) |  |  | T-024 |
| 2026-12-21 | `/api/health` p99 while threads are busy (ms, target under 50) | 181 (median 41) | 200 calls inside an API pod during a round with 5 bots | T-051 |
| 2026-12-21 | Normal tap on an idle pod (ms, target 50 to 80) | 99 (p95) | server-side tap p95 (field `p95` of `/lite`) with 1 bot at 2/s | T-051 |
|  | End-to-end dot delay (s, target under 1.5) |  |  | T-051 |
|  | Board CPU with 100 SSE clients (m, target under 300) |  |  | T-051 |
| 2026-12-16 | Time from start to first HPA scale-up (s) | about 48 from Start (3 into BATTLE) | `kubectl describe hpa` events and 5 s `/lite` samples, 2 phones, round 1 | T-051 |
|  | Time from start to a new ready pod (s, target 25 to 60) |  |  | T-051 |
|  | Peak pods in Run A |  |  | T-060 |
| 2026-12-16 | Peak API pods with 12 bots at 8/s (round 2, not Run A) | 10 (HPA max), no Pending, 2 nodes; players won about 20 s into battle | 5 s `/lite` and pod samples | T-050 |
| 2026-12-16 | Peak API pods, first phone round (not Run A) | 6; peak p95 826 ms; cloud won | board totals and HPA events, 2 phones | T-050 |
|  | p95 at 60 s in Run A (ms) |  |  | T-060 |
| 2026-12-21 | Recheck after D-069 to D-071 (5 admin bots, every round from 2 pods) | cloud 3 of 3 without power-ups (longest breach 30, 33, 29 s); players 4 of 4 with them; 0 of 10,978 taps failed | admin console, rounds 2 to 8 | T-060 |
| 2026-12-20 | Run B: players won of 4 runs | 3 of 4 | 5 admin bots at 8/s with one power-up each | T-060 |
| 2026-12-20 | Final WORK_MS / HEAVY_MULT / THRESHOLD_MS / BREACH_SECONDS | 50 / 5 / 500 / 40 | 7 fair rounds on AWS, 5 admin bots at 8/s | T-060 |
| 2026-12-21 | Pending pods seen in the finale | 8 | 100 bots, HPA max 20, D-069 in place | T-061 |
| 2026-12-21 | Time until new worker Ready (s, expect 300 to 360) | about 400 from the first load; about 47 from launch | ASG activity and node age | T-061 |
| 2026-12-21 | Time until scale-in of the worker (min) | 18 and 19 | ASG activity after the load ended | T-061 |
| 2026-12-21 | Bot-side errors in the 10 minute finale (target 0) | 103 of 39,043 (run 3); 744 of 30,955 (run 2, before D-070) | bots.py totals; Traefik counters | T-061 |
| 2026-12-21 | ALB marks a stopped worker unhealthy after (s, expect about 20) | not seen; target removed after 30 to 37 | target health every 7 s | T-062 |
| 2026-12-21 | Time for ASG to replace a terminated worker (s) | at most 86 to Ready, at most 122 to healthy in the ALB | node list and target health every 7 s | T-062 |
| 2026-12-21 | Pod replaced after deletion (s, target under 30) | 12.8 | board incident, 50 bots, mid-round | T-063 |
|  | Rehearsal: rounds won by players / cloud (of 10) |  |  | T-080 |
|  | Rebuild from scratch (min, target under 25) |  |  | T-092 |
|  | Total AWS cost for the project ($, target under 15 per day) |  |  | T-092 |

## Rehearsal log (TC-L-04, evidence E-18)

| # | Date | Humans | Bots | Winner | Peak p95 (ms) | Notes |
|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |
| 6 |  |  |  |  |  |  |
| 7 |  |  |  |  |  |  |
| 8 |  |  |  |  |  |  |
| 9 |  |  |  |  |  |  |
| 10 |  |  |  |  |  |  |

## Evidence tracker (PRD Appendix H.4)

Name each file with its id. Status: have, missing, or n/a with a reason.

| ID | Evidence | Produced in | Status |
|---|---|---|---|
| E-01 | Terraform plan summary (33 to add with D-060) | T-024 |  |
| E-02 | Terraform outputs | T-023 |  |
| E-03 | Nodes ready (`kubectl get nodes -o wide`) | T-041 || have: `evidence/E-03-nodes.txt`, `evidence/final-2026-12-21/E-03-nodes.txt` |
| E-04 | Pods spread over nodes | T-041 || have: `evidence/final-2026-12-21/E-04-pods.txt` |
| E-05 | Budget alarm | T-002 |  |
| E-06 | ALB target health | T-041 |  |
| E-07 | Board screenshots: lobby, battle, Pending pods, over | T-050, T-060 |  |
| E-08 | HPA decisions (`describe hpa`) | T-060 || have: `evidence/E-08-hpa-round1.txt`, `evidence/final-2026-12-21/E-08-hpa.txt` |
| E-09 | ASG activity: new machine | T-061 || have: `evidence/final-2026-12-21/E-09-asg-activity.json` (finale scale-outs and scale-ins) |
| E-10 | CloudWatch alarm for the target-tracking policy | T-061 || partly: `E-10-alarm-history.json` has the project's `asg-scaled-out` alarm; the TargetTracking alarm screenshot is missing |
| E-11 | Saved round JSON and graph | T-060, T-090 || have: `evidence/final-2026-12-21/s3/` (6 rounds, season) and `E-11-round-38-graph.png` |
| E-12 | Security proof 1: S3 least privilege | T-070 |  |
| E-13 | Security proof 2: NetworkPolicy | T-070 |  |
| E-14 | Security proof 3: host key 403 | T-070 |  |
| E-15 | Security group rules | T-071 || have: `evidence/final-2026-12-21/E-15-security-groups.json` (holds the admin /32s: redact before sharing) |
| E-16 | IAM policy as code | T-071 |  |
| E-17 | Test run (`pytest -q`, `verify.sh`) | T-051, T-090 |  |
| E-18 | Rehearsal table | T-080 |  |
| E-19 | Destroy output and empty lists | T-092 || have: `evidence/final-2026-12-21/E-19-destroy.log` (42 destroyed) and `E-19-empty-lists.txt` (all empty) |
| E-20 | Demo video file | T-082 | have: `video/out/tap-storm-demo.mp4` (local file, kept out of Git), 7 min 19 s with voice-over (synthetic voice), subtitles and music |
| E-21 | Cost evidence (Billing page after a day) | T-092 |  |

## Handover notes

Write here when stopping mid-task: what was tried, the exact error, the best hypothesis, files touched, what to do next.

```
SECURITY (2026-12-20): GitHub was compromised between 2026-12-16 and 2026-12-17: both branches were force-pushed with the owner's account. Commit 2eb3daf (old main) and branch claude/gracious-wozniak-mqbr94 (37cf4e7) hold a backdoor: services/api/utils/*.py fetches code from an Ethereum transaction and runs it with node. On 2026-12-20, at the human's request, main was repaired without a force push: a merge with the "ours" strategy (e840d5f) that takes no content from 2eb3daf. main is safe to clone; never check out 2eb3daf or the claude/gracious-wozniak-mqbr94 branch. Still for the owner: revoke GitHub tokens, SSH keys and sessions, turn on 2FA, delete that branch, and check the other repositories of the account, which show the same force pushes since 2026-11-18.

Infra review notes for the human (2026-12-15), not yet acted on:
- Windows key file: file_permission 0400 does nothing on NTFS; run icacls on the .pem before ssh (put in T-042 runbook). A locked file can make a re-apply or destroy fail; delete it by hand then.
- EC2 vCPU quota: the finale needs 1 server + 3 workers = 8 vCPU; new accounts often allow 5. Check Service Quotas (L-1216C47A) in T-002/T-024.
- The k3s join token is in user-data and pods can read it (hop limit 2). Known risk T12 / S-07; say so in docs/viva.md (T-083).
- Run `terraform providers lock -platform=windows_amd64 -platform=linux_amd64` so both operators can init.
- t3 default unlimited CPU credits may add small charges and hide throttling during tuning; decide before T-060.
- Use `terraform output -raw kubeconfig_windows` (plain output escapes quotes).

Dependency audit (2026-12-15, T-043, needs a human decision):
- A full-resolve `pip-audit` found 6 advisories in the transitive `starlette 0.41.3` (via `fastapi==0.115.6`). The human chose to bump; D-047 pins `fastapi==0.168.1` and `starlette==1.10.0`; the audit is now clean and all tests pass. Images rebuilt and tested locally on 2026-12-16; size measure still open (T-013, T-038).
Bug-fix pass (2026-12-16, branch claude/bug-free-prototype, merged to main with T-044 on 2026-12-16):
- Fixed and recorded: TC-A-01 failed 7 of 7 runs (GIL held by burn_cpu, D-051); phones left the game on an empty player list (D-052); board defaults said t3.medium and $0.14 (D-053); Start restarted a live round (D-054); the board never exited on SIGTERM while a projector was connected (D-055); ghost "?" rows after Reset players; repeated error log lines; tracebacks from the catch-all handler; phone power-up stuck after a 5xx.
- Still [D] until the live stack: health latency on the 500m pod (T-051), reconnect time on the pod (T-063).
- The browser checks were run with Playwright scripts kept outside the repo (S-02 is still the backlog item for committed UI tests).
Local timing tests (2026-12-20): TC-A-01 (health under 50 ms with 40 busy threads) and TC-A-04 pass when only the API tests run, but fail in some full-suite runs on this laptop while an animated wallpaper (Lively) and other apps use the CPU; failed attempts measured 52 to 250 ms. The tests now take a warm-up pass and the best of 3 (TC-A-01) or 5 (TC-A-04) attempts, with the limits unchanged. Two attempts made; stopped per AGENTS.md. Close Lively before running verify.sh; the limit that counts is measured on the pod in T-051.

```

## Changes to this plan

Add or reorder tasks only with a line here and, if the scope changes, a decision record. Do not delete tasks; mark them `[~] skipped: reason`.

- 2026-12-15: expanded from the kit's 36 tasks and 44 task-hours to 43 tasks. Added T-039 (UI and accessibility pass), T-043 (pre-deploy gate), T-063 (resilience runs), T-071 (supporting security checks, split from T-070), T-083 (viva crib), T-084 (demo-day readiness), T-093 (hand-in package). Reason: the kit's plan left 4 FR, 35 NFR, 8 TC, 5 goals, 18 risks and 21 evidence items uncited. Existing task ids, owners and order are unchanged. Hours: T-070 cut from 2.5 to 1.5 because T-071 takes the rest.
- 2026-12-16: no tasks added or reordered. Bug-fix pass on a separate branch; status lines and Handover updated; decisions D-051 to D-055 written.
- 2026-12-16: added T-044 (admin login and console, admin controls, game layer), asked for by the humans after M3; placed at the end of M3 because it changes the board and both pages. Scope change recorded in D-056 to D-058. Built on branch `claude/gracious-wozniak-mqbr94` (from `claude/bug-free-prototype`); merged to `main` on 2026-12-16 when the humans asked.
- 2026-12-16: added T-045 (season Lambda, D-060) after the humans chose idea 1 of `docs/course-alignment.md`; placed after T-044.
- 2026-12-20: added T-046 (dashboard and alerts, D-062), T-047 (incident timeline, D-063) and T-048 (flash-sale simulator, D-064), built in parallel while the stack waited (`docs/ideas-plan.md`); placed after T-045.
- 2026-12-20: added T-049 (admin bots, instant taps, 15 s + 60 s rounds), asked for by the human; placed after T-048. `tools/tune_run.py` added for T-060.
- 2026-12-21: no tasks added. Finale and recovery runs on AWS; D-069 to D-071 written and deployed (API 1.3, board and bots 1.3.4).
