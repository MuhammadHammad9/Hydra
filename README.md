# Hydra (Tap Storm)

A crowd-powered autoscaling game on AWS for the course CE408L Cloud Computing Lab. Players scan a QR code and hold a button on their phone. Every tap is a real `POST /api/fire` that burns 50 ms of CPU in a Kubernetes (k3s) pod. A HorizontalPodAutoscaler adds pods in seconds; an EC2 Auto Scaling Group adds worker machines in minutes. A projector page shows every request flying into a pod. Players win if the cloud's p95 latency stays at or above 500 ms for 20 seconds in a row during a 150-second round; the cloud wins otherwise.

The GitHub repository is called Hydra, which is one of the display-name candidates in open question Q-05. The product name shown to players is the `GAME_TITLE` setting (default `Tap Storm`).

**Status:** planning is finished and no application code exists yet. The next step is task T-001 in `plan.md`.

## Where things are

| File or folder | Purpose |
|---|---|
| `plan.md` | The build plan: ten milestones (M0 to M9), 43 tasks with owners, hours, requirement ids and acceptance checks; measurements, rehearsal log, evidence tracker, handover notes |
| `docs/features.md` | Feature register: every feature with its requirement ids, the task that builds it and the test that proves it |
| `docs/plan-traceability.md` | Generated table: each requirement, test, goal, risk and evidence item and the tasks that cite it |
| `decision.md` | Binding decisions D-001 to D-043 and the place for new ones |
| `AGENTS.md`, `CLAUDE.md` | Instructions for Claude Code and other coding agents (`CLAUDE.md` imports the others) |
| `skills.md` | Human index of `.claude/skills`, `.claude/agents` and `.claude/rules` (Claude Code does not load this file) |
| `docs/prd/` | The product requirements document, one Markdown file per chapter, plus the PDF |
| `infra/`, `k8s/` | Reference Terraform and Kubernetes manifests from the PRD appendices: parsed and schema-checked, never applied |
| `scripts/` | `verify.sh` (all local checks), `check_secrets.sh`, `check_plan_coverage.py` |
| `tools/` | `capacity_model.py` now; `bots.py` and `results_graph.py` arrive in T-036 |
| `services/`, `dev/` | Created by the tasks in M1 and M3 (`storm-api`, `storm-board`, `nginx.conf`) |

## Start on Windows

The project folder contains a space, so quote every path.

1. Open PowerShell in the project folder.
2. Enable the secret-scan hook: `git config core.hooksPath .githooks`.
3. Create the environment with Python 3.12 (the images use it): `py -3.12 -m venv .venv`, then `.\.venv\Scripts\Activate.ps1`. If 3.12 is missing, task T-002 installs it.
4. Run the checks with Git Bash: `bash scripts/verify.sh`. Checks whose tool is not installed are reported as skipped, not as passed.
5. Check the plan after any edit to `plan.md` or `docs/features.md`: `python scripts/check_plan_coverage.py`. It must end with `plan coverage: COMPLETE`.
6. Start Claude Code in this folder and give it the first prompt `/next-task`. It works on the first unchecked task in `plan.md` and stops after one.

`.gitattributes` keeps `.sh`, `.tf` and `.tpl` files on LF line endings so bash and cloud-init can read them. Do not change it to silence a CRLF warning.

## Rules of thumb

- One task per session. Start a fresh session after each milestone.
- Claude Code asks before `terraform apply`, `terraform destroy`, `kubectl apply`, `docker push`, `git push` and any `aws` command. Read the command before you say yes.
- Never give Claude Code your AWS keys. You run the AWS commands and paste results with secrets removed.
- The stack costs money only while it exists (about $0.14 per hour with one worker, an estimate). Every AWS session ends with `terraform destroy` and the empty-list checks.
- Keep the repository private until grading is finished (Q-06).

## What is verified and what is not

The Terraform was parsed, not planned. The manifests were schema-validated, not applied. The capacity model is an estimate. Treat the first `terraform plan` (T-024) and the first deploy (T-041) as the real tests. Numbers tagged [M] in the PRD are modelled and must be replaced by measurements (see the Measurements table in `plan.md`). PRD section 20.3 has the full list.
