# Next steps: accurate readings, clean UI, interactive game, remaining work

Written 2026-12-16 after two rounds on AWS and a read-only review (readings accuracy, UI, feature ideas, remaining plan). Nothing here is built yet. Each build step ends with `bash scripts/verify.sh` and the `code-reviewer` subagent; contract changes get a decision record first (AGENTS.md).

## Why tuning should wait for step 1

The breach counter uses a 10 s p95 window that still holds warm-up taps when BATTLE starts (`services/board/board_rules.py:54`, `services/board/app.py:364-368`). In round 2 the warm-up p95 was about 2,000 ms and the players won exactly `BREACH_SECONDS` (20 s) into the battle, so warm-up load decided the round although the screen says warm-up "is not counted". Tuning on that rule would set the constants wrong. Fix it first, redeploy, then run Run A and Run B.

## Step 1: correct readings (before tuning, about 3 h, Claude)

| # | Fix | Files | Contract |
|---|---|---|---|
| 1.1 | Breach and battle p95 use battle samples only (warm-up samples dropped at the WARMUP to BATTLE switch) | `board_rules.py`, `app.py`, tests | refines D-039: new record |
| 1.2 | Two clocks: label the rule number "server p95 (in the pod)" and add "player p95 (round trip)" from the `rtt` the API already publishes | `app.py`, `board.html`, `play.html`, `admin.html` | snapshot field `p95_rtt`: new record |
| 1.3 | Cost: one meaning ("est. cost this session"), cents with 3 decimals, rate from server + ready workers x price + ALB, labelled "est." until T-024 measures it | `app.py`, `board.html` | snapshot fields |
| 1.4 | HPA line: show the 50% target and mark stale values; banner text matches the real failure (k8s vs HPA, with age) | `board_cluster.py`, `app.py`, `board.html` | snapshot fields |
| 1.5 | Pod states: "unready" and "crashing" apart from "starting" | `board_cluster.py`, `board.html` | none |
| 1.6 | Phone reads `HEAVY_MULT` and breach seconds from `/info` instead of hard-coding 5; result screen keeps the higher score | `play.html` | none |
| 1.7 | Removed player leaves the lobby wall; "Cloud Crusher" text says "slowest reply received" | `app.py`, `board.html` | none |
| 1.8 | `tools/sse_load.py` sends `X-Host-Key` from an environment variable (never printed) so T-051 can measure board CPU with 100 clients | `tools/sse_load.py`, test, runbook | none |

## Step 2: clean UI (about 3 h, Claude; human does the cold read in T-039)

- One "are we winning?" band: large `CLOUD 826 ms SLOW (goal 500+)` on the left, `HELD 7 / 20 s` on the right, at least 6vh tall.
- Timer says `BATTLE IN 0:45` in warm-up and `TIME LEFT 2:30` in battle, on the projector and phone.
- Plain words first, technical words small: "Cloud response time / p95", "Servers running / wanted (pods)", "Taps served per second".
- One colour meaning each, a small legend for pod boxes, callouts moved off the pod area.
- Font floors raised for 1280x720 projectors; host bar hidden on the projector by default (`H` shows it), confirm on Reset round.
- Lobby shows "How to play" in three steps beside the QR; empty panels hidden.
- Phone: zoom allowed, banners stacked not overlapping, shorter result screen.

## Step 3: features that make the game stand out (pick 4 to 5)

Recommended first five, about 12 h together. Each teaches a cloud idea live in front of the audience.

| Pick | Feature | Hours | What the audience sees | Cloud idea it teaches |
|---|---|---|---|---|
| A | Chaos vote | 4 | Once a round the host opens a 10 s vote on every phone: "Kill a pod?". If YES wins, the board deletes one API pod and times the repair on screen | Self-healing (TC-K-10 done live) |
| B | Explain-it overlays | 3 | When the HPA scales or a pod goes Pending, a card shows the real formula: "CPU 142% vs target 50%: wants ceil(4 x 142/50) = 12, capped at 10" | How the HPA decides |
| C | Predict the cloud | 3 | During the 45 s warm-up phones guess the winner and the peak pods; the board shows the crowd forecast; an "Oracle" award at OVER | Capacity thinking; keeps warm-up busy |
| D | Scaling replay at OVER | 4 | A 20 s replay of p95, pods and req/s on one timeline with markers (first scale-up, breach, new node), saved with the round | Control loops and lag; also records T-060 numbers |
| E | Your tap's journey | 1.5 | Phone shows "last tap: pod k2lp on node ..def0, 63 ms in pod, 410 ms total" and a "pods hit" collector | Load balancing across replicas |

Also possible: demand vs capacity gauge in vCPU (2 h), live cost meter per 1,000 taps (2 h, overlaps 1.3), power-up relay slots (3 h), pod heat map with cold-start badges (2.5 h), finale machine-loop countdown (2.5 h, strong for the finale), tuning lab tab in the admin console (3 h).

Constraints kept: no new open ports, no per-tap logging, bots labeled, chaos vote deletes pods only through the board's ServiceAccount, which needs one new RBAC verb (`delete` on pods in `storm`): a decision record and a human yes first (it widens D-026).

## Step 4: remaining plan tasks, cheapest order

1. **Offline now:** steps 1 and 2, `plan.md` status, runbook lines that `curl /events` without the header, viva and report drafts (T-083, T-091 sections 1-5).
2. **AWS session A (5-6 h, ASG pinned to 1):** closing checks for T-021 to T-023 and T-041; T-050 closing (QR address, Save, screenshots); T-051 baseline folded into the first Run A; **T-060 tuning** (Run A x3 cloud wins, Run B x4 at least 2 player wins, double power-up run cloud win, one knob at a time); security proofs T-070 and T-071 in the scale-down waits; resilience T-063; self-healing T-062; **finale T-061** last; destroy and empty-list checks. Record video footage the whole time.
3. **Offline:** Measurements, D-038 successor, viva numbers, report sections 6-9, evidence pack T-090, first video cut T-082.
4. **AWS session B (2 h, people):** timed rebuild from the runbook T-092 (also closes T-042 and T-024), rehearsal T-080 (10 rounds, each side wins at least 3), remaining video takes T-081, destroy.
5. **Demo day T-084**, then final hygiene T-093.

Human-only items: Start and Save during rounds (the admin password stays with you), T-001 smoke test, budget screenshot E-05, image size measure for T-038, real phone for T-037, cold read for T-039, mock vivas, video, rehearsal with people.
