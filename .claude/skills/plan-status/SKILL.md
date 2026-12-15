---
name: plan-status
description: One-screen summary of project progress from plan.md (tasks done, current task, hours left, uncovered ids). Use at the start of a session, when asked "where are we", and after editing plan.md or docs/features.md.
---
# Plan status

Run the checker from the repository root. It reads `plan.md`, `docs/features.md` and the PRD requirement lists and changes nothing.

```
python scripts/check_plan_coverage.py
```

On this Windows laptop `python` may be the Microsoft Store stub; use `py -3.14 -I scripts/check_plan_coverage.py` if `python` fails. Add `--matrix` only when asked to refresh `docs/plan-traceability.md`.

Then report in at most ten lines:

1. Current milestone and current task (the first unchecked task), with its owner and hours.
2. Tasks done, skipped and open, and hours left per student.
3. Whether the last line says `plan coverage: COMPLETE`. If it says `GAPS FOUND`, list the missing ids exactly as printed and name the task that should cite each. Do not invent coverage: add the id to the right task's `Requirements:` line or `Acceptance:` line and run the checker again.
4. The next unchecked `[AWS]` task, because it needs the human and a running stack (budget alarm first, T-002).
5. Open questions Q-01 to Q-06 still on defaults.
6. Any Handover note in `plan.md` that is not `(none yet)`.

Never tick a task from this skill. Ticking needs the task's acceptance checks and the `code-reviewer` subagent (see `next-task`).
