# skills.md: index of skills, subagents and rules

**Claude Code does not load this file.** It reads skills from `.claude/skills/<name>/SKILL.md`, subagents from `.claude/agents/<name>.md` and path rules from `.claude/rules/*.md`. This page only tells you what is there.

A skill is a procedure Claude loads when it is relevant, or when you type `/<name>`. Skills marked *manual* never load by themselves; only you can start them.

## Skills

| Skill | Start with | Use for | Tasks |
|---|---|---|---|
| `build-api` | `/build-api` | Implement or change the storm-api service (join, fire, power, health), its tests and Dockerfile. Use for tasks T-010 to T-013 or any change under services/api | T-010..013 |
| `build-board` | `/build-board` | Implement or change the storm-board service (rules engine, snapshots, SSE, host endpoints, Kubernetes reader, S3 save). Use for tasks T-030 to T-033, T-038 or any change under services/board outside static pages | T-030..033, T-038 |
| `build-bots` | `/build-bots` | Implement or change tools/bots.py, tools/results_graph.py and test helpers. Use for tasks T-036 and T-037 or when load generation needs a new option | T-036, T-037 |
| `build-pages` | `/build-pages` | Implement or change the phone page (P1 to P5) and the projector page (B1 to B5 and host bar H1). Use for tasks T-034 and T-035 or any change under services/board/static | T-034, T-035 |
| `collect-evidence` | `/collect-evidence` | Build the evidence list, results graph and report skeleton from Appendix H and saved round files. Use for tasks T-090 and T-091 | T-090, T-091 |
| `demo-day` (manual) | `/demo-day` | Walk the human through demo-day readiness (PRD H.7 before, H.8 after) and the live-demo fallback plan. Only when the human invokes it; needs the live AWS stack | T-084 |
| `deploy-to-aws` (manual) | `/deploy-to-aws` | Guide the human through the first build and deploy on AWS (apply, kubeconfig, images, Secret, manifests, checks). Only when the human invokes it. Never runs apply by itself | T-041, T-050 |
| `k8s-manifests` | `/k8s-manifests` | Create, change or review the Kubernetes manifests under k8s/ and the Secret instructions. Use for tasks T-040 to T-042 | T-040..042 |
| `next-task` | `/next-task` | Run the standard working loop on the next unchecked task in plan.md (or a named task id). Use at the start of every work session and after finishing a task | all |
| `plan-status` | `/plan-status` | One-screen summary of progress from plan.md and the coverage check (tasks done, current task, hours left, uncovered ids). Use at the start of a session and after editing plan.md or docs/features.md | any |
| `record-decision` | `/record-decision` | Add a new decision record (next free D-number) or supersede an existing one, in decision.md. Use whenever you choose between alternatives, deviate from the PRD, or change a tuned constant | any |
| `security-proofs` (manual) | `/security-proofs` | Prepare and verify the three on-camera security proofs and the supporting checks (TC-S-01 to TC-S-10). Only when the human invokes it; needs the live AWS stack | T-070 |
| `teardown` (manual) | `/teardown` | Guide the end-of-session cleanup (download results, terraform destroy, empty-list checks, delete kubeconfig). Only when the human invokes it | T-092 |
| `terraform-infra` | `/terraform-infra` | Create, change or review Terraform under infra/ and the node bootstrap scripts. Use for tasks T-020 to T-024. Never applies anything | T-020..024 |
| `tune-balance` (manual) | `/tune-balance` | Run the balance-tuning loop (Run A and Run B, one constant at a time) from PRD chapter 15 and record results. Only when the human invokes it; needs the live AWS stack | T-060 |
| `verify` | `/verify` | Run every local check (lint, tests, page JavaScript syntax, Terraform fmt and validate, manifest validation, secret scan) and report a short pass or fail summary. Use before ticking a task or committing | any |

## Subagents

| Subagent | Use for | Can it edit files? |
|---|---|---|
| `code-reviewer` | Review a finished task or milestone against requirements, decisions and tests | No |
| `infra-checker` | Review Terraform and manifests before the human runs plan, apply or kubectl | No |
| `test-writer` | Write tests from the chapter-18 catalogue | Tests only |

## Path rules

| File | Loads when Claude works on |
|---|---|
| `python-services.md` | `services/**/*.py`, `tools/**/*.py` |
| `web-pages.md` | `services/board/static/**` |
| `terraform.md` | `infra/**` |
| `kubernetes.md` | `k8s/**` |

## Adding your own

Create `.claude/skills/<name>/SKILL.md` with `name` (same as the folder), `description` (what it does and when to use it) and the steps. Add `disable-model-invocation: true` for anything that changes AWS or the cluster. Then add a row above for people.
