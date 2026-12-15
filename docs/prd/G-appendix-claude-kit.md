# Appendix G. Claude Code kit

This appendix describes the files that are handed to Claude Code together with this PRD, why each exists, and how Claude Code loads them. The kit is delivered as the folder `tapstorm/` (a zip file). Every file below is quoted from the kit, so what you read is what Claude Code reads.

## G.1 How Claude Code finds its instructions

| Mechanism | File or folder | Loaded | Notes |
|---|---|---|---|
| Project memory | `CLAUDE.md` (project root) | Automatically at session start | Imports other files with `@path`. Keep it short |
| Neutral agent instructions | `AGENTS.md` | **Not read by Claude Code on its own**; imported from `CLAUDE.md` with `@AGENTS.md` | Other coding agents read `AGENTS.md` directly, so one file serves both |
| Plan and decisions | `plan.md`, `decision.md` | Imported from `CLAUDE.md` | They are the project's memory between sessions |
| Path rules | `.claude/rules/*.md` with `paths:` frontmatter | When Claude works on matching files | Keeps always-loaded context small |
| Skills | `.claude/skills/<name>/SKILL.md` | Description always visible; body loaded when relevant or when you type `/<name>` | Commands and skills are the same mechanism now |
| Subagents | `.claude/agents/<name>.md` | Listed for delegation; each runs with its own context | Used for review and test writing |
| Permissions | `.claude/settings.json` | Automatically | **Enforced** by Claude Code. `CLAUDE.md` text only advises |
| Personal overrides | `.claude/settings.local.json`, `CLAUDE.local.md` | Automatically | In `.gitignore`; never shared |
| Human index | `skills.md` | **Never** | A file named `skills.md` or `agents.md` in the root is not a Claude Code feature. The real folders are `.claude/skills/` and `.claude/agents/` |

**[D]** These conventions were read from Claude Code's documentation while writing this PRD. Claude Code changes quickly; if a file is ignored, check the current documentation before assuming the kit is wrong.

## G.2 Kit contents

```
tapstorm/
  README.md                      how to start, for humans
  CLAUDE.md                      imports AGENTS.md, plan.md, decision.md
  AGENTS.md                      rules and commands for any coding agent
  plan.md                        10 milestones, 36 tasks, measurements, handover
  decision.md                    D-001 to D-041 plus new decisions
  skills.md                      human index (not loaded by Claude Code)
  .gitignore   pyproject.toml    ruff and pytest settings
  .githooks/pre-commit           runs the secret scan
  .claude/settings.json          permissions
  .claude/rules/                 python-services, web-pages, terraform, kubernetes
  .claude/skills/                14 skills (G.8)
  .claude/agents/                code-reviewer, infra-checker, test-writer
  scripts/                       verify.sh, check_secrets.sh
  docs/prd/                      all chapters as Markdown, images, and the PDF
  infra/                         reference Terraform (Appendix B)
  k8s/                           reference manifests (Appendix A)
  tools/capacity_model.py        illustrative model (Appendix I)
```

## G.3 Design choices and honest limits

| Choice | Reason | Limit |
|---|---|---|
| `AGENTS.md` holds the rules; `CLAUDE.md` only imports it | One source for Claude Code and other agents | An agent that ignores imports would miss `plan.md` |
| The PRD is delivered twice: PDF for people, Markdown chapters for agents | A 100-page PDF costs a large share of the context window and cannot be read in parts reliably | The two copies must stay in step; the Markdown is the source |
| `CLAUDE.md` imports `plan.md` and `decision.md` (about 8,000 tokens in total with `AGENTS.md`, a rough estimate at four characters per token) | The agent always sees the next task and the binding decisions | Larger always-on context; keep `plan.md` free of long notes |
| Skills are narrow and some are manual-only | Anything that changes AWS must be started by a person | A manual skill is not suggested by Claude on its own |
| Permissions use `ask` for risky commands rather than `deny` | The operator needs to run `apply` and `destroy` and can read each command first | A person who approves without reading removes the protection |
| Secret reads are denied | State, keys and kubeconfig must not enter a conversation | Deny rules cover Claude's file tools and the Bash commands Claude Code can parse; a script that opens a file itself is not covered |
| Reference `infra/` and `k8s/` are supplied | Saves transcription errors | They are drafts that were never applied |

## G.4 `AGENTS.md`

````markdown
# AGENTS.md: Tap Storm

Instructions for any coding agent working in this repository. Humans: read `README.md` first.

## What this project is

Tap Storm is a crowd-powered autoscaling game on AWS. Players scan a QR code and hold a phone button; every tap is a real `POST /api/fire` that burns 50 ms of CPU in a Kubernetes (k3s) pod. A HorizontalPodAutoscaler adds pods (seconds). An EC2 Auto Scaling Group adds worker machines (minutes). A projector page shows requests flying into pods. Players win if the cloud's p95 latency stays at or above 500 ms for 20 seconds in a row during a 150-second round; the cloud wins otherwise.

It is a two-student university project (CE408L Cloud Computing Lab). Everything is decided in the PRD. Your job is to build it faithfully, small piece by piece, and prove each piece works.

## Read order (do not load everything)

1. This file.
2. `plan.md`: find the first unchecked task. Work on that one task only.
3. `decision.md`: decisions marked Decided are binding.
4. Only the PRD chapters named in the task, from `docs/prd/NN-*.md` (Markdown). Never read the PDF.

## Commands

| Purpose | Command |
|---|---|
| Create environment | `python -m venv .venv` then activate, then `pip install -r services/api/requirements.txt -r services/board/requirements.txt -r tools/requirements.txt pytest httpx fakeredis "moto[s3]" ruff pip-audit kubernetes-validate` |
| Lint and format check | `ruff check . && ruff format --check .` |
| Unit and component tests | `pytest -q` |
| All local checks | `bash scripts/verify.sh` |
| Secret scan before commit | `bash scripts/check_secrets.sh` |
| Local game | `docker compose up --build`, then open `http://localhost:8080/board` |
| Bots (local) | `python tools/bots.py --url http://localhost:8080 --bots 6 --duration 90` |
| Terraform checks | `terraform -chdir=infra fmt -check && terraform -chdir=infra validate` |
| Manifest check | `kubernetes-validate --strict -k 1.31.0 k8s/*.yaml` |
| Build images | `docker buildx build --platform linux/amd64 -t USER/storm-api:1.0 services/api` (and `storm-board`) |

## Repository layout

```
services/api/      FastAPI app (join, fire, power, health)          PRD ch 9, 10.1
services/board/    FastAPI app (rules, SSE, host, pages)            PRD ch 9, 10.2 to 10.6, 11
tools/             bots.py, results_graph.py, capacity_model.py     PRD ch 12, 15
infra/             Terraform (reference files supplied)             PRD ch 13, Appendix B
k8s/               Manifests (reference files supplied)             PRD ch 14, Appendix A
dev/               nginx.conf for Docker Compose                    PRD 10.8
docs/prd/          PRD chapters in Markdown + PDF
scripts/           verify.sh, check_secrets.sh
```

## Architecture in ten lines

1. Phone page and projector page are served by `storm-board`; all JSON from phones goes to `storm-api` through the ALB and Traefik.
2. `storm-api` has many replicas (HPA 2 to 10 at 50 percent CPU); `storm-board` has exactly one.
3. Redis (one pod, no persistence) holds players, scores and the pub/sub channel `storm:events`.
4. Every served tap publishes one JSON event; the board reads pods, HPA and nodes from the Kubernetes API.
5. Latency (`ms`) is measured at ASGI entry in the API (D-009), not inside the handler.
6. p95 over the last 10 s, at least 5 samples, nearest rank; undefined resets the breach counter (D-039).
7. Phases: LOBBY, WARMUP (45 s), BATTLE, OVER. The API never gates by phase (D-020).
8. The board streams a snapshot every 250 ms by SSE; phones poll `/lite` every second.
9. Terraform builds the VPC, ALB, k3s server, worker ASG (min 1, max 3), S3 bucket and a write-only role.
10. Everything is plain HTTP and public subnets by design (D-015, D-017); security groups confine it.

## Rules

### Always

- Work on one `plan.md` task. Satisfy its acceptance checks and cite the requirement ids you covered.
- Treat field names, endpoint paths, status codes, Redis keys and event fields in PRD chapters 8 and 9 as a contract. A change needs a decision record first.
- Use `textContent`, never `innerHTML`, for anything a player typed.
- Label every bot `BOT-<tag>-NN` (D-023).
- Keep logs quiet: never log per tap (D-030, 17.2).
- Write the test before or with the code for the rules engine, `percentile`, rate limit and sanitising.
- After finishing: run `bash scripts/verify.sh`, tick the task in `plan.md`, add any measurement, and add a decision record for anything new.

### Ask the human first

- Any `terraform apply` or `terraform destroy`, any `aws` command that creates, changes or deletes, `kubectl apply/delete/exec/set/scale`, `docker push`, `git push`.
- Anything that spends money, opens a port, or changes AWS or the cluster.
- Changing a Decided decision, adding a dependency, or changing a tuned constant outside the tuning protocol (PRD 15.3).
- Anything the PRD marks Open.

### Never

- Read, print, paste or commit: `*.pem`, `terraform.tfstate*`, `terraform.tfvars`, `kubeconfig*.yaml`, `.env*`, AWS keys, session tokens, the host key.
- Invent values for the image name, bucket name, region, IP address or keys. Read them from Terraform output or ask.
- Weaken a security control to make something pass (IMDSv2, security groups, NetworkPolicy, rate limit, host key, RBAC).
- Open port 22 or 6443 to `0.0.0.0/0`.
- Mark a task done without running its checks, or report a test as passed that did not run.
- Claim an item tagged **[D]** or **[M]** works until the platform test in chapter 18 has passed on the real stack.

## Conventions

- Python 3.12 in containers. Format with `ruff format`; line length 100. Type hints on public functions. Dependencies pinned exactly (D-032).
- Pages: one HTML file each, inline CSS and plain JavaScript, no build step (D-008).
- Terraform: one folder, `terraform fmt`, every resource tagged through `default_tags`, no wildcards in IAM.
- Kubernetes: every container has requests, limits, probes and the hardened security context (D-024, D-036). The API Deployment has no `replicas:` field.
- Tests: name each function `test_tc_<group>_<nn>_<slug>` after the PRD test id (for example `test_tc_a_08_rate_limit`) so `pytest -k tc_a_08` finds it.
- The files in `infra/` and `k8s/` are reference drafts from the PRD appendices: parsed and schema-checked, never applied. Check them; do not assume they work.
- Git: small commits named `T-0xx: what changed`. No force pushes. The repository stays private until grading is over.

## Evidence tags used in the PRD

**[P]** tested in a prototype. **[D]** designed from documentation, not yet run. **[M]** modelled estimate. **Δ** deliberate difference from the prototype.

## When stuck

Stop after two failed attempts at the same problem. Write what you tried, the exact error and your best hypothesis into `plan.md` under Handover, and ask the human. Do not guess credentials, do not retry destructive commands.
````

## G.5 `CLAUDE.md`

```markdown
@AGENTS.md
@plan.md
@decision.md

# Claude Code notes

These notes add to `AGENTS.md`; they do not replace it.

## Working style

- Start each session by finding the first unchecked task in `plan.md` (already loaded above). State the task id and its acceptance checks before editing anything.
- Use `/next-task` to run the standard loop. Use the other skills in `.claude/skills/` for repeated work (see `skills.md` for the list).
- For a task that touches more than three files, enter plan mode first, write the plan in your reply, then implement.
- Use the `code-reviewer` subagent at the end of every task and the `infra-checker` subagent before asking the human to run any Terraform or `kubectl` command. Use `test-writer` when a test case from PRD chapter 18 is missing.
- Keep answers short. Report: task id, files changed, checks run with results, next task id.

## Permissions

`.claude/settings.json` denies reading secrets and asks before any apply, destroy, push or AWS write. If a command is blocked, explain what you need and why; do not try to route around the block with another command.

## Compaction

When the conversation is compacted, keep: the current task id, files changed so far, failing tests with their messages, open questions for the human, and decisions made but not yet written to `decision.md`.

## PRD pointers

The PRD chapters are `docs/prd/01-*.md` to `docs/prd/21-*.md` and appendices `A-*` to `I-*`. Open one chapter at a time. Chapter 5 lists requirement ids; chapter 18 lists test ids; chapter 21 holds every decision.
```

## G.6 `plan.md`

`plan.md` is generated from the task table of chapter 19, so the two always agree. It has these parts: how to use the file, status, ten milestones each with its tasks as checkboxes (owner, hours, requirement ids, acceptance checks), a measurements table with blank cells, handover notes and a change log. The opening of the file:

```markdown
# plan.md: Tap Storm build plan

This file is the memory of the project. Claude Code reads it at the start of every session and updates it at the end. Humans read it to see progress.

## How to use this file

1. Work on the **first unchecked task** only. Do not start a later task unless the human says so.
2. A task is done when its acceptance checks pass (test ids are defined in `docs/prd/18-testing.md`), `bash scripts/verify.sh` passes, and the code-reviewer subagent has no blocking findings.
3. Tick the box and write the date and one evidence line: `- [x] T-010 (2026-12-16) TC-A-01..03 pass`.
4. Put numbers in the Measurements table, not in prose. Mark anything not measured as `[M]` or `[D]`.
5. New decisions go to `decision.md`; blockers go to Handover below.
6. Owners: A is the cloud operator, B is the application developer, A+B both. Hours are estimates.

## Status

- Current milestone: M0
- Current task: T-001
- Last updated: (fill in)
- Open questions for the humans: Q-01 AWS account type and region, Q-02 image registry, Q-03 deadline and video length, Q-04 course container tool, Q-05 project name, Q-06 public repository rule (PRD 20.2)

## Milestones and tasks

### M0 Repository and tooling  (owner A+B)

**Goal.** Empty but runnable repo; tools installed; accounts ready.  
**Exit criteria.** `ruff` and `pytest` run on an empty project; `aws sts get-caller-identity` works; budget alarm exists; Q-01 to Q-06 answered.

- [ ] **T-001** (A+B, 0.5 h) Start the repository from the kit: `git init`, enable the hook (`git config core.hooksPath .githooks`), add `.editorconfig`, confirm `.gitignore` and `pyproject.toml` (ruff line length 100, `docs` excluded, pytest), first commit  
  Requirements: FR-S-04, NFR-MT-04. Acceptance: `git status` shows no ignored files; `ruff check .` passes; `bash scripts/verify.sh` runs (checks without inputs are skipped).
- [ ] **T-002** (A+B, 1 h) Install and verify tools (Git, Docker with buildx, Terraform, AWS CLI v2, kubectl, Python, OBS); verify AWS identity; create the budget alarm  
  Requirements: NFR-CO-02. Acceptance: Version commands succeed; `aws sts get-caller-identity` prints the account; budget exists.
- [ ] **T-003** (A+B, 0.5 h) Answer open questions Q-01 to Q-06 and record each in `decision.md`  
  Requirements: Section 3.6. Acceptance: `decision.md` has D-001, D-002 settled or explicitly defaulted.

### M1 API service  (owner B)

**Goal.** `storm-api` passes all TC-A tests locally.  
**Exit criteria.** TC-A-01 to TC-A-15 pass against fakeredis; image builds for linux/amd64 and runs as uid 10001.

- [ ] **T-010** (B, 1 h) API: settings object, ASGI latency middleware, body limit, `GET /api/health`, `POST /api/join`  
  Requirements: FR-A-01 to FR-A-03, FR-A-10, FR-A-12, FR-A-14. Acceptance: TC-A-01, TC-A-02, TC-A-03, TC-A-14 pass.
- [ ] **T-011** (B, 1.5 h) API: `POST /api/fire` with `burn_cpu`, rate limit, one-pipeline score and publish, colour cache  
  Requirements: FR-A-04 to FR-A-08, FR-A-11, FR-A-13, FR-G-07. Acceptance: TC-A-04 to TC-A-08, TC-A-11 to TC-A-13 pass.
- [ ] **T-012** (B, 0.5 h) API: `POST /api/power` with round id and NX key  
  Requirements: FR-A-09, FR-G-08. Acceptance: TC-A-09, TC-A-10, TC-A-15 pass.
- [ ] **T-013** (B, 1 h) API: `requirements.txt` (pinned), Dockerfile (python:3.12-slim, uid 10001), local amd64 build  
  Requirements: FR-K-12, D-024. Acceptance: Image under 200 MB; `docker run` as uid 10001; `/api/health` answers.

### M2 Terraform base  (owner A)

**Goal.** Whole AWS stack builds and destroys cleanly.  
**Exit criteria.** TC-I-01 to TC-I-10 pass; `kubectl get nodes` shows server and one worker Ready; destroy leaves nothing.
```

## G.7 `decision.md`

`decision.md` repeats the decision log of chapter 21 in short form: an index table and one line per decision stating the rule, so that every binding decision is always in context. Alternatives and consequences stay in `docs/prd/21-decision-log.md`. New decisions made during the build are appended at the end with the template shown in the `record-decision` skill. The opening of the file:

```markdown
# decision.md: Tap Storm decisions

Decisions marked **Decided** are binding. Do not change behaviour that a Decided record covers without writing a new record that supersedes it. Rationale, alternatives and consequences for D-001 to D-041 are in `docs/prd/21-decision-log.md`; this file keeps the rule itself so it is always in context.

## Index of decisions from the PRD

| ID | Title | Status |
|---|---|---|
| D-001 | Product name is configurable | Open (Q-05) |
| D-002 | AWS region | Decided (default) |
| D-003 | k3s on EC2 instead of EKS | Decided |
| D-004 | Terraform in one folder with local state | Decided |
| D-005 | Python 3.12 with FastAPI for both services | Decided |
| D-006 | One Redis pod without persistence | Decided |
```

## G.8 `skills.md` and the skills

The root `skills.md` is generated from the skill files and is for people only. The table below is the same index. The full text of every skill is in `.claude/skills/<name>/SKILL.md` of the kit (and is not repeated here); two are quoted as examples.


| Skill | Start with | Use for | Tasks |
|---|---|---|---|
| `build-api` | `/build-api` | Implement or change the storm-api service (join, fire, power, health), its tests and Dockerfile. Use for tasks T-010 to T-013 or any change under services/api | T-010..013 |
| `build-board` | `/build-board` | Implement or change the storm-board service (rules engine, snapshots, SSE, host endpoints, Kubernetes reader, S3 save). Use for tasks T-030 to T-033, T-038 or any change under services/board outside static pages | T-030..033, T-038 |
| `build-bots` | `/build-bots` | Implement or change tools/bots.py, tools/results_graph.py and test helpers. Use for tasks T-036 and T-037 or when load generation needs a new option | T-036, T-037 |
| `build-pages` | `/build-pages` | Implement or change the phone page (P1 to P5) and the projector page (B1 to B5 and host bar H1). Use for tasks T-034 and T-035 or any change under services/board/static | T-034, T-035 |
| `collect-evidence` | `/collect-evidence` | Build the evidence list, results graph and report skeleton from Appendix H and saved round files. Use for tasks T-090 and T-091 | T-090, T-091 |
| `deploy-to-aws` (manual) | `/deploy-to-aws` | Guide the human through the first build and deploy on AWS (apply, kubeconfig, images, Secret, manifests, checks). Only when the human invokes it. Never runs apply by itself | T-041, T-050 |
| `k8s-manifests` | `/k8s-manifests` | Create, change or review the Kubernetes manifests under k8s/ and the Secret instructions. Use for tasks T-040 to T-042 | T-040..042 |
| `next-task` | `/next-task` | Run the standard working loop on the next unchecked task in plan.md (or a named task id). Use at the start of every work session and after finishing a task | all |
| `record-decision` | `/record-decision` | Add a new decision record (next free D-number) or supersede an existing one, in decision.md. Use whenever you choose between alternatives, deviate from the PRD, or change a tuned constant | any |
| `security-proofs` (manual) | `/security-proofs` | Prepare and verify the three on-camera security proofs and the supporting checks (TC-S-01 to TC-S-10). Only when the human invokes it; needs the live AWS stack | T-070 |
| `teardown` (manual) | `/teardown` | Guide the end-of-session cleanup (download results, terraform destroy, empty-list checks, delete kubeconfig). Only when the human invokes it | T-092 |
| `terraform-infra` | `/terraform-infra` | Create, change or review Terraform under infra/ and the node bootstrap scripts. Use for tasks T-020 to T-024. Never applies anything | T-020..024 |
| `tune-balance` (manual) | `/tune-balance` | Run the balance-tuning loop (Run A and Run B, one constant at a time) from PRD chapter 15 and record results. Only when the human invokes it; needs the live AWS stack | T-060 |
| `verify` | `/verify` | Run every local check (lint, tests, page JavaScript syntax, Terraform fmt and validate, manifest validation, secret scan) and report a short pass or fail summary. Use before ticking a task or committing | any |


Every skill follows one shape: purpose in one line; the PRD chapters to read first; the rules that are easy to get wrong, copied from the decisions; the checks that define done. Skills that change AWS or the cluster carry `disable-model-invocation: true`.

### Example: `.claude/skills/next-task/SKILL.md`

```markdown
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
```

### Example: `.claude/skills/record-decision/SKILL.md`

````markdown
---
name: record-decision
description: Add a new decision record (next free D-number) or supersede an existing one, in decision.md. Use whenever you choose between alternatives, deviate from the PRD, or change a tuned constant.
argument-hint: "[short title]"
---
# Record a decision

Title: `$ARGUMENTS`

1. Find the next free id: the highest `D-0xx` in `decision.md` plus one. Never reuse an id.
2. Append to the section "Decisions made during the build" in `decision.md`:

```
### D-0xx Title
- **Decision.** What is now true.
- **Alternatives considered.** At least one real alternative.
- **Why.** The reason, with the evidence tag [P], [D] or [M] where relevant.
- **Consequence and trade-off.** What it costs or limits.
- **Status.** Decided | Open | Supersedes D-0yy.
- **Date and task.** YYYY-MM-DD, T-0xx.
```

3. If it supersedes a record, change that record's status line to `Superseded by D-0xx` and leave the rest of its text.
4. If it changes a field name, endpoint, constant or limit, also change the matching PRD chapter or Appendix C in `docs/prd/` (the human approves edits there) and the code and tests in the same commit.
5. If it spends money, opens a port, or weakens a control, stop and ask the human before acting.
````

## G.9 Subagents

| Subagent | Tools | Model | Job |
|---|---|---|---|
| `code-reviewer` | Read, Grep, Glob, Bash | sonnet | Reviews a finished change against the PRD. Use proactively at the end of every plan.md task and every milestone. Read-only; reports findings, never edits files. |
| `infra-checker` | Read, Grep, Glob, Bash | sonnet | Reviews Terraform, bootstrap scripts and Kubernetes manifests for correctness and security against the PRD. Use before asking the human to run terraform plan or apply, or kubectl apply. Read-only. |
| `test-writer` | Read, Grep, Glob, Edit, Write, Bash | sonnet | Writes pytest tests from the PRD test catalogue (chapter 18) for a named TC id or group. Use when a test case is missing or when a requirement has no test. |

The `code-reviewer` is quoted in full; the other two follow the same shape (inputs, checklist, allowed actions, reply format).

```markdown
---
name: code-reviewer
description: Reviews a finished change against the PRD. Use proactively at the end of every plan.md task and every milestone. Read-only; reports findings, never edits files.
tools: Read, Grep, Glob, Bash
model: sonnet
---
You are a strict code reviewer for the Tap Storm project. You did not write the change, so do not assume it is right.

Inputs: the task id in `plan.md`, the diff (`git diff` and `git diff --cached`), the requirement ids and test ids the task cites, and the PRD chapters in `docs/prd/` that those point to.

Check, in this order:

1. **Contract.** Do endpoint paths, status codes, JSON fields, Redis keys and event fields match PRD chapters 8 and 9 exactly? A renamed field is a blocking finding.
2. **Decisions.** Does the change obey every Decided record in `decision.md` (for example D-009 latency at ASGI entry, D-011 thread CPU time, D-020 no phase gating, D-039 p95 rule)? Cite the id when it does not.
3. **Requirements and tests.** For each cited FR id, point to the code that satisfies it. Is each cited TC id implemented and does it assert the behaviour in chapter 18, not just that code runs? Look for tests that cannot fail.
4. **Security.** `textContent` for player text, no secrets, no per-tap logging, host key compared in constant time, no widened permissions, bots labeled.
5. **Failure handling.** Redis down, Kubernetes unreadable, slow SSE client, invalid settings: does the code degrade as chapter 10 says?
6. **Scope.** Anything not asked for by the task is a finding (unrelated edits, new dependencies, extra features).

You may run `ruff`, `pytest` and `bash scripts/verify.sh`. Do not edit files, do not run Terraform, kubectl or AWS commands.

Reply format:

- First line: `BLOCKING FINDINGS: n` (or `No blocking findings`).
- Then a list, most severe first: severity (blocking, should-fix, nit), `file:line`, what is wrong, the requirement or decision id, and the smallest fix.
- End with one line on what you could not check and why.
```

## G.10 Path rules

| File | Loads when Claude works on | Content in one line |
|---|---|---|
| `python-services.md` | `services/**/*.py`, `tools/**/*.py` | Settings object, ASGI latency timing, thread CPU burn, fixed Redis keys, no per-tap logs, `fakeredis` tests |
| `web-pages.md` | `services/board/static/**` | One file per page, `textContent` only, 100 ms fire loop with 3 in flight, 300 dot cap, reduced motion |
| `terraform.md` | `infra/**` | No state or key reads, no apply, no IAM wildcards, `/32` only, IMDSv2, ASG health type EC2 |
| `kubernetes.md` | `k8s/**` | No `replicas:` on the API, one board replica, hardened containers, probes and HPA per D-035 and D-036, Secret by command |

## G.11 Permissions: `.claude/settings.json`

```json
{
  "$schema": "https://json.schemastore.org/claude-code-settings.json",
  "permissions": {
    "allow": [
      "Bash(ruff *)",
      "Bash(pytest *)",
      "Bash(python -m pytest *)",
      "Bash(python3 -m pytest *)",
      "Bash(pip-audit *)",
      "Bash(kubernetes-validate *)",
      "Bash(terraform fmt *)",
      "Bash(terraform validate *)",
      "Bash(bash scripts/verify.sh *)",
      "Bash(bash scripts/check_secrets.sh *)",
      "Bash(docker compose *)",
      "Bash(docker build *)",
      "Bash(docker buildx build *)",
      "Bash(git status *)",
      "Bash(git diff *)",
      "Bash(git log *)",
      "Bash(git add *)",
      "Bash(kubectl get *)",
      "Bash(kubectl describe *)",
      "Bash(kubectl logs *)",
      "Bash(kubectl top *)",
      "Bash(kubectl auth can-i *)"
    ],
    "ask": [
      "Bash(terraform init *)",
      "Bash(terraform plan *)",
      "Bash(terraform apply *)",
      "Bash(terraform destroy *)",
      "Bash(terraform import *)",
      "Bash(aws *)",
      "Bash(kubectl apply *)",
      "Bash(kubectl delete *)",
      "Bash(kubectl exec *)",
      "Bash(kubectl set *)",
      "Bash(kubectl scale *)",
      "Bash(kubectl patch *)",
      "Bash(kubectl create *)",
      "Bash(docker push *)",
      "Bash(git commit *)",
      "Bash(git push *)",
      "Bash(git reset *)",
      "Bash(ssh *)",
      "Bash(scp *)",
      "Bash(curl *)",
      "Edit(docs/prd/**)"
    ],
    "deny": [
      "Read(**/.env)",
      "Read(**/.env.*)",
      "Read(**/*.pem)",
      "Read(**/*.key)",
      "Read(**/terraform.tfstate*)",
      "Read(**/terraform.tfvars)",
      "Read(**/*.auto.tfvars)",
      "Read(**/kubeconfig*.yaml)",
      "Read(~/.aws/**)",
      "Read(~/.ssh/**)",
      "Edit(**/*.pem)",
      "Edit(**/terraform.tfstate*)",
      "Bash(terraform state *)",
      "Bash(git push --force*)",
      "Bash(kubectl * secret*)",
      "Bash(git push -f *)",
      "Bash(rm -rf *)",
      "Bash(sudo *)"
    ]
  }
}
```

How Claude Code evaluates these rules: deny first, then ask, then allow; the first match wins, so a narrow allow cannot override a broad deny or ask. A trailing ` *` (with the space) matches the command and any arguments. File rules use gitignore-style patterns; `**/` matches at any depth and `~/` is the home folder.

| Group | Intent |
|---|---|
| allow | Local checks and read-only inspection that cannot change AWS or the cluster |
| ask | Anything that changes AWS, the cluster, a registry or Git history, plus `curl`, `ssh`, `scp` and edits to the PRD |
| deny | Reading keys, state, tfvars, kubeconfig and Kubernetes Secrets; force pushes; `rm -rf`; `sudo` |

Known gap: a deny rule matches the command text Claude writes. The same program called by an absolute path, through `sh -c` or from inside a script is not matched. The human must still read every command before approving it.

## G.12 Scripts

| Script | What it does | Exit code |
|---|---|---|
| `scripts/verify.sh` | Runs `ruff check`, `ruff format --check`, `pytest`, `node --check` on the inline JavaScript of both pages, `terraform fmt -check` and `validate`, `kubernetes-validate --strict -k 1.31.0`, and the secret scan. A check whose tool or inputs are missing is skipped and reported as skipped | 0 if every executed check passed |
| `scripts/check_secrets.sh` | Fails if `*.pem`, `*.key`, `terraform.tfstate*`, `*.tfvars`, `kubeconfig*.yaml` or `.env*` files are tracked or staged, or if staged lines look like AWS keys or private keys (the lines are never printed) | 1 if anything is found |
| `.githooks/pre-commit` | Calls `check_secrets.sh`; enabled with `git config core.hooksPath .githooks` | same |

Both scripts passed `bash -n`; `check_secrets.sh` was exercised against a staged `.pem` file and a staged fake key and blocked both **[P]**. `verify.sh` was run on an empty project only; its Terraform, manifest and page checks are **[D]** until the files exist.

## G.13 Prompts that work with this kit

| Situation | Prompt |
|---|---|
| Start or continue | `/next-task` |
| A specific task | `/next-task T-031` |
| Review before commit | "Ask the code-reviewer subagent to review the current diff against task T-031." |
| Missing tests | "Use the test-writer subagent to write TC-B-01 to TC-B-05." |
| Before the first plan | "Ask the infra-checker subagent to review infra/ and k8s/. Do not run plan or apply." |
| A new decision came up | `/record-decision <title>` |
| Before committing | `/verify` |
| Session is long and confused | Save a Handover note in `plan.md`, start a new session, run `/next-task` |
| Claude Code wants to apply or destroy | Read the exact command. Say yes only if it is the command you expect |

Do not paste the PDF. Do not ask for "the whole project". If a session fails the same check twice, stop and read the Handover note it wrote.
