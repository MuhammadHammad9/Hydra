# 2. Users, personas and journeys

## 2.1 Actors

| Actor | Who | Device and channel | Goal | Permissions |
|---|---|---|---|---|
| Player | A classmate or remote friend | Phone browser, `/play`, mobile data or Wi-Fi | Win by keeping the cloud slow | Join once, fire, use one power-up per round |
| Bot | A script run by Student B | `tools/bots.py`, same public API | Fill empty seats; create the finale overload | Same as a player; always labeled `BOT-<tag>-NN` |
| Host | Student A or B presenting | Laptop, `/board?key=HOSTKEY` | Run rounds, save results | Start, reset round, reset players, save to S3 |
| Spectator | Class, teacher, video viewers | Projector or video | Understand what is happening | Read only |
| Operator | Student A or B | Laptop with Terraform, kubectl, AWS CLI | Build, deploy, tune, tear down | Full AWS and cluster access |
| Claude Code | The coding agent | Repo checkout, shell | Implement this PRD task by task | Only what `.claude/settings.json` allows |
| Examiner | The lab instructor in the viva | Asks questions | Check understanding | None |

## 2.2 Personas

**Sara, the casual player (primary).** 20, a classmate with an Android phone and mobile data. She has never heard of a HorizontalPodAutoscaler. She will scan the QR code, type a name and press the big button. If anything needs explanation she will give up in 20 seconds. *Design consequence:* the phone page has one screen per state, one primary action per screen, and no text longer than two lines.

**Omar, the tactician (secondary).** 21, interested in the competitive side. He reads the board, notices the breach bar and times his power-up when the bar is draining. *Design consequence:* the phone page shows the breach progress and the current p95, and the board shows who used a power-up.

**Student A, the cloud operator.** Owns infrastructure. Needs every `terraform apply`, `kubectl` and `aws` command to be copy-pasteable on Windows and Linux. Must be able to explain each resource in the viva. *Design consequence:* every infrastructure choice maps to a course unit (Appendix F) and every outage has a troubleshooting row (chapter 17).

**Student B, the application developer.** Owns the app, the pages, the bots and the video. Needs a local mode that works without AWS (`docker compose`), shorter rounds for testing and deterministic bots. *Design consequence:* `K8S_MODE=off`, short-round environment variables and `--seed` for bots.

**The examiner.** Will ask why latency rose before pods arrived, why pods were Pending, what the NetworkPolicy does, and how pods write to S3 without keys. *Design consequence:* the PRD includes a viva Q&A (chapter 20) and the evidence checklist (Appendix H).

## 2.3 Journeys

### J1 Player joins and plays a round

| Step | Player does | System does | Screen |
|---|---|---|---|
| 1 | Scans the QR code on the projector | Opens `http://<alb>/play` | P1 Join |
| 2 | Types a name, taps Join | `POST /api/join` returns id and colour; page stores them in `localStorage` | P1, then P2 |
| 3 | Waits | Page polls `/lite` every 2 s; shows player count | P2 Waiting room |
| 4 | Host presses Start | `/lite` reports `phase=warmup`; page switches | P3 Play |
| 5 | Holds the button | One `POST /api/fire` every 100 ms, at most 3 in flight; dots appear on the board | P3 |
| 6 | Taps the power-up when ready | `POST /api/power`; button glows for 10 s | P3 |
| 7 | Round ends | `/lite` reports `phase=over`, `winner` | P4 Result |
| 8 | Waits for the next round | Same page; back to P3 when the next Start arrives | P4 to P3 |

*Alternate paths:* a name with only symbols returns 400 and shows an inline error; a full game returns 503; a 403 on fire (player reset) shows P5; losing the network for more than 10 s shows an offline banner and retries without losing the player id.

### J2 Host runs a demo

| Step | Host does | System does |
|---|---|---|
| 1 | Opens `/board?key=HOSTKEY` full screen | Shows B1 Lobby with QR code and the host bar |
| 2 | Waits for 5 joins | Player count and colours appear |
| 3 | Presses Start round | Round id increments, scores clear, clock starts, phase warmup |
| 4 | Narrates while the board runs | Dots, pod boxes, HPA numbers, breach bar |
| 5 | Round ends | Banner for 8 s, then summary card; leaderboard frozen |
| 6 | Presses Save results to S3 | JSON written to `results/`; board shows the S3 path |
| 7 | Optionally launches the finale from the operator laptop | See J3 |

### J3 Operator runs the finale (pods first, then machines)

1. Raise the ASG maximum back to 3 with `aws autoscaling update-auto-scaling-group` (it is pinned to 1 during normal games).
2. Raise the HPA maximum to 20.
3. Start 100 labeled bots for 10 minutes.
4. Show Pending pods (`kubectl describe pod` reports insufficient CPU), then the ASG scale-out event, then the new `agent-i-...` node and the new node column on the board.
5. Stop the bots, watch pods scale in within 1 to 2 minutes, and later watch the extra worker leave after about 15 minutes.
6. Pin the ASG maximum back to 1 and delete stale `NotReady` nodes.

### J4 Operator builds and tears down

`terraform apply`, wait for k3s, copy kubeconfig, build and push images, apply manifests, check every layer, play a test round. At the end: download results, `terraform destroy`, verify nothing is left running. Chapters 13 and 17 define each command.

### J5 Claude Code implements a task

Read `CLAUDE.md` and the next unchecked task in `plan.md`, read the linked requirement IDs, implement the smallest change, run the verification listed in the task, tick the task, append any new decision to `decision.md`, and report the next task id. Appendix G describes the project files that support this loop.

## 2.4 User stories

| ID | As a... | I want... | So that... | Req |
|---|---|---|---|---|
| US-01 | player | to join by scanning one QR code and typing a name | I can play within 30 seconds | FR-P-01 to FR-P-04 |
| US-02 | player | the button to keep firing while I hold it | I do not have to tap rapidly | FR-P-06 |
| US-03 | player | to see my score and rank | I know whether I am contributing | FR-P-09 |
| US-04 | player | a single power-up with a visible timer | I can plan when to use it | FR-P-10, FR-G-08 |
| US-05 | spectator | to see every request as a dot hitting a pod | the cloud's work becomes visible | FR-B-06 |
| US-06 | spectator | to see pod and machine counts grow and shrink | I understand autoscaling | FR-B-05, FR-B-07 |
| US-07 | host | to start, reset and save a round | I control the demo | FR-H-01 to FR-H-05 |
| US-08 | host | host buttons to be protected | a player cannot end the round | FR-H-06, FR-S-04 |
| US-09 | operator | the whole stack to build and destroy with a few commands | I can repeat it cheaply | FR-I-01, FR-I-12 |
| US-10 | operator | to prove least privilege on camera | the security marks are earned | FR-S-01 to FR-S-03 |
| US-11 | student | bots to be clearly labeled | nobody mistakes simulated load for people | FR-T-02 |
| US-12 | examiner | to read the saved round results | I can verify the numbers | FR-R-01 to FR-R-03 |
| US-13 | Claude Code | every task to have acceptance checks | I can finish and verify without guessing | Chapter 19 |

## 2.5 Environments in which the product runs

| Environment | Purpose | Where | Notes |
|---|---|---|---|
| Local | Develop and test without AWS | Laptop, `docker compose up` | nginx plays the Ingress; `K8S_MODE=off`; Redis in a container |
| AWS | Demo, tuning, video, evidence | One region, one VPC, created by Terraform | Destroyed after each session |
| CI (optional) | Lint and unit tests | GitHub Actions | Stretch; the plan marks it COULD |
