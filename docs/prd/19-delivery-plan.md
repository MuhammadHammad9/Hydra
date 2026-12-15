# 19. Delivery plan

This chapter turns the design into a build order that two students and Claude Code can follow. Every task has an owner, an effort, the requirements it satisfies and acceptance checks that can be run. `plan.md` in the kit is generated from the same table, so the checkboxes there and the tasks here are identical.

## 19.1 Principles

1. **Vertical slices first.** The first goal is a thin path that works end to end (join, tap, burn CPU, show on board) before any polish. Each milestone ends with something that can be demonstrated.
2. **Lowest risk last is wrong; highest risk early.** Terraform and the first deploy are the risks that can stall everyone, so they start on day 1 in parallel with the application code (M2 beside M1 and M3).
3. **Local before cloud.** The whole game must play in Docker Compose (M3) before it is deployed. A bug that can be found on a laptop must not be found on AWS, where each cycle costs minutes and money.
4. **One variable at a time when tuning.** Balance changes in M6 are made and recorded one constant at a time.
5. **Evidence while working.** Screenshots and numbers are collected at the milestone where they are produced, not on the last day.
6. **Cut, do not rush.** Section 19.9 lists what is dropped first when time runs out. Security proofs and the finale are never dropped.

## 19.2 Milestones

| ID | Milestone | Owner | Goal | Exit criteria |
|---|---|---|---|---|
| M0 | Repository and tooling | A+B | Empty but runnable repo; tools installed; accounts ready | `ruff` and `pytest` run on an empty project; `aws sts get-caller-identity` works; budget alarm exists; Q-01 to Q-06 answered |
| M1 | API service | B | `storm-api` passes all TC-A tests locally | TC-A-01 to TC-A-15 pass against fakeredis; image builds for linux/amd64 and runs as uid 10001 |
| M2 | Terraform base | A | Whole AWS stack builds and destroys cleanly | TC-I-01 to TC-I-10 pass; `kubectl get nodes` shows server and one worker Ready; destroy leaves nothing |
| M3 | Board, pages, bots, local compose | B | A full round plays locally with bots and a phone | TC-B-01 to TC-B-15, TC-U-01 to TC-U-20 (local), TC-T-01 to TC-T-04 and TC-E-01 pass |
| M4 | Manifests and first deploy | A (+B pushes images) | App runs in the cluster behind the ALB | TC-K-01 to TC-K-04 and TC-K-09 pass; ALB targets healthy; `curl $ALB/api/health` returns JSON |
| M5 | First game on AWS | A+B | A real round with real phones on AWS; baseline numbers recorded | TC-E-03 and TC-K-08 pass; baseline p95 and pod counts written to plan.md |
| M6 | Tuning and the two-loop finale | A+B | The game is close; both loops demonstrated and timed | TC-L-01 to TC-L-03, TC-L-05 to TC-L-10 and TC-K-05 to TC-K-07 pass; timings recorded |
| M7 | Security proofs | A | Three proofs plus supporting checks captured | TC-S-01 to TC-S-10 pass or have a documented Learner Lab exception |
| M8 | Rehearsal and video | A+B | Ten rehearsal rounds and a recorded demo video | TC-L-04, TC-E-02 and TC-E-04 pass; video of about 7 minutes exists |
| M9 | Report, evidence and teardown | A+B | Deliverables complete; stack destroyed and rebuilt once | TC-E-05, TC-E-06 and TC-I-09 pass; evidence checklist (Appendix H) is complete |

## 19.3 Schedule

The schedule assumes two people working in parallel with Claude Code writing most of the code and the humans reviewing, running commands and deciding. If Claude Code is not used, the application tasks (M1, M3) take about twice as long.

![Figure 19.1: Delivery timeline](img/fig_gantt.svg)

Effort in the task table below sums to 44.0 task-hours. Shared tasks count for both students, so Student A has 33.0 hours and Student B has 29.5 hours of listed work. The timeline stretches this to about 34 elapsed hours per student to allow for waiting (Terraform, image pulls, ASG warm-up), review and rework. **[M]** These estimates are not measured; the first real figure arrives at the end of M2. If M2 takes more than twice its estimate, drop optional items per section 19.9 immediately.

## 19.4 Task catalogue

Task ids are stable and are referenced by `plan.md`, commits and pull requests. "h" is the estimated working hours for the owner; for `A+B` tasks both students work on it together. Acceptance checks refer to the test cases of chapter 18.

| ID | M | Task | Owner | h | Requirements | Acceptance |
|---|---|---|---|---|---|---|
| T-001 | M0 | Start the repository from the kit: `git init`, enable the hook (`git config core.hooksPath .githooks`), add `.editorconfig`, confirm `.gitignore` and `pyproject.toml` (ruff line length 100, `docs` excluded, pytest), first commit | A+B | 0.5 | FR-S-04, NFR-MT-04 | `git status` shows no ignored files; `ruff check .` passes; `bash scripts/verify.sh` runs (checks without inputs are skipped) |
| T-002 | M0 | Install and verify tools (Git, Docker with buildx, Terraform, AWS CLI v2, kubectl, Python, OBS); verify AWS identity; create the budget alarm | A+B | 1 | NFR-CO-02 | Version commands succeed; `aws sts get-caller-identity` prints the account; budget exists |
| T-003 | M0 | Answer open questions Q-01 to Q-06 and record each in `decision.md` | A+B | 0.5 | Section 3.6 | `decision.md` has D-001, D-002 settled or explicitly defaulted |
| T-010 | M1 | API: settings object, ASGI latency middleware, body limit, `GET /api/health`, `POST /api/join` | B | 1 | FR-A-01 to FR-A-03, FR-A-10, FR-A-12, FR-A-14 | TC-A-01, TC-A-02, TC-A-03, TC-A-14 pass |
| T-011 | M1 | API: `POST /api/fire` with `burn_cpu`, rate limit, one-pipeline score and publish, colour cache | B | 1.5 | FR-A-04 to FR-A-08, FR-A-11, FR-A-13, FR-G-07 | TC-A-04 to TC-A-08, TC-A-11 to TC-A-13 pass |
| T-012 | M1 | API: `POST /api/power` with round id and NX key | B | 0.5 | FR-A-09, FR-G-08 | TC-A-09, TC-A-10, TC-A-15 pass |
| T-013 | M1 | API: `requirements.txt` (pinned), Dockerfile (python:3.12-slim, uid 10001), local amd64 build | B | 1 | FR-K-12, D-024 | Image under 200 MB; `docker run` as uid 10001; `/api/health` answers |
| T-020 | M2 | Terraform: provider, variables with validation, lookups (zones, AMI), VPC, subnets, route table | A | 1 | FR-I-02 | `terraform validate` passes; plan shows network resources only |
| T-021 | M2 | Terraform: security groups, key pair and sensitive file, S3 bucket and public access block, gated IAM role and profile | A | 1 | FR-I-03, FR-I-08, FR-I-09, FR-I-11, FR-S-05, FR-S-06 | TC-I-03, TC-I-07 pass after apply |
| T-022 | M2 | Terraform: k3s token, server instance with user data, ALB, target group, server attachment, listener | A | 1 | FR-I-04, FR-I-07 | Server Ready; `curl` to the ALB returns 503 (no healthy target yet) |
| T-023 | M2 | Terraform: launch template, Auto Scaling Group, target-tracking policy, outputs | A | 1 | FR-I-05, FR-I-06, FR-I-10 | TC-I-05, TC-I-08 pass; one `agent-i-...` node Ready |
| T-024 | M2 | Run the full cycle once: plan (27 resources), apply, connect kubectl, destroy, empty-list checks | A | 1 | FR-I-01, FR-I-12 | TC-I-01, TC-I-09 pass |
| T-030 | M3 | Board: settings, state structures, `percentile`, rules engine with injectable clock | B | 1 | FR-G-01 to FR-G-06, FR-G-12 | TC-B-01 to TC-B-05 pass |
| T-031 | M3 | Board: background tasks, snapshot builder, SSE endpoint with bounded queues, `/lite`, `/info`, `/qr.svg`, `/healthz` | B | 1.5 | FR-B-12, FR-B-04, NFR-PF-03, NFR-PF-05 | TC-B-08 to TC-B-11, TC-B-14, TC-B-15 pass |
| T-032 | M3 | Board: Kubernetes reader (pods, HPA, nodes) with `K8S_MODE=off` fallback; degraded banners | B | 0.5 | FR-B-05, FR-B-13, FR-B-08 | TC-B-12 passes |
| T-033 | M3 | Board: host endpoints (start, reset, reset-players, save to S3), leaderboard freeze | B | 0.5 | FR-H-01 to FR-H-07, FR-G-09, FR-G-10, FR-R-01 to FR-R-04 | TC-B-06, TC-B-07, TC-B-13 pass |
| T-034 | M3 | Phone page: P1 to P5, fire loop, power-up, offline handling, wake lock | B | 1 | FR-P-01 to FR-P-14 | TC-U-01 to TC-U-10 pass on emulated phone |
| T-035 | M3 | Projector page: layout, pod boxes, dots, leaderboard, sparkline, host bar, reduced motion | A | 1.5 | FR-B-01 to FR-B-16, FR-H-05 | TC-U-11 to TC-U-19 pass |
| T-036 | M3 | Bot tool and results graph script | A | 0.5 | FR-T-01 to FR-T-08, FR-R-05 | TC-T-01 to TC-T-04 pass; TC-E-06 later |
| T-037 | M3 | `docker-compose.yml`, `dev/nginx.conf`; play a full local round with 6 bots and one phone | B | 1 | Section 10.8 | TC-E-01 passes |
| T-038 | M3 | Board Dockerfile, pinned requirements; amd64 build | B | 0.5 | D-024, D-032 | Image under 250 MB; runs as uid 10001 |
| T-040 | M4 | Write manifests 00 to 60 including RBAC, ClusterRole for nodes, probes, security contexts; validate with `kubernetes-validate` | A | 2 | FR-K-01 to FR-K-13 | All objects valid against 1.31; no placeholder logic errors |
| T-041 | M4 | Push images (Student B), fill placeholders, create the Secret, deploy, check every layer with the curl sequence | A+B | 2 | FR-K-14, FR-A-14 | TC-K-01 to TC-K-04, TC-K-09 pass; ALB targets healthy |
| T-042 | M4 | Write the operator checklists (start, demo, end) and the ASG pin and finale commands as scripts or README sections | A | 1 | Section 17.3, 13.5 | A second person can follow them without help |
| T-050 | M5 | Play the first real round on AWS with phones; fix wiring problems found | A+B | 2 | FR-G-01 to FR-G-04 | TC-E-03 passes |
| T-051 | M5 | Record baseline numbers: time to first scale-up, peak pods, p95 at 60 s, ALB and SSE behaviour; RBAC proofs | A+B | 1 | NFR-PF-04, NFR-PF-08 | TC-K-08 passes; numbers in plan.md |
| T-060 | M6 | Pin the ASG to 1; Run A and Run B; tune one knob at a time until the stopping rule of section 15.3 is met | A+B | 2.5 | FR-G-03, FR-G-04, FR-K-05 | TC-L-01 to TC-L-03, TC-L-05, TC-K-05 to TC-K-07 pass; final constants recorded |
| T-061 | M6 | Finale: raise ASG max and HPA max, 100 bots, record Pending pods, the new machine and scale-in times | A+B | 1.5 | FR-B-07, FR-B-08, FR-K-14 | TC-L-06 to TC-L-08, TC-L-10 pass; timings recorded |
| T-062 | M6 | Machine self-healing test: terminate one worker, time the replacement | A | 1 | FR-I-05 | TC-L-09 passes |
| T-070 | M7 | Run the three security proofs and the supporting checks; capture screenshots | A | 2.5 | FR-S-01 to FR-S-10 | TC-S-01 to TC-S-10 pass or exception noted |
| T-080 | M8 | Rehearse with 2 to 4 real people; ten rounds; keep win counts | A+B | 2 | G3 | TC-L-04, TC-E-02 pass |
| T-081 | M8 | Video script, OBS layout, recording of several takes with labeled bots | A+B | 2 | Appendix H | TC-E-04 passes; one complete take exists |
| T-082 | M8 | Edit the video (about 7 minutes), add captions that say when bots run | B | 1 | FR-T-02 | Video exported and watched once end to end |
| T-090 | M9 | Collect evidence screenshots and generate the results graph from S3 | A+B | 1.5 | Appendix H, FR-R-05 | TC-E-06 passes; checklist complete |
| T-091 | M9 | Write the report from the outline in Appendix H | A+B | 2 | Appendix H | Both students can explain every section |
| T-092 | M9 | Destroy and rebuild from the written steps only, then final destroy and empty-list checks | A | 1 | G6, FR-I-12 | TC-E-05 and TC-I-09 pass |

## 19.5 Dependencies

| Task or milestone | Must wait for | Reason |
|---|---|---|
| M1 | M0 | Repository and tools |
| M2 | M0 | Needs AWS identity and tools |
| M3 | M1 | The board and bots use the API contract; the page needs real endpoints |
| T-040 | M2 (server up) and the Chapter 14 design | Manifests are validated offline, so they can start earlier than the cluster |
| T-041 | M3 images and T-040 | Needs images and manifests |
| M5 | M4 | First game needs the deployed app |
| M6 | M5 | Tuning needs a baseline |
| M7 | M5 | Proofs need the stack; they can run while M6 waits for people |
| M8 | M6 | Rehearsal uses tuned constants |
| M9 | M8 | Report uses final numbers; evidence collection starts at M5 |

Parallel pairs: M1 with M2 (different students); M3 with T-040 and T-042; M7 with the waiting time in M6.

## 19.6 Work split

| Student | Main ownership | Secondary |
|---|---|---|
| A, the cloud operator | Terraform, AWS, k3s, manifests, security proofs, the projector page and bot tool during the M3 overlap, ASG finale | Reviews API and board code |
| B, the software developer | API, board, phone page, tests, images, video editing | Pushes images, helps on the first deploy |

Both students must be able to explain every part. The review rule is: the person who did not write or generate a part reads it before the milestone is closed.

## 19.7 How Claude Code is used

![Figure 19.2: Working loop for Claude Code](img/fig_dev_flow.svg)

Rules for each session:

1. **One task per session.** Start with the prompt "Do the next unchecked task in `plan.md`". Do not give Claude Code the whole project.
2. **Read order.** `CLAUDE.md` (which imports `AGENTS.md`), then the task, then only the PRD chapters named in the task or in `docs/prd/`. Do not paste the whole PDF into the context.
3. **Permission model.** Claude Code may edit files, run tests and linters, run `terraform validate`, `terraform plan`, `kubectl` read commands against the cluster only after the operator has approved. It must not run `terraform apply`, `terraform destroy`, any `aws` write command or `git push` without an explicit yes in chat. See `.claude/settings.json` in Appendix G.
4. **Skills and subagents.** The kit provides skills for repeated work (build the API, build the board, Terraform, deploy, tune, prove security, record a decision) and subagents for independent review (code reviewer, infrastructure checker, test writer). A reviewer subagent is invoked at the end of each milestone.
5. **Memory is the files.** At the end of a task Claude Code ticks `plan.md`, appends measurements and writes any new decision to `decision.md` with the next free D-number. A new session continues from those files only.
6. **Stop conditions.** Claude Code stops and asks when a requirement conflicts with another, when a command needs credentials, or when a test fails twice for the same reason.

## 19.8 Quality gates

| Gate | Checks | When |
|---|---|---|
| Commit | `ruff check`, `ruff format --check`, `pytest -q`, secret scan | Every commit |
| Milestone | Tests listed in the milestone exit criteria; `plan.md` updated; reviewer subagent has no blocking findings | End of M1 to M9 |
| Before apply | `terraform fmt -check`, `terraform validate`, `terraform plan` read by a human; budget alarm exists | Every apply |
| Before deploy | `kubernetes-validate --strict`, no placeholders, images exist for linux/amd64 | Every deploy |
| Before demo | Smoke round, fallback video recorded, empty-list checks planned | Day of demo |

Definition of done for a task is in section 18.9.

## 19.9 Contingency: what to drop, in order

| Order | Item dropped | Effect | Requirement affected |
|---|---|---|---|
| 1 | Playwright UI tests (use the manual checklist) | Slower UI regression checks | none (TC-U become manual) |
| 2 | `results_graph.py` and the graph in the report | Report shows a table instead | FR-R-05 (Could) |
| 3 | Reduced-motion and keyboard shortcuts on the board | Accessibility polish only | FR-B-14, FR-B-16 |
| 4 | Sparkline on the board | The p95 number remains | FR-B-10 (Should) |
| 5 | Machine self-healing test (T-062) | One viva answer is argued instead of shown | TC-L-09 |
| 6 | Rebuild from scratch (T-092) | Rebuild repeatability not shown | TC-E-05 |
| Never | Security proofs, the two-loop finale, labeled bots, destroy and empty-list checks | | |

## 19.10 Day-by-day plan

| Day | Student A | Student B | End-of-day check |
|---|---|---|---|
| 1 | M0, then M2 up to the first successful apply and destroy | M0, then M1 complete | TC-A-* green; `kubectl get nodes` shows two nodes; destroyed |
| 2 | M2 finish; T-040, T-042; T-035, T-036 | M3 board, phone page, compose | A full local round with bots; manifests validate |
| 3 | M4 deploy with B; M5 first real round | M4 images; M5 | A real game on AWS; baseline numbers written |
| 4 | M6, M7, M8 start | M6, M8 start | Tuned constants; proofs captured; rehearsal started |
| 5 (buffer) | M8, M9, final destroy | M8 video, M9 report | Video, report, evidence; empty-list checks |
