# Flash-sale simulator (`tools/flash_sim.py`)

Task T-048, decision draft D-064 (`docs/proposals/D-064.md`). **Everything this tool prints is a model output [M], never a measurement.** It exists so that each paid AWS tuning session (T-060, T-061) starts with a prediction and a short list of knob values worth trying, instead of a guess.

Course link: weeks 10 and 11 (cloud simulators such as CloudSim: model the data centre, the workload and the provisioning policy, then compare policies offline before paying for them). Real-world link: ticket drops and flash sales, where operators forecast the spike and pre-warm capacity because reactive autoscaling arrives too late.

## What it models

One round, in 0.5 s steps (1 s during calibration):

| Part | Model | Source |
|---|---|---|
| Clients | Closed loop. A bot sends at `--rate` (default 10/s) with at most `--max-in-flight` 3 taps outstanding; a phone sends every 100 ms with one tap in flight. Rates above `RATE_LIMIT` 12/s become cheap 429s | `tools/bots.py`, T-034, D-019 |
| Power-ups | A powered client's taps cost `WORK_MS x HEAVY_MULT` for `POWER_SECONDS`; bots draw the moment in [10, duration - 20] s like `bots.py --power` | D-021, D-022 |
| Pods | Processor sharing on a 500m CPU limit. Below saturation p95 = `WORK_MS x (2.8 + 0.145 x rho/(1-rho))` (fitted on the 6, 8 and 10 pod plateaus of tuning run 1: 176, 155, 147 ms). At saturation every slot is full and p95 = `spread x WORK_MS x slots / capacity` (Little's law). When heavy taps are at least 5 % of the served taps, the p95 is a heavy tap | k8s/20-api.yaml, [M] |
| Node CPU | API pods can use at most 1.8 vCPU per `t3.small` node (PRD 15.1: 3.6 on two nodes) | D-050, [M] |
| HPA | Sync every 15 s; metric = average utilisation of the request over a 15 s window that ends `metrics_lag` seconds ago; 10 % tolerance; pods without a fresh metric count as 0 % on scale-up and 100 % on scale-down (Kubernetes rule); scale up by at most max(100 %, 4 pods) per 15 s with no stabilisation; scale down after a 60 s window, 2 pods per 15 s | D-012, D-035, Kubernetes HPA docs |
| Pod start | `pod_ready_delay` from the HPA decision to Ready, plus 10 s image pull on a fresh node | [M] fitted |
| Pending | Pods are placed while `nodes x 1.93 - 0.40` vCPU of allocatable covers their 250m requests (13 API pods on two nodes); the rest stay Pending until a node is Ready | [M] |
| Worker ASG | One CloudWatch datapoint per minute (average node CPU). Target tracking adds workers after 3 datapoints above 60 %; a node is Ready 150 s after launch; max 3 workers | D-013, D-014, PRD 15.4 |
| Game rule | Board p95 over the last 10 s, nearest rank `round(0.95 x (n-1))`, undefined below 5 samples (same function as `board_rules.percentile`); in BATTLE only taps that arrived after BATTLE began (D-061); the breach counter needs `BREACH_SECONDS` in a row in BATTLE; the cloud wins at the end of the round | D-039, D-061 |
| Cost | `COST_PER_HOUR` 0.10 for server plus one worker, plus 0.026 per further node (booting nodes are billed); a prewarmed node also pays its lead time | D-061 [M] |

Three scaling strategies (`--strategy`):

- `reactive`: what the cluster does today (HPA from 2 pods, ASG target tracking).
- `prewarm`: the ticket-drop pattern. `minReplicas` is raised to `--prewarm-pods` (default 8) before Start and `--prewarm-nodes` workers are Ready at Start (a scheduled action), paid for `--prewarm-lead` seconds before Start.
- `step`: the worker ASG uses a step policy on a one-minute alarm (+1 worker above 60 % CPU, +2 at 80 %) instead of target tracking's three datapoints.

## What it does not model

- Per-node packing (it schedules by total allocatable), anti-affinity, the server's taint, image pulls on old nodes.
- Redis, Traefik, the ALB and the network. Latency is the server-side `ms` the board sees (D-009), not what a phone sees.
- CFS throttling in detail: the low-load p95 of about 3 x `WORK_MS` is a fitted constant, not derived.
- Client time-outs (30 s in `bots.py`), retries and 5xx answers. In the finale the model's p95 goes far above anything calibrated (tens of seconds); read only the timing columns there.
- The HPA's 5-minute CPU initialisation period and readiness delay beyond the simple "no fresh metric = 0 %" rule.
- Human players' real behaviour (they stop, rest and restart); phones are modelled as always holding.
- Scale-in of workers (10 to 15 minutes, longer than a round).

## Commands (PowerShell, from the project folder)

```powershell
# One round with today's settings, a trace every 5 s and a figure
.\.venv\Scripts\python.exe tools\flash_sim.py run --trace
.\.venv\Scripts\python.exe tools\flash_sim.py run --power --png "$env:TEMP\runB.png"

# Any knob is a flag: --work-ms, --heavy-mult, --threshold-ms, --breach-seconds, --grace-seconds,
# --max-pods, --bots, --rate, --humans, --strategy, --pod-ready-delay, --metrics-lag, --spread ...
.\.venv\Scripts\python.exe tools\flash_sim.py run --bots 12 --rate 8 --power

# Fit the uncertain parameters to a tuning log or saved round JSON files
.\.venv\Scripts\python.exe tools\flash_sim.py calibrate evidence\T-060-tune-set1.log
.\.venv\Scripts\python.exe tools\flash_sim.py calibrate --all evidence\T-060-tune-set1.log   # also unfair runs
.\.venv\Scripts\python.exe tools\flash_sim.py calibrate "$env:TEMP\round-3-1766000000.json"

# One knob at a time (PRD 15.3) for Run A and Run B, with a recommendation
.\.venv\Scripts\python.exe tools\flash_sim.py whatif
.\.venv\Scripts\python.exe tools\flash_sim.py whatif --knob breach_seconds --values 20,25,30 --trials 40

# Reactive vs prewarm vs step scaling for Run A, Run B or the 100-bot finale
.\.venv\Scripts\python.exe tools\flash_sim.py compare --scenario finale --png "$env:TEMP\finale.png"
```

`--png` needs matplotlib (already in `tools/requirements.txt`). Every run is deterministic: randomness (power-up moments, the phase of the HPA sync in `whatif`, latency noise) comes from `--seed`.

`calibrate` reads two formats: the tuning log (`# run N (A|B)`, `  t=  55 battle p95=623 breach=0.58 pods=2`, `RESULT run=1 kind=A winner=cloud ...`) and a saved round (`results/round-*.json`; it uses `p95_ms_over_time`, `bots`, `humans`, `winner`, and `scaling_timeline` when present; older files without it give p95 only). Fair runs start from 2 pods with a clear load onset; the rest are listed and skipped (or simulated from their start with `--all`). The tuning log of set 1 predates D-061, so calibration replays it with the old rule (warm-up taps count in the first battle window).

## Calibration on the real evidence (2026-12-20)

Input: `evidence/T-060-tune-set1.log`. Output of `calibrate` [M]:

```
[M] model output, not a measurement: calibration against 7 observed runs
  skip T-060-tune-set1#run2 (A): started with 10 pods (unfair, not from 2)
  skip T-060-tune-set1#run3 (A): started with 10 pods (unfair, not from 2)
  skip T-060-tune-set1#run4 (B): started with 10 pods (unfair, not from 2)
  skip T-060-tune-set1#run5 (B): started with 10 pods (unfair, not from 2)
  skip T-060-tune-set1#run6 (B): light unknown load for 16 samples before the onset 78 s
fitted pod_ready_delay=15 s  metrics_lag=37.5 s  spread (latency factor)=1.4
objective with the PRD 15.2 guesses (start 25 s, lag 15 s) 3.645 -> fitted 1.575
4 (delay, lag) pairs score within 5 % of the best; delay + lag in 52.5..60 s (the data pins the sum better than each part)
run                      kind start onset pods rms p95 err % scale-up err s   winner
T-060-tune-set1#run1     A        2     1     1.01        60             +2     MISS  (PRD guesses: pods 1.49, p95 35 %)
T-060-tune-set1#run7     B        2     2     0.00        10              -    match  (PRD guesses: pods 2.58, p95 124 %)
```

Reading it:

- **Only 2 of 7 runs are fair**, which is very little data. Runs 2 to 5 began with 8 to 10 pods left from the round before (the plan.md T-060 note); run 6 had a light load for a minute before the bots really started.
- **The fitted values are now the defaults** in `Params`: pod start 15 s, metrics lag 37.5 s, latency factor 1.4. The data fixes the sum (about 50 to 60 s from load to a new Ready pod) much better than each part. The PRD 15.2 guess (25 + 15 = 40 s) was too fast: with it the model scales 2 to 6 pods about 15 s early, which is why its pod error is larger.
- **Pod error:** run 1 is within 1 pod RMS over the whole round, first scale-up 2 s late (68 s against 66 s, and the log samples only every 3.5 s); run 7 never scales in 67 s in the log or in the model.
- **p95 error:** the two runs disagree. At 2 saturated pods run 1 (Run A) shows about 800 ms in warm-up and 600 to 720 ms in battle, run 7 (Run B) 1,000 to 1,280 ms before most power-ups could have fired. One latency factor cannot fit both; the fit takes 1.4 (run 7 within 10 %, run 1 60 % too high). With `--spread 1.07`, run 1 alone fits within about 20 %.
- **Winner:** the model gets run 7 right (players). It calls run 1 for the players, but the real run 1 was a cloud win by 1.3 s (breach reached 18.7 of 20 s before the new pods were Ready at about 62 to 66 s). Run A is a knife edge: a few seconds of HPA timing decide it.
- `calibrate --all` (also simulating the 10-pod starts and run 6) gives the same pod start and metrics lag (15 s, 37.5 s; near-best sums 47.5 to 60 s) but pulls the latency factor down to 0.8, because the 10-pod Run A rounds (runs 2 and 3) fit within 5 to 6 % and run 6 fits badly whatever the factor (its load is unknown). The Run B rounds at 10 pods are off by 82 to 128 % on p95: the model's power-up latency is the weakest part, and the reason Run B predictions deserve the least trust.

## What-if (one knob at a time) on the calibrated model

`whatif --trials 20` [M]; P(A cloud) and P(B players) are shares of 20 seeded trials (random HPA phase, power-up moments, 10 % latency noise); P(rule) = P(A cloud)^3 x P(at least 2 of 4 Run B players wins), the stopping rule of PRD 15.3:

```
work_ms (current 50)
  value    Run A A p95@60    Run B B breach P(A cloud) P(B players)  P(rule)
     35  players      739  players     20.0       0.05         0.95     0.00
     50  players     1050  players     20.0       0.00         1.00     0.00
     70  players     1467  players     20.0       0.00         1.00     0.00
threshold_ms (current 500)
    800  players     1050  players     20.0       0.15         0.80     0.00
breach_seconds (current 20)
     25  players     1050  players     25.0       0.25         0.75     0.01
     30  players     1050  players     30.0       0.65         0.40     0.14
max_pods (current 10)   every value: P(A cloud) 0.00, P(B players) 1.00
heavy_mult (current 5)  every value: P(A cloud) 0.00, P(B players) 1.00
grace_seconds (current 45)
     55  players     1050  players     20.0       0.65         0.40     0.14
     60    cloud     1031    cloud     15.5       1.00         0.15     0.11
     65    cloud     1050    cloud     10.5       1.00         0.15     0.11

Recommendation [M] model output, not a measurement: set breach_seconds=30 (P(rule) 0.14); confirm on AWS with Run A x3 and Run B x4 (T-060).
```

(rows shortened; run the command for the full table). With the Run-A-only latency factor (`--spread 1.07`) the same two knobs lead: `breach_seconds=30` and `grace_seconds=55` both give P(rule) 0.21.

What the model says [M], in plain words:

1. **The fight is about timing, not size.** With 5 bots the first new pods are Ready about 60 to 68 s after Start, and the players need only 45 + 20 = 65 s. Knobs that change the size of the load (`WORK_MS`, `HEAVY_MULT`, `max_pods`) hardly move Run A, because 2 pods are saturated for the whole first minute whatever their value. Knobs that move the clock (`BREACH_SECONDS`, `GRACE_SECONDS`) do.
2. **Recommended first experiment:** `BREACH_SECONDS` 30 (or, as the PRD 15.2 risk note suggests for a lag longer than planned, `GRACE_SECONDS` 55). Try one of them, not both.
3. **No single knob reaches a good chance of the stopping rule** (best P(rule) about 0.14 to 0.21). Once the cloud has caught up, a single power-up saturates 10 pods for only 10 s, shorter than the breach window; the players need overlapping power-ups. Expect T-060 to need a second knob after the first set (for example `POWER_SECONDS`), one at a time.
4. Run A today (D-038 constants, D-061 rule) is predicted to go to the players most of the time; the real run 1 was a cloud win by 1.3 s. Both say the same thing: today's settings are on the edge.

## Strategy comparison

`compare` [M]:

```
scenario A       winner  capacity at  first scale-up  peak pods  pending  nodes  cost $
reactive         players       -            -              2         0       2    0.0018
prewarm          cloud         2 s         68 s           10         0       2    0.0042
step             players       -            -              2         0       2    0.0018

scenario finale (100 bots x 2/s, HPA max 20, 600 s)
strategy  peak pods  pending  nodes  extra worker Ready at  cost $
reactive        20        7      4          390 s         0.0206
prewarm         20        0      4          330 s         0.0262
step            20        7      4          270 s         0.0236
```

- Pre-warming (minReplicas 8 before Start) removes the spike entirely for the cost of nothing extra on nodes already paid for: the game then becomes a cloud win every time. That is the real-world lesson of a flash sale, and the reason the game deliberately starts at 2 pods.
- In the finale, a step policy on a one-minute alarm gets the extra worker Ready about 2 minutes before target tracking (270 s against 390 s), for about 15 % more cost in a 10-minute window; prewarming one worker removes the Pending pods but pays for the idle worker during its lead time.
- `step` and `reactive` are identical in Run A and B because the ASG never triggers in a 150 s round (it needs a full minute of high CPU plus boot time).

## Use it before every AWS tuning session

1. After any change to constants, run `whatif` for the knob you plan to change and `run --trace` for the chosen value; write the predicted winner, first scale-up and p95 at 60 s next to the real numbers in `plan.md` Measurements (labelled [M]).
2. On AWS, wait until the HPA is back at 2 pods before each Start (otherwise the run is not comparable; the calibrator skips it).
3. After the session, copy the tuning log or download the saved rounds and run `calibrate` on all of them. If the fit moves a parameter, the next `whatif` uses the new defaults (pass them as flags, or update the defaults in `Params` with a note here).
4. Never present a simulator number as measured. In the viva: "the simulator predicted X [M]; on AWS we measured Y".

## Sources

- Kubernetes, Horizontal Pod Autoscaling (algorithm, tolerance, missing metrics, default behaviour): https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/
- AWS, Scheduled scaling for Amazon EC2 Auto Scaling: https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html
- AWS, Step and simple scaling policies: https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-simple-step.html
- Calheiros et al., CloudSim: a toolkit for modeling and simulation of cloud computing environments, Software: Practice and Experience 41(1), 2011 (the course's simulator reference).
