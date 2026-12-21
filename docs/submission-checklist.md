# Submission checklist (2026-12-21)

Written when the stack was destroyed. Later the same day it was rebuilt for the report and is running again: destroy it when you are done (runbook section 9). Task ids are from `plan.md`; evidence ids are from its tracker.

## Done and checked

- **Code:** both services, the bots, the season Lambda and the tools. All tests, ruff, manifest validation, `terraform fmt`/`validate`, the dependency audit (no known vulnerabilities) and the secret scan pass.
- **AWS:** built, played and tuned.
  - Final images: `storm-api:1.3`, `storm-board:1.3.6` (also used by `storm-bots`).
  - Rounds are 15 s of warm-up and 60 s of battle. Balance with 5 bots: cloud 3 of 3 without power-ups, players 4 of 4 with them. Two power-ups at once: the cloud won.
- **Finale (both loops):** 9 Pending pods, a new worker, 20 pods on 4 nodes. No 500/502/504 answers from Traefik for taps over 39,043 taps; 103 client-side timeouts.
- **Self-healing:**
  - Pod: replaced in 12.8 s.
  - Worker: replacement Ready in at most 86 s; the round survived.
  - Redis and board restarts: recovered within seconds.
- **Security:**
  - S3 least privilege, NetworkPolicy, admin login and lockout per visitor (D-073), ports, container hardening, IMDSv2 and the public access block were all checked on AWS.
  - Nothing secret is tracked in Git.
- **Teardown:** 42 resources destroyed. Every empty-list check returns `[]` (`evidence/final-2026-12-21/E-19-*`).
- **GitHub:** `main` holds all of this and is clean.

## Missing: only the students can do these

| # | What | Task | Why it matters |
|---|---|---|---|
| 1 | **Secure GitHub.** Revoke tokens, SSH keys and sessions; turn on 2FA; delete branch `claude/gracious-wozniak-mqbr94` (malware); check your other repositories. | SECURITY note in `plan.md` | The account was used to push a backdoor |
| 2 | Play rounds with real phones and 2 to 4 real people; first-time player joins and fires within 30 s | T-050, T-080 (TC-E-02, TC-L-04) | Goal G1 and G3; the Rehearsal log is empty |
| 3 | Demo video: watch `video/out/tap-storm-demo.mp4` (local file, kept out of Git) end to end; swap in a human voice if the course expects one | T-081, T-082 (E-20) | Rendered 2026-12-21: 7 min 19 s, 13 sections, voice-over (synthetic neural voice), subtitles and music. Source in `video/` |
| 4 | Film the three security proofs | T-070 (E-12, E-13, E-14) | The proofs passed, but nothing is filmed |
| 5 | Read the report (`docs/report/Tap-Storm-Report.pdf`), add your roll numbers on the cover, check the second student's name | T-091 | Written on 21 Dec from the measured numbers, with diagrams and live screenshots |
| 6 | Fill the viva answers with the measured numbers and hold a mock viva both ways | T-083 | `docs/viva.md` has the numbers table filled; answer text is from 2026-12-16 |
| 7 | Screenshots: board in lobby, battle, Pending pods, over (E-07); budget alarm (E-05); target health (E-06); TargetTracking alarm (E-10) | E-05, E-06, E-07, E-10 | Need a running stack for E-06, E-07 and E-10 |
| 8 | Billing page after a day: total cost | T-092 (E-21) | `plan.md` Measurements, last row |
| 9 | Decide which image size counts for T-013 and T-038 (board 289 MB by `docker image inspect`, 221 MB unpacked; limit 250) | T-013, T-038 | Open question in `plan.md` |
| 10 | Cold read of both pages by someone who did not write them | T-039 | Accessibility checklist |
| 11 | Delete the AWS IAM user's access key (or narrow it) when grading ends; delete `infra/kubeconfig.yaml` (points at a server that no longer exists) | T-092, T-093 | Hygiene |

## Missing: needs the stack again (about $0.10 per hour while it runs)

Rebuild with runbook sections 2 to 3. That covers `terraform apply`, the Secret and `kubectl apply -f k8s/`, plus step 8b: `kubectl apply -f k8s/system/traefik-config.yaml`. Then:

- **Timed rebuild from the runbook only** (TC-E-05, under 25 min) and destroy again (T-092).
- **Not measured:**
  - End-to-end dot delay (slow-motion phone video).
  - Board CPU with 100 projector streams (`tools/sse_load.py` with `STORM_HOST_KEY` set).
  - TC-K-09 (SSE through the ALB, about 4 frames per second).
- Items 2, 3, 4 and 7 above.

## Known limits to say in the report and viva

- `/api/health` p99 under load is 181 ms against a 50 ms target. Median is 41 ms, and no probe failed (T-051).
- When a worker dies, taps hang for about 45 s until Kubernetes marks the node NotReady (D-071).
- Scale-in of the extra workers took 18 to 19 min (TC-L-08 expects 10 to 15).
- The ALB counted 67 target 5XX in the last finale that Traefik did not record; the cause was not found.
- Shortcuts already chosen and documented:
  - One k3s server, plain HTTP, one Redis without persistence, a node-wide IAM role (PRD 3.4).
  - The k3s join token is readable from pods through instance metadata (risk T12).
- `docs/next-steps.md` is the plan from 2026-12-16 and is now history. Its steps were built (D-061 to D-073).
