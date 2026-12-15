---
name: tune-balance
description: Run the balance-tuning loop (Run A and Run B, one constant at a time) from PRD chapter 15 and record results. Only when the human invokes it; needs the live AWS stack.
disable-model-invocation: true
---
# Tune the balance

Read: `docs/prd/15-scaling-capacity.md` (15.3, 15.4), `04-game-design.md` (4.8), `12-bots-tools.md` (12.3).

Target: Run A (5 steady players, no power-ups) is won by the cloud; Run B (staggered power-ups) is close, players win at least half of 4 runs. The capacity model is a guide only; measurements decide.

Loop (human runs the commands, you analyse):

1. Pin the ASG to 1 worker. Record the starting constants (D-038).
2. Run A, then Run B. After each, record: time to first scale-up, peak pods, p95 at 60 s, winner, Pending pods.
3. Change exactly one constant using the table in chapter 15.3 (for example `kubectl -n storm set env deployment/storm-api WORK_MS=70`). Re-run.
4. Stop when the stopping rule is met or after 8 runs; then update the manifests so the YAML matches what was tested.
5. Write the final constants and the numbers in `plan.md` (Measurements) and a decision record superseding D-038.

Never tune by changing two things at once. Never edit the rules engine to make a run easier.
