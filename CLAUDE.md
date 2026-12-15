@AGENTS.md
@plan.md
@decision.md

# Claude Code notes

These notes add to `AGENTS.md`; they do not replace it. The product is Tap Storm (the GitHub repository is called Hydra, a name candidate in Q-05; the display name is the `GAME_TITLE` setting).

## Working style

- Start each session by finding the first unchecked task in `plan.md` (already loaded above). State the task id and its acceptance checks before editing anything. `/plan-status` gives a one-screen summary.
- Use `/next-task` to run the standard loop. Use the other skills in `.claude/skills/` for repeated work (see `skills.md` for the list of 16).
- For a task that touches more than three files, enter plan mode first, write the plan in your reply, then implement.
- Use the `code-reviewer` subagent at the end of every task and the `infra-checker` subagent before asking the human to run any Terraform or `kubectl` command. Use `test-writer` when a test case from PRD chapter 18 is missing.
- Keep answers short. Report: task id, files changed, checks run with results, next task id.

## Keeping the plan and the PRD in step

- The PRD (`docs/prd/`) is the specification. Do not edit it without asking; if two places in it disagree, write a decision record (`/record-decision`) instead of picking silently. D-042 is an example.
- After any edit to `plan.md` or `docs/features.md` run `python scripts/check_plan_coverage.py`. It must print `plan coverage: COMPLETE`. A new requirement, test, risk or evidence item must be cited by a task.
- Tasks tagged `[AWS]` need the live stack: the human runs every command that changes AWS or the cluster; you explain, check and record.

## This machine (Windows 11)

- The project folder is `E:\Cloud Project` and contains a space: quote every path.
- PowerShell is the primary shell. Run the `.sh` scripts with `bash` (Git Bash). `.gitattributes` forces LF line endings for scripts and templates; do not "fix" CRLF warnings by changing it.
- Use Python 3.12 for the virtual environment (`py -3.12 -m venv .venv`) to match the images; the laptop also has 3.14 and 3.11.
- Terraform, AWS CLI, ruff and pytest were not installed when this plan was written (T-002 installs them). Say a check was skipped; never report it as passed.

## Permissions

`.claude/settings.json` denies reading secrets and asks before any apply, destroy, push or AWS write, for both the Bash and PowerShell tools. If a command is blocked, explain what you need and why; do not route around the block with another command or tool.

## Compaction

When the conversation is compacted, keep: the current task id, files changed so far, failing tests with their messages, open questions for the human, and decisions made but not yet written to `decision.md`.

## PRD pointers

The PRD chapters are `docs/prd/01-*.md` to `docs/prd/21-*.md` and appendices `A-*` to `I-*`. Open one chapter at a time; never the PDF. Chapter 5 lists requirement ids, chapter 6 the non-functional ones, chapter 18 the test ids, chapter 21 every decision. `docs/features.md` maps features to requirements, tasks and tests.
