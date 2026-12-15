---
name: demo-day
description: Walk the human through demo-day readiness (PRD H.7 before, H.8 after) and the live-demo fallback plan. Only when the human invokes it; needs the live AWS stack.
disable-model-invocation: true
---
# Demo day

Read: `docs/prd/H-appendix-deliverables.md` (H.5 video plan, H.7 before the demo, H.8 after the demo), `docs/prd/17-observability-ops.md` (17.3), `docs/ops/runbook.md` once T-042 has written it. Tasks: T-084 before, T-092 after. Risks: R-04 venue network, R-05 second loop too slow, R-08 forgotten stack, R-12 bots mistaken for people.

You explain and check. The human runs every command that changes AWS or the cluster. Never type, print or ask for the host key, the `.pem` file or any AWS key.

## Before (tick each one with the human, one at a time)

1. Stack applied the day before and healthy: `kubectl get nodes` shows two nodes Ready; both ALB targets healthy (read-only commands).
2. One full rehearsal done on the same network that will be used at the venue.
3. `curl -N http://<alb>/events` shows steady chunks about four per second, not bursts (R-04). If bursty, switch to the phone hotspot and repeat.
4. ASG pinned to 1 (`min=max=1`); the finale commands are in a text file (bash and PowerShell versions); three terminals ready: pods, HPA, bots.
5. Host key typed into the host laptop only; hotspot ready; spare browser tab with `/lite`.
6. Fallback video on the laptop (one complete take with BOT captions); budget alarm checked; chargers.
7. Bots: every bot is `BOT-<tag>-NN` and the caption "BOT" is on screen whenever they run (D-023).

## During

- Follow H.5 order. The second loop (new machine) takes about 5 to 6 minutes; start the finale early and narrate the Pending pods while waiting.
- If the live stack misbehaves, stop and play the fallback video; do not debug in front of the room.

## After (H.8)

1. Download results to the laptop and save screenshots; stop recording.
2. Hand over to `teardown` (`/teardown`): destroy, empty-list checks, delete `kubeconfig.yaml`.
3. Update `plan.md` (Measurements, Rehearsal log, Evidence tracker).
4. Rotate or delete any key that was ever shown on screen.
