# 5. Functional requirements

Each requirement is atomic and testable. The last column names the test case in chapter 18 that proves it. "Must" blocks release; "Should" is expected; "Could" is polish.

## 5.1 Game rules (FR-G)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-G-01 | The board shall implement the four phases LOBBY, WARMUP, BATTLE, OVER with the transitions of section 4.2 | Must | TC-B-02 |
| FR-G-02 | A round shall last `ROUND_SECONDS` (default 150) and the first `GRACE_SECONDS` (45) shall be warmup | Must | TC-B-02 |
| FR-G-03 | The players shall win when p95 >= `THRESHOLD_MS` holds continuously for `BREACH_SECONDS` during BATTLE | Must | TC-B-04 |
| FR-G-04 | The cloud shall win when the clock reaches the round end without a completed breach | Must | TC-B-05 |
| FR-G-05 | The breach counter shall reset to zero whenever p95 drops below the threshold or is undefined | Must | TC-B-03 |
| FR-G-06 | p95 shall be computed over the last 10 s of events with nearest-rank and at least 5 samples | Must | TC-B-01 |
| FR-G-07 | Each valid tap shall add 1 point, or `HEAVY_MULT` points while the player's power-up is active | Must | TC-A-12 |
| FR-G-08 | Each player shall have exactly one power-up per round lasting `POWER_SECONDS` (10) | Must | TC-A-09, TC-A-15 |
| FR-G-09 | Starting a round shall increment the round id and clear all scores | Must | TC-B-07 |
| FR-G-10 | The leaderboard shall freeze when the phase becomes OVER and stay frozen until the next Start | Should | TC-B-06 |
| FR-G-11 | The board shall track and save peak ready pods and peak requests per second per round | Should | TC-B-13 |
| FR-G-12 | Round constants shall be changeable by environment variable without a rebuild | Must | TC-B-02 |
| FR-G-13 | The winner banner shall show for 8 s per round and then give way to the summary card | Should | TC-U-09 |
| FR-G-14 | The game shall run in any phase without refusing taps; scoring outside a round shall not change the frozen standings | Must | TC-A-04, TC-B-06 |

## 5.2 Player phone page (FR-P)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-P-01 | `/play` shall open without installation on current mobile Chrome and Safari | Must | TC-U-01 |
| FR-P-02 | The join screen shall ask only for a name (max 16 characters) and show server errors inline | Must | TC-U-01 |
| FR-P-03 | After joining, the page shall store `{id, name, color}` in `localStorage` and reuse it on reload | Must | TC-U-02 |
| FR-P-04 | The page shall show the Waiting room (P2) until `phase` is `warmup` or `battle` | Must | TC-U-03 |
| FR-P-05 | The page shall poll `/lite` every 2 s for phase, time left, winner and p95 | Must | TC-U-03 |
| FR-P-06 | While the big button is held, the page shall send one `POST /api/fire` every 100 ms with at most 3 requests in flight | Must | TC-U-04 |
| FR-P-07 | Releasing, cancelling or leaving the button shall stop firing within 100 ms | Must | TC-U-04 |
| FR-P-08 | The button shall disable itself outside WARMUP and BATTLE | Must | TC-U-03 |
| FR-P-09 | The page shall show the player's score, rank and the current cloud p95 | Should | TC-U-05 |
| FR-P-10 | The power-up button shall call `POST /api/power`, show a countdown for 10 s, and stay disabled until the round id changes | Must | TC-U-06 |
| FR-P-11 | On HTTP 403 from fire, or after a reset, the page shall clear its stored player and show P5 | Must | TC-U-07 |
| FR-P-12 | If the network fails for more than 10 s the page shall show an offline banner and retry without losing the player | Should | TC-U-08 |
| FR-P-13 | The page shall request a screen wake lock while playing, where the browser supports it | Could | TC-U-10 |
| FR-P-14 | The page shall prevent the long-press context menu, text selection and double-tap zoom on the button | Must | TC-U-04 |

## 5.3 Projector board (FR-B)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-B-01 | `/board` shall render at 1920x1080 and 1280x720 without scrolling and remain legible from 8 m | Must | TC-U-11 |
| FR-B-02 | The header shall show phase, time left, p95, requests per second, ready/desired pods and cost | Must | TC-U-11 |
| FR-B-03 | A breach bar shall show progress toward `BREACH_SECONDS`, empty outside BATTLE | Must | TC-U-12 |
| FR-B-04 | The page shall show a QR code and URL for joining while in LOBBY | Must | TC-B-10, TC-U-11 |
| FR-B-05 | One column per node shall show one box per pod with state Ready, Starting, Pending or Terminating | Must | TC-U-13 |
| FR-B-06 | Each served request shall animate as a dot from the Internet area to the box of the pod that served it | Must | TC-U-14 |
| FR-B-07 | A node that joins the cluster shall appear as a new column within 4 s of becoming Ready | Must | TC-L-07 |
| FR-B-08 | Pending pods shall be drawn distinctly and listed with the reason when Kubernetes provides one | Should | TC-L-06 |
| FR-B-09 | The board shall show the top 5 leaderboard with BOT labels | Must | TC-U-15 |
| FR-B-10 | The board shall show a sparkline of the last 60 s of p95 with the threshold line | Should | TC-U-15 |
| FR-B-11 | The board shall show HPA current, desired, min, max and CPU percent | Should | TC-U-13 |
| FR-B-12 | The board shall receive snapshots through one `EventSource` and reconnect after 2 s on error | Must | TC-U-16 |
| FR-B-13 | If Redis or the Kubernetes API fails, a banner shall explain it and the page shall keep updating | Must | TC-B-12 |
| FR-B-14 | The page shall respect `prefers-reduced-motion` by replacing dot flights with pod-box pulses | Should | TC-U-17 |
| FR-B-15 | The page shall cap simultaneous dot elements at 300 and never grow the DOM without bound | Must | TC-U-14 |
| FR-B-16 | Pressing `F` shall toggle fullscreen and `H` shall hide the host bar | Could | TC-U-18 |

## 5.4 Host controls (FR-H)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-H-01 | `POST /host/start?key=` shall start a round (section 4.2) | Must | TC-B-07 |
| FR-H-02 | `POST /host/reset?key=` shall return to LOBBY keeping players | Must | TC-B-07 |
| FR-H-03 | `POST /host/reset-players?key=` shall delete all players and scores | Should | TC-B-07 |
| FR-H-04 | `POST /host/save?key=` shall write the round JSON to S3 (chapter 8) and return the S3 path | Must | TC-B-13 |
| FR-H-05 | The host bar shall appear only when the page URL has `?key=` and shall enable buttons by phase (Figure 11.8) | Must | TC-U-19 |
| FR-H-06 | A wrong or missing key shall return 403, compared in constant time | Must | TC-S-03 |
| FR-H-07 | The host key shall come from a Kubernetes Secret and never appear in logs | Must | TC-S-04 |
| FR-H-08 | Reset players shall ask for confirmation in the UI | Should | TC-U-19 |

## 5.5 API behaviour (FR-A)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-A-01 | `GET /api/health` shall return `{ok, pod, node}` in under 50 ms even when every worker thread is busy | Must | TC-A-01 |
| FR-A-02 | `POST /api/join` shall sanitise the name, create an id and colour, and return them | Must | TC-A-02 |
| FR-A-03 | Join shall return 503 when `MAX_PLAYERS` is reached | Should | TC-A-03 |
| FR-A-04 | `POST /api/fire` shall burn the configured CPU time using the thread CPU clock | Must | TC-A-04 |
| FR-A-05 | Fire shall return 403 for an unknown player and 422 when `X-Player` is missing | Must | TC-A-06, TC-A-07 |
| FR-A-06 | Fire shall enforce `RATE_LIMIT` per player per second and return 429 above it | Must | TC-A-08 |
| FR-A-07 | Fire shall publish one event on `storm:events` and update the score atomically in one Redis round trip | Must | TC-A-11, TC-A-12 |
| FR-A-08 | The measured `ms` shall start at ASGI entry and include thread-pool queueing | Must | TC-A-13 |
| FR-A-09 | `POST /api/power` shall return 409 on a second use in the same round and 403 for an unknown player | Must | TC-A-09, TC-A-10 |
| FR-A-10 | Every response shall be JSON with a stable shape (chapter 9) | Must | TC-A-14 |
| FR-A-11 | Player existence lookups shall be cached for at most 30 s per pod | Should | TC-A-06 |
| FR-A-12 | The API shall read all tuning values from environment variables at start-up | Must | TC-A-04 |
| FR-A-13 | The API shall log one line per start-up and one per error, never one per request | Should | TC-K-12 |
| FR-A-14 | Pod and node names shall come from the downward API (`POD_NAME`, `NODE_NAME`) | Must | TC-K-04 |

## 5.6 Bots and load tools (FR-T)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-T-01 | `tools/bots.py` shall accept `--url --bots --rate --duration --max-in-flight --power --tag --seed` | Must | TC-T-01 |
| FR-T-02 | Every bot shall join with `bot: true` and appear as `BOT-<tag>-NN` | Must | TC-T-02 |
| FR-T-03 | Bots shall use only the public API | Must | TC-T-02 |
| FR-T-04 | The tool shall print a summary every 5 s with sent, ok, 429, errors and median latency | Should | TC-T-03 |
| FR-T-05 | With `--power` each bot shall use its power-up once at a random moment | Should | TC-T-04 |
| FR-T-06 | The tool shall stop cleanly on Ctrl+C and print totals | Should | TC-T-03 |
| FR-T-07 | The tool shall support 100 bots at 2 requests per second each from one laptop without errors on its side | Should | TC-L-10 |
| FR-T-08 | A random tag per run shall be the default so two runs never share names | Must | TC-T-02 |

## 5.7 Infrastructure (FR-I)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-I-01 | One `terraform apply` shall create all AWS resources (27, or 24 with an existing instance profile) | Must | TC-I-01 |
| FR-I-02 | Availability zones shall be chosen only from zones that offer the instance type | Must | TC-I-02 |
| FR-I-03 | Security groups shall implement Figure 13.1 exactly | Must | TC-I-03 |
| FR-I-04 | All instances shall require IMDSv2 with hop limit 2 | Must | TC-I-04 |
| FR-I-05 | One fixed server and an Auto Scaling Group of workers (min 1, desired 1, max 3) shall be created | Must | TC-I-05 |
| FR-I-06 | The ASG shall use target tracking on average CPU at 60 percent, detailed monitoring, warm-up 180 s, grace 300 s, health check type EC2 | Must | TC-I-05 |
| FR-I-07 | The ALB shall health-check `/api/health` and have idle timeout 120 s | Must | TC-I-06 |
| FR-I-08 | The S3 bucket shall be private with `force_destroy` and a random suffix | Must | TC-I-07 |
| FR-I-09 | The node role shall allow only `s3:PutObject` on `results/*` of that bucket | Must | TC-S-01 |
| FR-I-10 | Terraform shall output play URL, board URL, ALB URL, server IP, ssh command, bucket, ASG name and kubeconfig commands | Must | TC-I-08 |
| FR-I-11 | The variable `existing_instance_profile` shall disable IAM creation | Should | TC-I-10 |
| FR-I-12 | `terraform destroy` shall remove everything, leaving no running instance or load balancer | Must | TC-I-09 |

## 5.8 Kubernetes (FR-K)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-K-01 | Everything shall live in namespace `storm` | Must | TC-K-01 |
| FR-K-02 | Redis shall run as one pod with no persistence and a readiness probe `redis-cli ping` | Must | TC-K-01 |
| FR-K-03 | `storm-api` shall have no `replicas:` field so the HPA owns the count | Must | TC-K-02 |
| FR-K-04 | `storm-api` shall request 250m CPU and limit 500m | Must | TC-K-02 |
| FR-K-05 | The HPA shall target 50 percent CPU, min 2, max 10, with the behaviour of D-035 | Must | TC-K-05, TC-K-06 |
| FR-K-06 | API pods shall spread across nodes with a topology spread constraint (`ScheduleAnyway`) | Should | TC-K-03 |
| FR-K-07 | Probes shall follow D-036 so busy pods are not killed | Must | TC-K-07 |
| FR-K-08 | `storm-board` shall run one replica with a ServiceAccount allowed only to read pods and HPAs in the namespace and to list nodes (read-only, D-041) | Must | TC-K-08 |
| FR-K-09 | The Ingress shall route `/api` to `storm-api` and everything else to `storm-board` | Must | TC-K-09 |
| FR-K-10 | A NetworkPolicy shall allow only `storm-api` and `storm-board` pods to reach Redis on 6379 | Must | TC-S-02 |
| FR-K-11 | The host key shall be a Secret created by command, not by file | Must | TC-S-04 |
| FR-K-12 | All app containers shall run as UID 10001, non-root, read-only root filesystem, no capabilities, `/tmp` as emptyDir | Must | TC-S-06 |
| FR-K-13 | The API ServiceAccount token shall not be mounted | Should | TC-S-06 |
| FR-K-14 | Pods shall tolerate a worker leaving: Pending pods shall reschedule on a new node without manual action | Must | TC-L-07 |

## 5.9 Security (FR-S)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-S-01 | Reading or listing the results bucket from a pod shall fail with AccessDenied (outside Learner Lab) | Must | TC-S-01 |
| FR-S-02 | A pod without the right label shall not reach Redis | Must | TC-S-02 |
| FR-S-03 | `/host/*` shall return 403 without the key | Must | TC-S-03 |
| FR-S-04 | No `.pem`, `terraform.tfstate`, `terraform.tfvars`, `kubeconfig.yaml`, AWS keys or host key shall be committed | Must | TC-S-04 |
| FR-S-05 | SSH and the Kubernetes API shall be open only to one `/32` | Must | TC-S-05 |
| FR-S-06 | The S3 bucket shall block all public access | Must | TC-S-08 |
| FR-S-07 | Player-supplied strings shall be escaped when rendered (names, no `innerHTML`) | Must | TC-U-20 |
| FR-S-08 | The API shall reject request bodies over 1 KB | Should | TC-A-14 |
| FR-S-09 | The system shall never store personal data beyond a chosen display name | Must | TC-S-09 |
| FR-S-10 | Dependencies shall be pinned and scanned (`pip-audit`) before the first AWS deploy | Should | TC-S-10 |

## 5.10 Results (FR-R)

| ID | Requirement | Priority | Test |
|---|---|---|---|
| FR-R-01 | A saved result shall be a JSON object matching the schema in section 8.6 | Must | TC-B-13 |
| FR-R-02 | The object key shall be `results/round-<id>-<epoch>.json` | Must | TC-B-13 |
| FR-R-03 | The object shall contain p95 over time at about one sample per snapshot second | Should | TC-B-13 |
| FR-R-04 | Saving before the round is OVER shall return 409 with a clear message | Should | TC-B-13 |
| FR-R-05 | A helper command in the report guide shall draw the graph from the JSON (matplotlib) | Could | TC-E-06 |

## 5.11 Requirement counts

| Area | Must | Should | Could | Total |
|---|---|---|---|---|
| Game (G) | 11 | 3 | 0 | 14 |
| Phone (P) | 11 | 2 | 1 | 14 |
| Board (B) | 11 | 4 | 1 | 16 |
| Host (H) | 6 | 2 | 0 | 8 |
| API (A) | 11 | 3 | 0 | 14 |
| Tools (T) | 4 | 4 | 0 | 8 |
| Infra (I) | 11 | 1 | 0 | 12 |
| Kubernetes (K) | 12 | 2 | 0 | 14 |
| Security (S) | 8 | 2 | 0 | 10 |
| Results (R) | 2 | 2 | 1 | 5 |
| **Total** | **87** | **25** | **3** | **115** |
