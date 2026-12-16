# Report outline: Tap Storm (T-091)

Status: outline only. The text is not written. Sections follow PRD Appendix H.6.

Rules:
- Every number in sections 6 to 9 comes from `plan.md` Measurements or a saved file. Where this outline says **not measured**, keep those words until a value exists, or call the figure an estimate.
- E-ids are evidence files listed in `docs/evidence.md`. `[slot E-xx]` marks where the figure goes. None are collected yet.
- The repository is public (D-048): redact as `docs/evidence.md` says before adding any image.
- Both students must be able to explain every section.

## 1. Abstract (150 words)
Problem, solution, result. Source: PRD ch 1. Result: **not measured** (write after T-060, T-061 and T-080).

## 2. Objectives
| Goal | Success measure (PRD 1.4) | Result |
|---|---|---|
| G1 understandable | First-time player fires within 30 s (TC-E-02) | not measured |
| G2 cloud reacts | Ready pods 2 to at least 6 within 90 s (TC-L-01) | not measured |
| G3 close game | Each side wins at least 3 of 10 (TC-L-04) | not measured [slot E-18] |
| G4 both loops | Pods scale and a new worker joins (TC-L-06, TC-L-07) | not measured [slot E-09] |
| G5 security on camera | TC-S-01 to TC-S-03 | not run |
| G6 reproducible | Rebuild in under 25 minutes (TC-I-01) | not measured |
| G7 cost | Under 15 USD per day, nothing left running (TC-I-09) | not measured |

## 3. Course mapping
Copy the units and one line each from PRD Appendix F.1. Say that the Google Cloud week is discussed, not built.

## 4. Architecture
PRD ch 7: Figure 7.1 (`docs/prd/img/fig_context.svg`), 7.2 (`fig_deploy.svg`), 7.3 (`fig_sequence.svg`), 7.4 (`fig_loops.svg`).

## 5. Implementation
- Terraform (PRD ch 13): [slot E-01] plan summary, [slot E-02] outputs. So far only: 27 to add, read-only plan, 2026-12-16, not applied.
- Kubernetes (ch 14): [slot E-03] nodes, [slot E-04] pod spread, [slot E-06] target health.
- Application (ch 9 to 11) and bots (ch 12).
- Changes from the PRD: D-042, D-045, D-046, D-047, D-049 (`decision.md`).

## 6. Scaling behaviour
| Quantity | Value |
|---|---|
| Time from start to first HPA scale-up | not measured |
| Time from start to a new ready pod | not measured |
| Peak pods, Run A | not measured |
| p95 at 60 s, Run A | not measured |
| Run B: players won of 4 | not measured |
| Final WORK_MS / HEAVY_MULT / THRESHOLD_MS / BREACH_SECONDS | not measured (starting values 50 / 5 / 500 / 20, D-038) |
| Pending pods in the finale | not measured |
| Time until the new worker is Ready | not measured (PRD 15.4 estimate 5 to 6 min [M]) |
| Time until scale-in of the worker | not measured |

[slot E-07] board screenshots, [slot E-08] HPA decisions, [slot E-09] ASG activity, [slot E-10] CloudWatch alarm, [slot E-11] round JSON and graph.

The graph is made from a saved round (needs matplotlib from `tools/requirements.txt`). Save the round with the host button before destroying, download it, then in PowerShell from the repository root:

```
aws s3 cp "s3://<BUCKET>/results/<FILE>.json" results\
New-Item -ItemType Directory -Force evidence | Out-Null
.\.venv\Scripts\python.exe tools\results_graph.py results\<FILE>.json --out evidence\E-11-p95.png
```

`results/` and `evidence/` are git-ignored.

## 7. Security
Controls (PRD 16.2), threat table (16.3), three proofs (16.4): [slot E-12], [slot E-13], [slot E-14], plus [slot E-15] security groups and [slot E-16] IAM policy. All three proofs: not run. State T5 (node-wide role) and T12 (pods can reach instance metadata, including the k3s join token) plainly.

## 8. Testing
- Strategy: PRD ch 18.
- Local: 150 tests passed on 2026-12-16 (fakeredis and moto, not a real cluster). Re-run and replace with the final count. [slot E-17]
- Local Compose: one round with 5 bots at 8 taps per second, players won (`plan.md` T-037). A local result, not evidence about AWS.
- Platform, load and security tests on AWS: not run.
- Rehearsal table: not run. [slot E-18]

## 9. Cost and cleanup
Planning estimate (D-053, for `t3.small` in us-east-1, list prices not re-checked): about 0.10 USD per hour with one worker, about 0.16 with three. The PRD's 0.14 and 0.24 were for `t3.medium`. Measured rate: not measured. Total project cost: not measured. [slot E-05] budget alarm, [slot E-19] destroy output and empty lists, [slot E-21] Billing page.

## 10. Limitations and future work
PRD 3.4 and 20.3, and the table of shortcuts in `docs/viva.md` section 2: single control plane, HTTP only, one Redis without persistence, one board replica, node-wide role, public subnets, CPU-based machine scaling. Say what stayed untested at hand-in.

## 11. Team contribution
| Area (PRD ch 19) | Student | What they did and reviewed |
|---|---|---|
| Cloud operator (A) | [name] | [fill in] |
| Application developer (B) | [name] | [fill in] |

State how coding agents were used (the repository ships their instruction files), following the course rule.

## Appendices
Evidence E-01 to E-21 in order (`docs/evidence.md`).
