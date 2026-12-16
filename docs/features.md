# Feature register: Tap Storm

Every feature of the product in one place: what it is, which PRD requirements define it, which `plan.md` task builds it, and which test proves it. The source of truth for behaviour is still the PRD (`docs/prd/`); this file is the map.

How to read a row: **Requirements** are ids from PRD chapters 5 and 6; **Built in** are task ids in `plan.md`; **Proven by** are test ids from PRD chapter 18. `python scripts/check_plan_coverage.py` fails if any FR or NFR is missing from this file or if a task id here does not exist in `plan.md`.

Phase key: M0 repo and tools, M1 API, M2 Terraform, M3 board, pages, bots, compose, M4 manifests and deploy, M5 first game on AWS, M6 tuning and finale, M7 security proofs, M8 rehearsal and video, M9 report and teardown.

## 1. Game rules (PRD chapter 4)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-G01 | Four-phase round: LOBBY, WARMUP (45 s), BATTLE, OVER (150 s total), owned by the board | FR-G-01, FR-G-02 | T-030 | TC-B-02 |
| F-G02 | Every balance constant is an environment variable (round, grace, breach, threshold, work, multiplier) | FR-G-12 | T-030, T-060 | TC-B-02 |
| F-G03 | Players win when p95 is at or above the threshold for 20 s in a row during BATTLE; the breach counter resets on any dip or on an undefined p95 | FR-G-03, FR-G-05 | T-030 | TC-B-03, TC-B-04 |
| F-G04 | Cloud wins when the clock runs out without a completed breach; players win if both would end on one tick | FR-G-04 | T-030 | TC-B-05 |
| F-G05 | p95 over the last 10 s, nearest rank, at least 5 samples | FR-G-06 | T-030 | TC-B-01 |
| F-G06 | Scoring: 1 point per tap, 5 while the power-up is active | FR-G-07 | T-011 | TC-A-12 |
| F-G07 | One power-up per player per round, lasting 10 s, re-enabled by a new round id | FR-G-08 | T-012 | TC-A-09, TC-A-15 |
| F-G08 | Starting a round increments the round id and clears all scores | FR-G-09 | T-033 | TC-B-07 |
| F-G09 | Leaderboard freezes at OVER and stays frozen until the next Start | FR-G-10 | T-033 | TC-B-06 |
| F-G10 | Peak ready pods and peak requests per second tracked per round and saved | FR-G-11 | T-031, T-033 | TC-B-13 |
| F-G11 | Winner banner for 8 s, then the summary card | FR-G-13 | T-034, T-035 | TC-U-09 |
| F-G12 | Taps are never refused by phase, so lobby practice and the long finale both produce load | FR-G-14 | T-011, T-033 | TC-A-04, TC-B-06 |

## 2. Player phone page `/play` (screens P1 to P5)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-P01 | Opens without installation on current mobile Chrome and Safari | FR-P-01 | T-034 | TC-U-01 |
| F-P02 | Join screen P1: name only (16 characters), server errors inline, "bots are labeled" notice | FR-P-02 | T-034 | TC-U-01 |
| F-P03 | Player remembered in `localStorage`, reused on reload | FR-P-03 | T-034 | TC-U-02 |
| F-P04 | Waiting room P2; page polls `/lite` every 2 s for phase, time, winner, p95 (D-042) | FR-P-04, FR-P-05 | T-034 | TC-U-03 |
| F-P05 | Hold-to-fire: one request per 100 ms, at most 3 in flight, stops within 100 ms, disabled outside WARMUP and BATTLE, no context menu or zoom on the button | FR-P-06, FR-P-07, FR-P-08, FR-P-14 | T-034 | TC-U-03, TC-U-04 |
| F-P06 | Score, rank and current cloud p95 (live rank and gap from `/lite` with `X-Player`, D-058) | FR-P-09 | T-034, T-044 | TC-U-05 |
| F-P07 | Power-up button with a 10 s countdown, disabled until the round id changes | FR-P-10 | T-034 | TC-U-06 |
| F-P08 | Removed screen P5 on HTTP 403 or after Reset players | FR-P-11 | T-034 | TC-U-07 |
| F-P09 | Offline banner after 10 s without a response; retries without losing the player | FR-P-12 | T-034 | TC-U-08 |
| F-P10 | Screen wake lock while playing, where supported | FR-P-13 | T-034, T-039 | TC-U-10 |
| F-P11 | Result screen P4 with winner banner and leaderboard (podium, awards and badges from `/lite`, D-058) | FR-G-13 | T-034, T-044 | TC-U-09 |

## 3. Projector board `/board` (screens B1 to B5)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-B01 | Renders at 1920x1080 and 1280x720 without scrolling, legible from 8 m | FR-B-01 | T-035, T-039 | TC-U-11 |
| F-B02 | Header: phase, time left, p95, requests per second, ready/desired pods, cost | FR-B-02 | T-035 | TC-U-11 |
| F-B03 | Breach bar: progress toward 20 s, empty outside BATTLE | FR-B-03 | T-035 | TC-U-12 |
| F-B04 | QR code and join URL in the lobby (`/qr.svg`, `/info`) | FR-B-04 | T-031, T-035, T-050 | TC-B-10, TC-B-11, TC-U-11 |
| F-B05 | One column per node, one box per pod with state Ready, Starting, Pending or Terminating | FR-B-05 | T-032, T-035 | TC-U-13 |
| F-B06 | Every served request flies as a dot from the Internet strip to its pod; at most 300 dots in the DOM | FR-B-06, FR-B-15 | T-035 | TC-U-14 |
| F-B07 | A new worker appears as a new column within 4 s of becoming Ready | FR-B-07 | T-035, T-061 | TC-L-07 |
| F-B08 | Pending pods drawn distinctly, with the Kubernetes reason (for example insufficient CPU) | FR-B-08 | T-032, T-035, T-061 | TC-L-06 |
| F-B09 | Top 5 leaderboard with BOT labels | FR-B-09 | T-035 | TC-U-15 |
| F-B10 | 60 s p95 sparkline with the threshold line | FR-B-10 | T-035 | TC-U-15 |
| F-B11 | HPA line: current, desired, min, max, CPU percent | FR-B-11 | T-035 | TC-U-13 |
| F-B12 | One EventSource stream; reconnects after 2 s | FR-B-12 | T-031, T-035 | TC-U-16 |
| F-B13 | Degraded banner when Redis or Kubernetes reads fail; the page keeps updating | FR-B-13 | T-032, T-035 | TC-B-12 |
| F-B14 | Respects `prefers-reduced-motion` (pulses replace flights) | FR-B-14 | T-035, T-039 | TC-U-17 |
| F-B15 | Keyboard: F toggles fullscreen, H hides the host bar | FR-B-16 | T-035, T-039 | TC-U-18 |

## 4. Host controls (host bar H1, `/host/*`)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-H01 | Start round | FR-H-01 | T-033 | TC-B-07 |
| F-H02 | Reset round (back to LOBBY, players kept) | FR-H-02 | T-033 | TC-B-07 |
| F-H03 | Reset players, with a confirm dialog in the UI | FR-H-03, FR-H-08 | T-033, T-035 | TC-B-07, TC-U-19 |
| F-H04 | Save results to S3 and show the path | FR-H-04 | T-033 | TC-B-13 |
| F-H05 | Host bar only with an admin session (D-056, was `?key=`); buttons enabled by phase | FR-H-05 | T-035, T-044 | TC-U-19 |
| F-H06 | No admin session, wrong or missing key gives 403 (constant-time compare); key and password hash come from a Secret and are never logged (D-056) | FR-H-06, FR-H-07 | T-033, T-044 | TC-S-03, TC-S-04 |

## 5. API behaviour (`storm-api`)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-A01 | `GET /api/health` answers in under 50 ms even when every thread is busy | FR-A-01 | T-010 | TC-A-01 |
| F-A02 | `POST /api/join`: sanitise the name, create id and colour, 503 when full | FR-A-02, FR-A-03 | T-010 | TC-A-02, TC-A-03 |
| F-A03 | `POST /api/fire` burns CPU on the thread clock | FR-A-04 | T-011 | TC-A-04 |
| F-A04 | Fire validation: 403 for unknown player, 422 without `X-Player`; 30 s player cache | FR-A-05, FR-A-11 | T-011 | TC-A-06, TC-A-07 |
| F-A05 | Rate limit of 12 per second per player, then 429 | FR-A-06 | T-011 | TC-A-08 |
| F-A06 | Score and event written in one pipeline; at most 2 Redis round trips per tap | FR-A-07 | T-011 | TC-A-11, TC-A-12 |
| F-A07 | Latency measured from ASGI entry, including thread-pool queueing | FR-A-08 | T-011 | TC-A-13 |
| F-A08 | `POST /api/power`: 409 on second use in a round, 403 for unknown player | FR-A-09 | T-012 | TC-A-09, TC-A-10 |
| F-A09 | Every response is JSON with a stable shape | FR-A-10 | T-010 | TC-A-14 |
| F-A10 | All tuning read from environment variables at start-up; invalid values crash loudly | FR-A-12 | T-010 | TC-A-04 |
| F-A11 | One log line at start-up and per error, never per tap | FR-A-13 | T-011, T-051 | TC-K-12 |
| F-A12 | Pod and node names from the downward API | FR-A-14 | T-010, T-041 | TC-K-04 |

## 6. Bots and load tools

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-T01 | `tools/bots.py` with `--url --bots --rate --duration --max-in-flight --power --tag --seed` | FR-T-01 | T-036 | TC-T-01 |
| F-T02 | Every bot is labeled `BOT-<tag>-NN`, uses only the public API, with a random tag per run | FR-T-02, FR-T-03, FR-T-08 | T-036, T-081 | TC-T-02 |
| F-T03 | Summary every 5 s; clean stop on Ctrl+C with totals | FR-T-04, FR-T-06 | T-036 | TC-T-03 |
| F-T04 | `--power`: each bot uses its power-up once at a random moment | FR-T-05 | T-036 | TC-T-04 |
| F-T05 | 100 bots at 2 requests per second from one laptop without client-side errors | FR-T-07 | T-036, T-061 | TC-L-10 |
| F-T06 | Capacity model script for the first balance guess (illustrative only) | NFR-PF-08 | T-060 | TC-L-02 |

## 7. Infrastructure (Terraform on AWS)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-I01 | One `terraform apply` creates every resource (33 with the season Lambda of D-060, 27 without it, 24 with an existing profile) | FR-I-01 | T-024 | TC-I-01 |
| F-I02 | Availability zones chosen only from those offering the instance type | FR-I-02 | T-020, T-024 | TC-I-02 |
| F-I03 | Security-group layering: port 80 only from the ALB, 22 and 6443 only from one /32 | FR-I-03 | T-021 | TC-I-03 |
| F-I04 | IMDSv2 required with hop limit 2 on every instance | FR-I-04 | T-022 | TC-I-04 |
| F-I05 | One fixed k3s server plus a worker ASG (min 1, desired 1, max 3) with CPU target tracking at 60 percent | FR-I-05, FR-I-06 | T-023 | TC-I-05 |
| F-I06 | ALB health-checks `/api/health`, idle timeout 120 s | FR-I-07 | T-022 | TC-I-06 |
| F-I07 | Private S3 bucket with random suffix and `force_destroy` | FR-I-08 | T-021 | TC-I-07 |
| F-I08 | Node role may only `s3:PutObject` on `results/*`; skipped when `existing_instance_profile` is set | FR-I-09, FR-I-11 | T-021 | TC-S-01, TC-I-10 |
| F-I09 | Outputs: URLs, server IP, ssh command, bucket, ASG name, kubeconfig commands | FR-I-10 | T-023 | TC-I-08 |
| F-I10 | `terraform destroy` removes everything; empty-list checks prove it | FR-I-12 | T-024, T-092 | TC-I-09 |

## 8. Kubernetes (k3s)

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-K01 | Namespace `storm`; one Redis pod, no persistence, readiness probe | FR-K-01, FR-K-02 | T-040, T-041 | TC-K-01 |
| F-K02 | API Deployment without `replicas:`, request 250m, limit 500m | FR-K-03, FR-K-04 | T-040 | TC-K-02 |
| F-K03 | HPA: 50 percent CPU, min 2, max 10, behaviour per D-035 | FR-K-05 | T-040, T-060 | TC-K-05, TC-K-06 |
| F-K04 | Topology spread of API pods across nodes (ScheduleAnyway) | FR-K-06 | T-040, T-041 | TC-K-03 |
| F-K05 | Tolerant probes so busy pods are not killed (D-036) | FR-K-07 | T-040, T-060 | TC-K-07 |
| F-K06 | Board: one replica, ServiceAccount reading pods, HPAs and nodes only | FR-K-08 | T-040, T-051 | TC-K-08 |
| F-K07 | Ingress: `/api` to the API, everything else to the board | FR-K-09 | T-040, T-041 | TC-K-09 |
| F-K08 | NetworkPolicy: only API and board pods reach Redis on 6379 | FR-K-10 | T-040, T-070 | TC-S-02 |
| F-K09 | Host key is a Secret created by command, never a file | FR-K-11 | T-040, T-041 | TC-S-04 |
| F-K10 | Hardened containers: uid 10001, read-only root, no capabilities, no API token mount | FR-K-12, FR-K-13 | T-013, T-038, T-040 | TC-S-06 |
| F-K11 | Pending pods reschedule on a new node with no manual action | FR-K-14 | T-041, T-061 | TC-L-07 |

## 9. Security

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-S01 | Proof 1: pod cannot list the bucket (AccessDenied) but Save works | FR-S-01 | T-070 | TC-S-01 |
| F-S02 | Proof 2: NetworkPolicy blocks a probe pod from Redis | FR-S-02 | T-070 | TC-S-02 |
| F-S03 | Proof 3: `/host/*` returns 403 without an admin session or the key (D-056) | FR-S-03 | T-033, T-044, T-070 | TC-S-03 |
| F-S04 | No `.pem`, state, tfvars, kubeconfig, AWS key or host key ever committed (hook plus scan) | FR-S-04 | T-001, T-043, T-071, T-093 | TC-S-04 |
| F-S05 | SSH and the Kubernetes API open only to one /32 | FR-S-05 | T-021, T-071 | TC-S-05 |
| F-S06 | S3 public access fully blocked | FR-S-06 | T-021, T-071 | TC-S-08 |
| F-S07 | Player strings escaped on render (`textContent`, never `innerHTML`) | FR-S-07 | T-034, T-035, T-071 | TC-U-20 |
| F-S08 | Request bodies over 1 KB rejected | FR-S-08 | T-010 | TC-A-14 |
| F-S09 | No personal data beyond a display name | FR-S-09 | T-010, T-033, T-071 | TC-S-09 |
| F-S10 | Pinned dependencies scanned with `pip-audit` before the first AWS deploy | FR-S-10 | T-043, T-071 | TC-S-10 |

## 10. Results

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-R01 | Saved result is JSON matching schema 8.6, key `results/round-<id>-<epoch>.json`, with p95 over time | FR-R-01, FR-R-02, FR-R-03 | T-033 | TC-B-13 |
| F-R02 | Saving before OVER returns 409 with a clear message | FR-R-04 | T-033 | TC-B-13 |
| F-R03 | `tools/results_graph.py` draws p95 over time from the JSON | FR-R-05 | T-036, T-090 | TC-E-06 |

## 11. Quality attributes (PRD chapter 6)

| ID | Target | Built in | Proven by |
|---|---|---|---|
| NFR-PF-01 | `/api/health` p99 under 50 ms while threads burn CPU [M] | T-010, T-051 | TC-A-01 |
| NFR-PF-02 | Normal tap 50 to 80 ms on an idle pod [M] | T-011, T-051 | TC-A-04 |
| NFR-PF-03 | Snapshot every 250 ms, jitter under 100 ms | T-031 | TC-B-08 |
| NFR-PF-04 | Tap to dot under 1.5 s [M] | T-051, T-090 | TC-U-14 |
| NFR-PF-05 | Snapshot under 8 KB, at most 60 dots | T-031 | TC-B-14 |
| NFR-PF-06 | At most 2 Redis round trips per tap | T-011 | TC-A-11 |
| NFR-PF-07 | 100 bots x 2 req/s for 10 minutes with no 5xx outside pod churn | T-061 | TC-L-10 |
| NFR-PF-08 | Start to a new ready pod in 25 to 60 s [M] | T-051, T-060 | TC-L-01 |
| NFR-PF-09 | Worker alarm to node Ready about 5 to 6 minutes [M] | T-061 | TC-L-07 |
| NFR-PF-10 | Board CPU under 300m with 100 SSE clients [M] | T-031, T-051 | TC-B-15 |
| NFR-AV-01 | Loss of one API pod: no failed tap beyond those in flight | T-063 | TC-K-10 |
| NFR-AV-02 | Loss of one worker: ALB stops routing within about 20 s | T-062 | TC-K-11 |
| NFR-AV-03 | Redis restart: board resubscribes within 1 s | T-032, T-063 | TC-B-12 |
| NFR-AV-04 | Board restart: pages reconnect within 4 s, round resets (D-010) | T-032, T-063 | TC-U-16 |
| NFR-AV-05 | Single control-plane node accepted (D-003); stated in report and viva | T-083, T-091 | n/a |
| NFR-AV-06 | A recorded fallback video exists before the live demo | T-081, T-082, T-084 | TC-E-04 |
| NFR-SC-01 | No credentials on any server or in any image | T-021, T-071 | TC-I-04 |
| NFR-SC-02 | Least privilege in IAM, RBAC, security groups, NetworkPolicy | T-021, T-040, T-071 | TC-S-01, TC-S-02 |
| NFR-SC-03 | Secrets never in Git; state files treated as secrets | T-001, T-043, T-071, T-093 | TC-S-04 |
| NFR-SC-04 | Containers hardened (FR-K-12) | T-013, T-038, T-040, T-071 | TC-S-06 |
| NFR-SC-05 | Public surface is exactly ALB port 80 plus SSH and 6443 from one IP | T-071 | TC-S-05 |
| NFR-UX-01 | Scan to first tap under 30 s | T-034, T-039, T-080 | TC-E-02 |
| NFR-UX-02 | Fire button at least 40 percent of viewport width and 150 px | T-034, T-039 | TC-U-04 |
| NFR-UX-03 | Touch targets at least 44 x 44 px | T-034, T-039 | TC-U-01 |
| NFR-UX-04 | Text contrast at least 4.5:1 | T-034, T-035, T-039 | TC-U-11 |
| NFR-UX-05 | Colour is never the only signal | T-034, T-035, T-039 | TC-U-13 |
| NFR-UX-06 | Projector body text at least 18 px, headline metrics 32 px at 1920 wide | T-035, T-039 | TC-U-11 |
| NFR-UX-07 | Respect `prefers-reduced-motion` | T-035, T-039 | TC-U-17 |
| NFR-UX-08 | Phones: iOS Safari 16+, Android Chrome 110+ | T-034, T-039 | TC-U-01 |
| NFR-UX-09 | Projector browsers: Chrome or Edge latest, Firefox latest | T-035, T-039 | TC-U-11 |
| NFR-UX-10 | English UI, no text embedded in images | T-035, T-039 | TC-U-11 |
| NFR-MT-01 | Each service one Python file under 500 lines plus settings | T-010, T-030 | review |
| NFR-MT-02 | Every tunable is an environment variable with a documented default | T-010 | TC-A-04 |
| NFR-MT-03 | Dependencies pinned with exact versions | T-013, T-038 | TC-S-10 |
| NFR-MT-04 | ruff format and check; `node --check` on page JavaScript | T-001 | `verify.sh` |
| NFR-MT-05 | Builds on Windows, macOS and Linux with the Appendix H commands | T-001, T-002, T-037 | TC-E-01 |
| NFR-MT-06 | `terraform fmt -check`, `validate`, manifest validation pass | T-020, T-040 | `verify.sh` |
| NFR-CO-01 | Running cost about $0.14 per hour with 1 worker, at most $0.24 with 3 (PRD figure for `t3.medium`; D-053 estimates $0.10 and $0.16 for `t3.small`) | T-024, T-091 | TC-I-01 |
| NFR-CO-02 | Budget alarm created before the first apply | T-002 | E-05 |
| NFR-CO-03 | Every session ends with destroy and the empty-list checks | T-024, T-042, T-092 | TC-I-09 |
| NFR-CO-04 | Alarm emails at $5; a forgotten week costs about $24 | T-002, T-042, T-092 | E-05 |

## 12. Screens

| Screen | What it shows | Built in | Proven by |
|---|---|---|---|
| P1 Join | Name field, join button, bots notice | T-034 | TC-U-01 |
| P2 Waiting room | Player count, how to win, disabled button | T-034 | TC-U-03 |
| P3 Play | Fire button, power-up, breach text, stats | T-034 | TC-U-04, TC-U-06 |
| P4 Result | Winner banner and leaderboard | T-034 | TC-U-09 |
| P5 Rejoin or offline | Removed message or offline banner | T-034 | TC-U-07, TC-U-08 |
| B1 Lobby | QR code, join URL, player count | T-035 | TC-U-11 |
| B2 Warmup | Clock, pods and nodes, breach bar empty | T-035 | TC-U-12 |
| B3 Battle and finale variant | Dots, breach bar, Pending pods, finale card | T-035, T-061 | TC-U-12, TC-U-13 |
| B4 Over | Winner banner then summary, frozen leaderboard | T-035 | TC-U-09 |
| B5 Degraded banner | Redis or Kubernetes read failure | T-032, T-035 | TC-B-12 |
| H1 Host bar | Start, Reset round, Reset players, Save to S3 | T-033, T-035 | TC-U-19 |

## 13. User stories

| Story | Served by features | Built in |
|---|---|---|
| US-01 join by QR in 30 s | F-P02, F-P03, F-B04 | T-034, T-035 |
| US-02 hold to fire | F-P05 | T-034 |
| US-03 see score and rank | F-P06 | T-034 |
| US-04 one power-up with a timer | F-G07, F-P07 | T-012, T-034 |
| US-05 every request as a dot | F-B06 | T-035 |
| US-06 pods and machines grow and shrink | F-B05, F-B07, F-B11 | T-035, T-061 |
| US-07 host starts, resets, saves | F-H01 to F-H04 | T-033, T-035 |
| US-08 host buttons protected | F-H06, F-S03 | T-033, T-070 |
| US-09 build and destroy with a few commands | F-I01, F-I10 | T-024, T-042, T-092 |
| US-10 prove least privilege on camera | F-S01 to F-S03 | T-070 |
| US-11 bots clearly labeled | F-T02, F-B09 | T-036, T-081 |
| US-12 read saved results | F-R01, F-R03 | T-033, T-090 |
| US-13 every task has acceptance checks | `plan.md` | all |

## 14. Journeys

| Journey | Needs | Walked through in |
|---|---|---|
| J1 player joins and plays | F-P01 to F-P11, F-A01 to F-A08 | T-037 (local), T-050 (AWS) |
| J2 host runs a demo | F-H01 to F-H06, F-B01 to F-B15, F-R01 | T-050, T-080, T-084 |
| J3 operator runs the finale | F-T05, F-B07, F-B08, F-I05, F-K11 | T-061 |
| J4 operator builds and tears down | F-I01 to F-I10, F-K01 to F-K10 | T-024, T-041, T-092 |
| J5 Claude Code implements a task | CLAUDE.md, AGENTS.md, plan.md, decision.md, skills, subagents | T-001 and every task |

## 15. Additions beyond the PRD (D-056 to D-058)

Asked for by the humans on 2026-12-16 after M3. They extend the PRD; the decision records are the specification. Requirement ids are those the addition serves.

| ID | Feature | Requirements | Built in | Proven by |
|---|---|---|---|---|
| F-X01 | Admin login at `/admin`: PBKDF2 password hash in the Secret, signed HttpOnly cookie, CSRF token, Origin check, login lockout; the projector, `/events` and `/host/*` need it; scripts use `X-Host-Key` | FR-H-06, FR-S-03 | T-044 | D-056 tests in `test_admin_and_game.py` |
| F-X02 | Admin console: round buttons, join lock, remove a player (blocked at once), 80-character announcement, player list, admin log | FR-H-01, FR-H-08 | T-044 | D-057 tests |
| F-X03 | Projector game layer: lobby wall of joined players, live feed callouts, 3-2-1-GO, breach calls, rank arrows, sound (M), awards and session tally on the result card | FR-B-04, FR-B-09, FR-B-14, FR-B-16, FR-G-13 | T-044 | D-058 tests |
| F-X04 | Phone game layer: live rank and gap, milestone and lead toasts with vibration, countdown, host announcements, invite QR, personal result with podium, awards and badges | FR-P-04, FR-P-09, FR-G-13 | T-044 | D-058 tests |
