# 18. Test strategy and test cases

## 18.1 Principles

1. **Test the contract, not the code.** The tests assert the fields and behaviours in chapters 4, 8 and 9. A change to a field name must fail a test.
2. **Fast tests run on every change.** Unit and integration tests use `fakeredis` and `moto`, run in under 30 seconds and need no network.
3. **Slow tests are scripted, not manual.** Load, balance and machine-scaling runs use `tools/bots.py` and fixed commands, and write their numbers into `plan.md`.
4. **Evidence is a deliverable.** Every security and scaling proof has a command and a screenshot slot in Appendix H.
5. **Untested equals unknown.** Anything marked **[D]** or **[M]** in this PRD is not allowed to be reported as "working" until a test case below has passed on the real stack.

## 18.2 Test pyramid and tooling

| Level | Scope | Tool | Where it runs | When |
|---|---|---|---|---|
| Unit | Pure functions: `percentile`, rules engine with a fake clock, name sanitising, colour palette, settings parsing | `pytest` | Laptop, CI | Every change |
| Component | API and board apps with `httpx`/`TestClient` and `fakeredis`; S3 with `moto` | `pytest`, `httpx`, `fakeredis`, `moto` | Laptop, CI | Every change |
| UI | Phone and board pages against a local compose stack | Playwright (Chromium) or manual checklist | Laptop | Before each milestone |
| Static | Lint, format, schema | `ruff`, `node --check`, `terraform fmt -check`, `terraform validate`, `kubernetes-validate --strict -k 1.31.0`, `pip-audit` | Laptop, CI | Every change |
| Integration | Compose stack end to end | `docker compose`, `curl`, bots | Laptop | M3 |
| Platform | Real AWS and cluster | `terraform`, `kubectl`, `aws`, `curl` | AWS | M2, M4, M5 |
| Load and balance | Bots against the real ALB | `tools/bots.py` | AWS | M6 |
| Security proofs | Three commands plus checks | CLI | AWS | M7 |
| Acceptance | Rehearsal with real people | Humans | AWS | M8 |

## 18.3 Test cases: API (TC-A)

| ID | Case | Steps | Expected |
|---|---|---|---|
| TC-A-01 | Health stays fast while busy | Fire 40 concurrent taps with `WORK_MS=200`, call `/api/health` during | 200 in under 50 ms; body has `ok`, `pod`, `node` |
| TC-A-02 | Join sanitising | Join with `"  <b>Al</b> "`, with `"???"`, with a 40-character name, with `bot:true` and name `Ali`, with name `BOT-Ali` | `bAlb` (symbols removed, edges trimmed), 400 (nothing left), cut to 16 characters, `BOT-Ali`, `BOT-Ali` (prefix not doubled) |
| TC-A-03 | Game full | Set `MAX_PLAYERS=2`, join three times | Third returns 503 |
| TC-A-04 | Fire cost | One tap on an idle app | 200; `ms` between `WORK_MS` and `WORK_MS + 30`; `heavy=false` |
| TC-A-05 | Heavy tap | Call power, then fire | `ms` at least `WORK_MS x HEAVY_MULT`; `heavy=true` |
| TC-A-06 | Unknown player | Fire with an id that does not exist | 403, detail string |
| TC-A-07 | Missing header | Fire without `X-Player` | 422 |
| TC-A-08 | Rate limit | 13 fires in under one second (fixed second boundary mocked) | First 12 return 200, the 13th returns 429 |
| TC-A-09 | Power once | Power twice for one player in one round | 200 then 409 |
| TC-A-10 | Power unknown | Power with a bad id | 403 |
| TC-A-11 | Event published | Subscribe to `storm:events`, fire once | Exactly one message with fields `v,t,p,c,pod,node,ms,rtt,h` |
| TC-A-12 | Score arithmetic | 3 normal taps, 2 heavy taps | `ZSCORE` equals `3 + 2 x HEAVY_MULT` |
| TC-A-13 | Latency includes queueing | Saturate the thread pool (50 concurrent taps, 40 threads), measure the last | Reported `ms` is greater than a single burn time and close to wall time since arrival |
| TC-A-14 | Body and format | Send a 2 KB body to join, invalid JSON, wrong content type | 413 or 422; response always JSON with `detail` |
| TC-A-15 | New round re-enables power | Set `storm:round_id` to a new value, call power again | 200 |

## 18.4 Test cases: board (TC-B)

| ID | Case | Expected |
|---|---|---|
| TC-B-01 | `percentile` nearest rank | 5 samples `[10,20,30,40,50]` give 50; fewer than 5 gives `None`; 21 samples give the value at index `round(0.95 x 20) = 19` |
| TC-B-02 | Phase transitions (fake clock) | Lobby, start, warmup until 45 s, battle until 150 s, over; custom constants honoured |
| TC-B-03 | Breach resets | p95 above threshold for 10 s, one sample below, then above: counter restarts from 0; `None` p95 also resets |
| TC-B-04 | Players win | p95 held at 600 ms from t = 50 s: winner `players` at 70 s; phase `over` |
| TC-B-05 | Cloud wins | No breach: winner `cloud` at 150 s; if both would end on one tick, players win |
| TC-B-06 | Leaderboard freeze | After OVER, add scores in Redis: snapshot `leaders` unchanged until Start |
| TC-B-07 | Host actions | Start increments round and clears score; reset keeps players; reset-players clears; wrong key 403 in constant time; two near-simultaneous starts yield one consistent state |
| TC-B-08 | SSE cadence | Open `/events`: at least 3 `data:` lines per second; first line `retry: 2000`; keep-alive comment after 15 s idle |
| TC-B-09 | `/lite` shape | Contains `phase, time_left, winner, p95, threshold, round, breach, players` |
| TC-B-10 | QR | `/qr.svg` returns valid SVG encoding the join URL |
| TC-B-11 | `/info` | `join_url` equals `PUBLIC_URL` if set, else built from the `Host` header |
| TC-B-12 | Degradation | Make Kubernetes reads fail: snapshot has `k8s_error`, game continues; stop Redis: `redis_error` set, resubscribe within 1 s after restart |
| TC-B-13 | Save results | In OVER: object created at `results/round-N-epoch.json` (moto) and matches schema 8.6; before OVER: 409; without bucket: 400; AWS error: 500 with code |
| TC-B-14 | Snapshot size | With 18 pods and 60 dots: under 8 KB |
| TC-B-15 | Slow client | One SSE client that never reads: others still receive every snapshot; its queue never exceeds 4 |

## 18.5 Test cases: UI (TC-U)

| ID | Case | Expected |
|---|---|---|
| TC-U-01 | Join happy path | Name typed, Join pressed: P2 appears; invalid name shows the inline error |
| TC-U-02 | Reload keeps player | Reload `/play`: no join form |
| TC-U-03 | Phase follows host | Lobby shows P2; after Start P3; fire button disabled in lobby |
| TC-U-04 | Hold to fire | Holding for 2 s sends about 20 requests (never more than 3 in flight); release stops within 100 ms; long-press does not open a context menu |
| TC-U-05 | Stats | Score and rank change after taps; cloud p95 matches `/lite` |
| TC-U-06 | Power-up | Button shows 10 s countdown then USED; stays disabled until round id changes |
| TC-U-07 | 403 handling | Reset players: next fire clears storage and shows P5 |
| TC-U-08 | Offline | Emulate offline for 12 s: banner appears; restoring network clears it without losing the player |
| TC-U-09 | Winner banner | Appears on over for 8 s then summary card; hidden elements really hidden |
| TC-U-10 | Wake lock | Where supported, screen stays on while playing |
| TC-U-11 | Board layout | At 1920x1080 and 1280x720 no scroll; QR visible in lobby |
| TC-U-12 | Breach bar | Empty in lobby and warmup; fills in battle |
| TC-U-13 | Pods and nodes | Boxes by state; node columns appear as pods land |
| TC-U-14 | Dots | One dot per served tap up to the cap; DOM never exceeds 300 dots; delay from tap to dot under 1.5 s |
| TC-U-15 | Leaderboard and sparkline | Top 5 sorted; BOT labels; sparkline shows threshold line |
| TC-U-16 | Reconnect | Kill the board pod: page reconnects within 4 s of its return |
| TC-U-17 | Reduced motion | Pulses replace flights |
| TC-U-18 | Shortcuts | `F` fullscreen, `H` hides host bar |
| TC-U-19 | Host bar | Hidden without `?key=`; button enabling matches phase; confirm on Reset players |
| TC-U-20 | XSS | Join as `<img src=x onerror=alert(1)>`: stored as `img srcx onerror` (symbols removed, cut to 16) and rendered as text; no script runs |

## 18.6 Test cases: bots (TC-T)

| ID | Case | Expected |
|---|---|---|
| TC-T-01 | Options | All flags parse; invalid values exit non-zero with a message |
| TC-T-02 | Labeling | Every joined bot appears as `BOT-<tag>-NN`; a second run with a new tag adds new players, not overwrites |
| TC-T-03 | Summary and stop | Summary lines every 5 s; Ctrl+C prints totals and exits 0 |
| TC-T-04 | Power | With `--power` each bot uses its power-up once; second use is never attempted |

## 18.7 Test cases: infrastructure and Kubernetes (TC-I, TC-K)

| ID | Case | Expected |
|---|---|---|
| TC-I-01 | Plan and apply | `terraform plan` adds 27 resources (24 with an existing profile); apply succeeds in 3 to 5 min; rebuild from scratch in under 25 min |
| TC-I-02 | Zones | Both subnets are in zones returned by the offerings lookup |
| TC-I-03 | Security groups | Inbound rules exactly as Figure 13.1 (`aws ec2 describe-security-groups`) |
| TC-I-04 | IMDS | `http_tokens=required`, `http_put_response_hop_limit=2` on server and launch template |
| TC-I-05 | ASG | min 1, desired 1, max 3, health check EC2, warm-up 180, grace 300, target group attached, policy target 60 |
| TC-I-06 | ALB | Listener 80, health check path `/api/health`, idle timeout 120 |
| TC-I-07 | Bucket | Exists, public access fully blocked |
| TC-I-08 | Outputs | All outputs listed in 13.8 present and non-empty |
| TC-I-09 | Destroy | After destroy, the two empty-list checks print `[]` |
| TC-I-10 | Learner Lab mode | With `existing_instance_profile` set, 24 resources, no IAM calls |
| TC-K-01 | Objects | Namespace, Redis, API, board, Service, Ingress, NetworkPolicy exist; no `YOUR_` or `REPLACE_` strings remain |
| TC-K-02 | API spec | No `replicas`; requests 250m, limits 500m |
| TC-K-03 | Spread | With 2 nodes, API pods land on both |
| TC-K-04 | Downward API | `/api/health` reports different pod names across calls |
| TC-K-05 | Scale up | Under 5 bots HPA desired rises within 90 s |
| TC-K-06 | Scale down | After load stops, pods drop to 2 within about 2 minutes |
| TC-K-07 | Probes | No API pod restarts during a full battle (`kubectl get pods` restart count 0) |
| TC-K-08 | RBAC | The four `auth can-i` answers in section 14.5 |
| TC-K-09 | Ingress and SSE | `/api/health` and `/` route correctly; `curl -N $ALB/events` shows chunks at about 4 per second |
| TC-K-10 | Pod loss | Delete one API pod during a round: no visible outage, new pod within 30 s |
| TC-K-11 | Node loss | Stop one worker: ALB target unhealthy within about 20 s; game continues |
| TC-K-12 | Logs | No per-tap log lines |

## 18.8 Test cases: security, load, end-to-end

| ID | Case | Expected |
|---|---|---|
| TC-S-01 | S3 least privilege | `list_objects_v2` from a pod: `AccessDenied`; save through the board works |
| TC-S-02 | NetworkPolicy | Probe pod `BLOCKED`; API pod `True`; policy deleted then probe `PONG` |
| TC-S-03 | Host key | Wrong key: 403 on all `/host/*` |
| TC-S-04 | Secrets in Git | `git ls-files` shows no `.pem`, state, tfvars, kubeconfig; pre-commit scan passes |
| TC-S-05 | Admin ports | 22 and 6443 only from the operator `/32` |
| TC-S-06 | Container hardening | `kubectl get pod -o yaml` shows uid 10001, read-only root filesystem, dropped capabilities; no service account token in API pods |
| TC-S-07 | IMDSv2 | `curl http://169.254.169.254/latest/meta-data/` without a token returns 401 on the node |
| TC-S-08 | Public access block | All four flags true |
| TC-S-09 | Data | No fields beyond those in chapter 8 are stored |
| TC-S-10 | Dependency audit | `pip-audit` reports no known high issues for pinned versions or exceptions are logged |
| TC-L-01 | Pods react | Round with 5 bots: ready pods from 2 to at least 6 within 90 s |
| TC-L-02 | Run A | Cloud wins; p95 over 500 ms early, under 500 ms after about 60 s **[M]** |
| TC-L-03 | Run B | Close game; players win in at least half of 4 runs **[M]** |
| TC-L-04 | Rehearsal | 10 rounds with real people: each side wins at least 3 |
| TC-L-05 | Double power | Two power-ups at once: cloud wins |
| TC-L-06 | Pending | Finale shows Pending pods with the insufficient-CPU reason |
| TC-L-07 | New machine | A new worker joins; node column appears; Pending pods start on it; measure time |
| TC-L-08 | Scale-in | Pods back to 2 within 2 minutes; extra worker leaves within 10 to 15 minutes; stale node deleted |
| TC-L-09 | Machine self-healing | Terminate a worker by hand: ASG launches a replacement; measure time |
| TC-L-10 | Finale load | 100 bots for 10 minutes: bot-side errors 0; board stays responsive |
| TC-E-01 | Compose round | Full round locally with 6 bots finishes with a winner |
| TC-E-02 | First-time player | A new person scans and fires within 30 s |
| TC-E-03 | AWS round | A round on AWS with a real phone |
| TC-E-04 | Video dry run | Complete takes recorded; fallback video exists before the live demo |
| TC-E-05 | Rebuild | Destroy and rebuild from the written steps only |
| TC-E-06 | Results graph | `results_graph.py` produces a correct figure from an S3 file |

## 18.9 Definition of done for a task

A task is done when: its acceptance checks pass; the listed tests pass; linters pass; `plan.md` is ticked with the date and the evidence line; any decision made is in `decision.md`; and no secret or ignored file is staged.
