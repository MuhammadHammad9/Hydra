---
name: next-task
description: Run the standard working loop on the next unchecked task in plan.md (or a named task id). Use at the start of every work session and after finishing a task.
argument-hint: "[task-id]"
---
# Next task

Task: `$ARGUMENTS` (if empty, the first unchecked task in `plan.md`).

1. **Read.** Open the task line in `plan.md`. Note the requirement ids, owner, acceptance checks. Open only the PRD chapters it names under `docs/prd/`. Check `decision.md` for any decision that touches the area.
2. **Plan.** Reply with: the task id, the files you will create or change, the checks you will run. If more than three files change, use plan mode.
3. **Build.** Make the smallest change that satisfies the acceptance checks. Use the matching skill for the area: `build-api`, `build-board`, `build-pages`, `build-bots`, `terraform-infra`, `k8s-manifests`.
4. **Verify.** Run `bash scripts/verify.sh` and the specific tests named in the task (chapter 18 ids). Fix failures; after two failed attempts at the same problem stop and write a Handover note in `plan.md`.
5. **Review.** Ask the `code-reviewer` subagent to review the diff against the requirement ids. For Terraform or manifests also ask `infra-checker`.
6. **Record.** Tick the task in `plan.md` with the date. Add measurements to the Measurements table. Use the `record-decision` skill for anything new.
7. **Hand over.** Reply with: task id, files changed, checks and results, next task id. Do not start the next task unless asked.

Stop and ask instead of continuing when a requirement conflicts with another, a command needs credentials, or the task needs an apply, push or AWS change.
