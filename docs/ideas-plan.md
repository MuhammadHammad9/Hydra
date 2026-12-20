# Three parallel ideas (2026-12-20)

Built while the AWS stack and Docker wait on the humans. Nothing here is applied to AWS or deployed; every piece is code, Terraform or docs that local checks can prove. Source of the ideas: `docs/course-alignment.md` (ideas 2, 3, 4, 6 and a new simulator idea), plus web research by each builder.

The story they tell together: **a flash sale on the cloud.** The crowd is the traffic spike. The cloud reacts with two loops (pods, machines). A, B and C each show one more thing a real operator does with that: watch it (A), measure recovery when something breaks (B), and predict it before paying for it (C).

## Ownership (no two builders touch the same file)

| Idea | Builder owns | Must not touch |
|---|---|---|
| A Observability and storage lifecycle | `infra/*.tf` (not the lock file unless a provider is added: none may be), a new section 8C in `docs/ops/runbook.md`, `tools/tests/test_infra_static.py` (new) | `services/`, other tools, `decision.md`, `plan.md`, `docs/features.md` |
| B Incident timeline (MTTD / MTTR) | `services/board/app.py`, `services/board/board_cluster.py`, `services/board/static/board.html`, `services/board/static/admin.html`, new tests under `services/board/tests/` | `infra/`, `tools/`, `decision.md`, `plan.md`, `docs/features.md` |
| C Flash-sale simulator | `tools/flash_sim.py` (new), `tools/tests/test_flash_sim.py` (new), `docs/simulator.md` (new); may import from `tools/capacity_model.py` but not change its behaviour | `services/`, `infra/`, `decision.md`, `plan.md`, `docs/features.md` |

Each builder writes its decision record draft to `docs/proposals/<id>.md` in the format of `decision.md` (Decision, Alternatives considered, Why, Consequence and trade-off, Status, Date and task). The lead merges the drafts into `decision.md` and `plan.md` afterwards. Ids: **A = D-062, B = D-063, C = D-064.** Task ids: A = T-046, B = T-047, C = T-048.

## Shared contracts

### B adds to the board (snapshot and saved result)

- Snapshot field `incidents`: a list of at most 5 objects, newest first, each:
  `{"id": int, "kind": "node_lost" | "pod_restart", "target": "<short name>", "lost_at": epoch_s, "detected_at": epoch_s | null, "recovered_at": epoch_s | null, "mttd_s": float | null, "mttr_s": float | null, "state": "open" | "recovered"}`.
  `target` is a node short name or a pod name, never a player id. The snapshot must stay under 8 KB (TC-B-14).
- Saved result (`result_object`, `schema_version` stays 1, fields only added): `incidents` (same shape, all of the round, at most 20) and `scaling_timeline`: a list of `[t_s_since_start, ready_pods, desired_pods, ready_nodes]`, one row per second at most, at most 400 rows.
- Definitions used by everyone: **MTTD** = from the last moment the target was seen healthy to the moment the board saw it unhealthy. **MTTR** = from that last healthy moment to the moment capacity was back (a replacement node Ready, or the pod Ready again).

### C reads

- A saved round file (`results/round-*.json`, schema in `services/board/app.py` `result_object`): `p95_ms_over_time`, `settings`, `peak_ready_pods`, and `scaling_timeline` when present (older files lack it).
- The tuning log format of `evidence/T-060-tune-set1.log` (lines `t=  55 battle p95=623 breach=0.58 pods=2` and `RESULT ...`).

### A watches

- ALB metrics (`AWS/ApplicationELB`: `TargetResponseTime` p95, `RequestCount`, `HealthyHostCount`, `UnHealthyHostCount`, `HTTPCode_Target_5XX_Count`), ASG (`AWS/AutoScaling` `GroupInServiceInstances`, needs group metrics collection enabled), EC2 CPU by ASG, and the season Lambda (`AWS/Lambda` `Invocations`, `Errors`, `Duration`).
- Alarm names start with `${var.project_name}-` so the runbook's empty-list checks can find them.

## Rules for all three

- Read `AGENTS.md` and `decision.md`. No secrets read or printed, no `terraform apply`, no `kubectl`, no `docker push`, no AWS writes, no commits, no `git push`.
- Keep logs quiet (no per-tap logging), use `textContent` for anything a player typed, label bots.
- Add tests; run `bash scripts/verify.sh` at the end (the API timing test TC-A-01 can fail on this busy laptop: report it, do not change it).
- Use the web for one to three sources about how real operators do this (AWS docs, SRE practice, published incident reports). Cite them in the proposal.
