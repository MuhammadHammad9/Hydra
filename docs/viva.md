# Viva crib: Tap Storm (T-083 draft)

Status: DRAFT (updated 2026-12-16). Nothing here has run on AWS yet; `terraform plan` (read-only) is the only command run against the account. Every number is tagged as the PRD tags it, or says "not measured yet". Re-read after T-051, T-060, T-061 and fill section 5 from `plan.md` Measurements. Source of the 16 questions: PRD 20.4.

Tags: **[P]** tested in a prototype (the PRD meaning; nothing in this project has reached that on AWS yet), **[D]** designed from documentation, **[M]** modelled estimate. **[U]** means unit-tested against fakes (pytest with fakeredis and moto on the laptop): real code, but never run against a real Redis, S3 or cluster.

## 1. The 16 questions

Each answer is about 30 seconds. "Status" says what has been run.

| # | Question | Evidence |
|---|---|---|
| Q1 | What is the project in one sentence? | Ch 1; E-07 |
| Q2 | Why did latency rise before the new pods arrived? | E-08; TC-L-01 |
| Q3 | Why were some pods Pending? | E-07; TC-L-06 |
| Q4 | HPA versus Auto Scaling Group? | D-012, D-013 |
| Q5 | Why not EKS? | D-003 |
| Q6 | Why not Cluster Autoscaler or Karpenter? | D-013 |
| Q7 | How do pods write to S3 without keys? | D-025, D-029; FR-I-09 |
| Q8 | Prove the role is least privilege. | TC-S-01; E-12, E-16 |
| Q9 | What does the NetworkPolicy do? | D-027; TC-S-02; E-13 |
| Q10 | How are host actions protected? | D-056 (replaced D-018); TC-S-03; E-14 |
| Q11 | Weakest points? | PRD 3.4; section 2 below |
| Q12 | How do you know the game is fair? | TC-L-04; E-18 |
| Q13 | Why measure latency on the server? | D-009; TC-A-13 |
| Q14 | How does the board know the pods? | D-026, D-041; TC-K-08 |
| Q15 | What would production change? | section 2 below |
| Q16 | Were bots used? | D-023; TC-T-01 |

### Q1. What is the project in one sentence?
A multiplayer game where phones send real HTTP requests that burn CPU on a Kubernetes cluster on AWS, while two autoscalers (pods and machines) defend a latency target, shown live on a projector. Players win if the cloud's p95 stays at or above 500 ms for 20 seconds in a row during a 150-second round (D-038 defaults, still to be tuned).
- Evidence: PRD ch 1 and 4; E-07 screenshots.
- Status: rules engine tested locally (TC-B-01 to TC-B-05, **[U]**). The live game on AWS: not run yet (T-050).

### Q2. Why did latency rise before the new pods arrived?
The HPA works on CPU averaged over time, then needs time to start pods (the capacity chapter assumes 25 s from decision to ready, **[M]**; PRD 20.4 and D-012 say 15 to 20 s: quote the one you measure in T-051 and say the other is the design range). Meanwhile the existing pods are saturated and requests queue inside them. The board shows that gap, and the 45 s warm-up (`GRACE_SECONDS`, D-038) exists because of it.
- Evidence: E-08 (`describe hpa`), E-07, TC-L-01.
- Status: **[M]** only. Time to first scale-up and to a ready pod: not measured yet (T-051).

### Q3. Why were some pods Pending?
Each API pod requests 250m CPU. When the nodes' CPU is fully reserved the scheduler has nowhere to place new pods. Only a new machine fixes that, so Pending is the visible proof that pod scaling has a ceiling.
- Evidence: E-07 (Pending pods screenshot), TC-L-06, `k8s/20-api.yaml` (requests 250m, limit 500m).
- Status: **[M]** (ch 15.1 estimates about 3.6 vCPU usable on two 2-vCPU nodes; the nodes are `t3.small`, D-050). Pending pods seen in the finale: 8 (2026-12-21, T-061).

### Q4. What is the difference between the HPA and the Auto Scaling Group?
The HPA changes the number of pod replicas (target 50 percent CPU, 2 to 10 pods, D-012) and reacts in seconds. The ASG changes the number of EC2 workers (min 1, max 3 in `infra/main.tf`, target tracking at 60 percent CPU, D-013) and reacts in minutes. The first reads metrics-server; the second reads CloudWatch.
- Evidence: `k8s/30-hpa.yaml`, `infra/main.tf` (ASG, `target_value = 60`), D-035, E-08, E-09, E-10.
- Status: manifests **[D]**, schema-checked only; Terraform **[D]**, `fmt`, `validate` and a read-only `plan` pass, never applied. Timings: not measured yet (T-061 expects 300 to 360 s for a new worker, **[M]**).

### Q5. Why not EKS?
EKS has a control-plane fee, takes longer to create and needs IAM permissions that a student account may lack. k3s is standard Kubernetes on EC2, so the manifests would work on EKS. The price is a single control-plane node.
- Evidence: D-003, PRD 3.4.
- Status: decision, not testable.

### Q6. Why not the Cluster Autoscaler or Karpenter?
They react to Pending pods, which is better than CPU. They need more setup than the project time allows (D-013). Our ASG reacts to CPU, which is a proxy: idle Pending pods use no CPU. The finale works because 100 bots keep existing pods busy.
- Evidence: D-013, PRD 15.4, T-061.
- Status: **[M]**. Whether the CPU proxy fires in time (R-05): not measured yet.

### Q7. How do pods write to S3 without access keys?
EC2 nodes carry an instance profile. boto3 asks the metadata service (IMDSv2, token required) for temporary credentials. The role allows only `s3:PutObject` on `results/*` of one bucket. The board writes `results/round-<id>-<epoch>.json` (D-029).
- Evidence: `infra/main.tf` (`Action = ["s3:PutObject"]`, `http_tokens = "required"`), `services/board/app.py` (`put_object`), TC-I-04, TC-B-13.
- Status: save path tested locally against moto **[U]**. IAM role and IMDS settings **[D]**: seen in `terraform plan`, never applied. Hop limit is 2 so pods can reach IMDS (D-025).

### Q8. Prove that the role is least privilege.
From a board pod, `list_objects_v2` returns `AccessDenied`; pressing Save in the host bar still works (security proof 1). I also show the Terraform policy: one action, one prefix, no wildcard. Be precise about the limit: the role belongs to the node, so any pod on the node can write under `results/`; the proof covers which S3 actions are possible, not which pod may use them.
- Evidence: TC-S-01, E-12, E-16.
- Status: not run. If the account is Learner Lab, the lab profile is broader and the proof will not deny (R-01, T11); then say so and show the Terraform policy.

### Q9. What does the NetworkPolicy do?
Only pods labeled `app=storm-api` or `app=storm-board` may connect to Redis. A probe pod prints `BLOCKED`; an API pod reaches Redis; deleting the policy lets the probe through. Say what it does not do: it limits ingress to Redis only; it does not restrict egress, access to the metadata service, or any other pod.
- Evidence: `k8s/60-networkpolicy.yaml`, D-027, TC-S-02, E-13.
- Status: manifest schema-checked **[D]**. Behaviour not run. Caveat to know: enforcement depends on k3s's built-in network policy controller, which we have not yet seen working.

### Q10. How are host actions protected?
The projector, its stream and every host action need an admin session (D-056, which replaced the `?key=` scheme of D-018). The admin logs in at `/admin` with a password; the board stores only a PBKDF2-SHA256 hash of it (600,000 rounds, random salt) in the Secret, and compares in constant time. A login gives an HttpOnly, SameSite=Strict cookie signed with HMAC that lasts 8 hours; each write also needs a CSRF token in a header, and a cross-site Origin is refused. Five wrong passwords lock that client out for 15 minutes and 25 wrong ones from anywhere stop all logins for 5 minutes, so guessing is slow. Scripts use the host key in an `X-Host-Key` header. Every admin action goes to an audit list on the console. The honest caveat: the site is plain HTTP (D-017), so the password and the cookie can be read by someone sniffing the same network; we log in over our own hotspot.
- Evidence: `services/board/admin_auth.py`, `services/board/app.py` (`require_admin`), `services/board/tests/test_admin_and_game.py`, TC-B-07, TC-S-03, E-14, `k8s/secrets.md`.
- Status: tested locally **[U]** (TC-B-07 and the D-056 tests). The curl proof through the ALB: not run.

### Q11. What are the weakest points of the design?
Single control-plane node, public subnets without NAT, plain HTTP, one Redis without persistence, one board replica, and the node-wide instance role. Plus one we found ourselves: pods can read the k3s join token (section 2). Each is a conscious choice with a reason.
- Evidence: PRD 3.4, 16.3 (T5, T10, T12), section 2 below.
- Status: honest list; nothing to run.

### Q12. How do you know the game is fair?
We cannot prove fairness analytically. The capacity model only gave a first guess and is **[M]**. We tune with scripted bots (Run A, Run B), one constant at a time, then rehearse ten rounds with people. The target is each side winning at least 3 of 10.
- Evidence: PRD 15.3, TC-L-04, E-18, `plan.md` Rehearsal log.
- Status: not run. Rehearsal wins: not measured yet. Do not quote the model's scenario results as facts.

### Q13. Why is latency measured on the server and not the phone?
Phone radio and browser add noise unrelated to the cluster. The API records time at ASGI entry (a pure ASGI middleware) and reports `ms` in each tap event, so it includes queueing inside the pod but not the network (D-009). The board takes p95 over 10 s, nearest rank, at least 5 samples (D-039).
- Evidence: D-009, D-039, `services/board/board_rules.py` (`percentile`), TC-A-13, TC-B-01 (pins n=5, 11, 21, 31).
- Status: tested locally **[U]**.

### Q14. How does the board know the pods?
`storm-board` has a ServiceAccount that can `get`, `list`, `watch` pods and `get`, `list` HPAs in `storm`, plus a ClusterRole for nodes (read-only, D-041). It sends a snapshot every 250 ms over SSE. If the Kubernetes read fails the game continues with a `k8s_error` banner.
- Evidence: D-026, D-041, `k8s/` RBAC, TC-B-12 (local), TC-K-08 (four `auth can-i` answers).
- Status: fallback tested locally **[U]**; `read_cluster` itself untested against a real API server (plan T-032). RBAC proof not run.

### Q15. What would you change to run this in production?
HTTPS with a certificate and a domain, private subnets with NAT, EKS or three k3s servers, managed Redis with persistence, Cluster Autoscaler or Karpenter, IRSA instead of a node role, a metrics stack, and signed host tokens with real authentication.
- Evidence: PRD 20.4 Q15, section 2.
- Status: design answer.

### Q16. Were bots used? How do we know?
Yes, to create load. Every bot joins as `BOT-<tag>-NN`, the board shows that label, the video has a "BOT" caption and says when they run. The plan is for real people to play in each rehearsal round (T-080, not done yet).
- Evidence: D-023, FR-T-02, TC-T-01, E-18, E-20.
- Status: bot tool unit-tested against a fake of the API (TC-T-01 to TC-T-04, **[U]**); one local Docker Compose round with 5 bots recorded (T-037). Not run on AWS (T-061). Rehearsals not done.

## 2. Conscious shortcuts

Name these before the examiner asks (PRD 3.4).

| Shortcut | Why we chose it | What production would do | Ref |
|---|---|---|---|
| Single k3s control plane | No EKS fee, fast to create | Three servers or EKS | D-003 |
| HTTP only | No certificate or domain | ALB with ACM certificate, HTTPS redirect | D-017 |
| One Redis pod, no persistence | Simplicity; a restart loses scores | Managed Redis with replicas and persistence | D-006 |
| One board replica, in-memory clock | Simplicity; restart resets the round | Shared state, leader election | D-010 |
| Node-wide instance role | No keys on servers; any pod on a node can use the role | IRSA (EKS) or per-pod identity | D-025, T5 |
| Public subnets, no NAT | Saves cost; security groups confine inbound traffic to nodes (80 from the ALB, 22 and 6443 from one /32); egress is open | Private subnets, NAT, SSM instead of SSH | D-015 |
| Join token exposure | The k3s join token is in user data. With IMDS hop limit 2 any pod can read it. Needed so pods reach the S3 role | Hop limit 1 plus IRSA, or an egress NetworkPolicy blocking 169.254.169.254 (stretch S-07) | T12, `plan.md` Handover |
| ASG scales on CPU | Week 6 tool, no extra software | Cluster Autoscaler or Karpenter on Pending pods | D-013 |

Related limits to know: EC2 vCPU quota (finale needs 1 server + 3 workers = 8 vCPU; new accounts may allow 5, check Service Quotas L-1216C47A); Terraform and manifests were never applied (PRD 20.3). The quota in the account was read as 16 vCPU on 2026-12-16 (`plan.md` T-021).

## 3. What we changed from the PRD and why

`docs/prd/` is not edited, so these records override it.

| Change | What and why | Status |
|---|---|---|
| D-042 | Phones poll `/lite` every 2 s, not 1 s. The PRD disagreed with itself; FR-P-05 (a MUST) says 2 s. Halves read load at 300 players. Phone may show a phase change up to 2 s late | Decided, confirmed D-044 |
| D-045 | API sets `sys.setswitchinterval(0.0005)` and runs with `--no-access-log`. With the default 5 ms interval, local health calls took 100 to 440 ms while 40 threads spun (FR-A-01 wants under 50 ms); 0.5 ms gave about 2 ms after the first samples **[P: local, Windows]** | Decided; must be re-measured on the pod (T-051) |
| D-046 | Phone counts its own score from fire responses and gets rank only at OVER from one read of the `/events` first frame. Avoids a per-phone Redis read in `/lite` and 300 open streams. Local score can drift after dropped requests | Decided |
| D-047 | `fastapi 0.168.1` and `starlette 1.10.0` replace `fastapi 0.115.6`. `pip-audit` found 7 advisory ids (6 distinct issues counted in decision.md) in `starlette 0.41.3`, a local result not measured on the pod; with the new pins it reports none. 150 tests pass locally on Python 3.12 (2026-12-16) | Decided; images built locally 2026-12-16, never pushed or run on the cluster (T-013, T-038 still open on the size limit) |
| D-048 | The repository is public, not private as PRD 16.5 says. History cannot be un-published, so secrets, account ids and IPs must never be committed | Decided |
| D-049 | Region `us-east-1` (not `ap-south-1`), an IAM user instead of root, and pip removed from the images | Decided |

## 4. Honest status summary (say this if asked "what works?")

| Area | State |
|---|---|
| API and rules engine, board logic, SSE, host actions, bots | Tested locally with fakeredis and moto **[U]** |
| Phone and projector pages | Written; checked in a desktop browser pane with emulated sizes, not on a real phone |
| Local Docker Compose | Runs; one round with 5 bots recorded in `plan.md` T-037; a real phone and a Git Bash run still open |
| Terraform | `fmt`, `validate` and a read-only `plan` (27 to add) done; never applied **[D]** |
| Manifests | Schema-checked only **[D]** |
| Security proofs, scaling timings, fairness | Not run; all numbers not measured yet |

## 5. Numbers to fill (blank until measured)

Copy from `plan.md` Measurements. Leave "not measured yet" until the row has a value. Anything still **[M]** is called an estimate aloud.

| Number | plan.md row | Task | Value |
|---|---|---|---|
| Terraform plan resource count (27; 24 with existing profile) | Terraform plan resource count | T-024 | not measured yet |
| Apply to second node Ready | Time from `apply` to second node Ready | T-024 | not measured yet |
| Cost rate with 1 worker | Cost rate with 1 worker | T-024 | not measured yet |
| `/api/health` p99 under busy threads (target under 50 ms) | `/api/health` p99 while threads are busy | T-051 | 181 ms (median 41 ms): target missed at p99 |
| Normal tap on idle pod | Normal tap on an idle pod | T-051 | 99 ms (p95) |
| Dot delay end to end | End-to-end dot delay | T-051 | not measured yet |
| Board CPU with 100 SSE clients | Board CPU with 100 SSE clients | T-051 | not measured yet |
| Start to first HPA scale-up | Time from start to first HPA scale-up | T-051 | not measured yet |
| Start to new ready pod | Time from start to a new ready pod | T-051 | not measured yet |
| Peak pods, Run A | Peak pods in Run A | T-060 | not measured yet |
| p95 at 60 s, Run A | p95 at 60 s in Run A | T-060 | not measured yet |
| Run B players won of 4 | Run B: players won of 4 runs | T-060 | 3 of 4 |
| Final constants | Final WORK_MS / HEAVY_MULT / THRESHOLD_MS / BREACH_SECONDS | T-060 | 50 / 5 / 500 / 40 |
| Pending pods in finale | Pending pods seen in the finale | T-061 | 8 |
| New worker Ready | Time until new worker Ready | T-061 | about 5.3 min from the first load (run 3); about 1 min from launch |
| Worker scale-in time | Time until scale-in of the worker | T-061 | not measured yet |
| Finale bot errors | Bot-side errors in the 10 minute finale | T-061 | 103 of 39,043 in run 3, none answered 5xx by Traefik (run 2: 744, before D-070) |
| ALB marks stopped worker unhealthy | ALB marks a stopped worker unhealthy after | T-062 | not measured yet |
| ASG replaces worker | Time for ASG to replace a terminated worker | T-062 | at most 86 s to Ready |
| Pod replaced after deletion | Pod replaced after deletion | T-063 | 12.8 s |
| Rehearsal wins (players / cloud of 10) | Rehearsal: rounds won | T-080 | not measured yet |
| Rebuild from scratch | Rebuild from scratch | T-092 | not measured yet |
| Total AWS cost | Total AWS cost for the project | T-092 | not measured yet |

## 6. Mock-viva schedule

Exit rule from T-083: each student answers all 16 questions in about 30 seconds each, and no **[M]** number is presented as measured.

| Slot | Who answers | Content | Time |
|---|---|---|---|
| 1 | A asks, B answers | Q1 to Q8 (swap roles on the next round so both students answer every question) | 15 min |
| 2 | B asks, A answers | Q9 to Q16 | 15 min |
| 3 | Swap roles, random order | Q1 to Q16, examiner picks by dice, answer cold | 20 min |
| 4 | Both | Section 2 shortcuts, each named in one sentence with the production fix | 10 min |
| 5 | Both | "Show me": open the evidence file for any E-id asked | 10 min |

Schedule: first mock after T-051 (baseline numbers exist), second after T-061 and T-070, final one the day before demo (T-084). After each, fix wrong or [M]-as-measured answers in this file. Both students read all chapters (R-16): Cross-train so each student can also answer the other's area (R-16): the cloud operator drills the application questions (Q13, Q14, Q16) and the application developer the infrastructure questions (Q4, Q7, Q8).
