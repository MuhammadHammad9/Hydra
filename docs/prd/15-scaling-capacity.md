# 15. Scaling, capacity and balance

The game is only good if it is close. This chapter explains the capacity arithmetic, shows an illustrative model of the control loop, and fixes the tuning procedure for milestone M6. **The model is not a measurement.** Its constants are design assumptions and every conclusion is tagged **[M]**.

## 15.1 Capacity arithmetic

| Quantity | Value | Source |
|---|---|---|
| vCPU on two `t3.medium` nodes | 4.0 | EC2 |
| Left for API pods after Redis, board, k3s, Traefik | about 3.6 | Estimate **[M]** |
| One holding player | 10 taps/s x 50 ms = 0.5 vCPU | 100 ms client interval |
| Five players | 2.5 vCPU | |
| One powered-up player | 10 taps/s x 250 ms = 2.5 vCPU | `HEAVY_MULT = 5` |
| Two idle-minimum pods | at most 1.0 vCPU (2 x 500m limit) | Limits |
| Ten pods | limited by nodes (about 3.6 vCPU), not by pods (10 x 0.5 = 5) | |

Consequence: the first minute always overloads two pods, so the HPA asks for eight or more. At ten pods the **nodes** are the limit. One powered-up player alone is about 70 percent of the whole cluster; two at once exceed it.

## 15.2 Illustrative control-loop model

The model advances one second at a time with these assumptions (the script is Appendix I):

| Assumption | Value |
|---|---|
| Demand | players x 10 taps/s x `WORK_MS`, with 5x for players in their power-up window |
| Capacity | `min(ready pods x 0.5, 3.6)` vCPU |
| Utilisation seen by the HPA | `min(demand / pods, 0.5)` divided by the 0.25 request, averaged over the previous 15 s window and delayed by one 15 s metrics period |
| HPA | Sync every 15 s, `desired = ceil(current x util / 0.5)` unless within 10 percent, scale-up by at most `max(100 percent, 4 pods)`, scale-down only after a 60 s stabilization, 2 pods per step |
| Pod start | 25 s from decision to ready |
| p95 | `3 x WORK_MS / (1 - rho)` where `rho = demand / capacity`, capped at 5000 ms; 5000 ms when `rho >= 0.97` |

![Figure 15.1: Model output for scenarios A and B](img/fig_capacity.png)

| Scenario | Model result | Reading |
|---|---|---|
| A: 5 steady players, no power-ups | Pods reach 8 or more at about t = 55 s; p95 falls under 500 ms at t = 55 s; **cloud wins**; `rho` settles near 0.69 | Close to the line: the steady state is only a few percent under the threshold |
| B: A plus a power-up every 10 s from t = 60 | `rho` rises to about 1.25; **players win at about t = 79 s** | Staggering beats a capped cluster |
| C: two power-ups at the same moment at t = 70 | Burst absorbed within about 10 s; **cloud wins** | A single burst is not enough |
| D: B with `HEAVY_MULT = 3` | Players still win | Even x3 is strong enough |
| E: B with `WORK_MS = 35`, `HEAVY_MULT = 4` | Cloud wins | Too weak; lower bound |

What the model says about design risk:

1. **Scenario A's margin is thin** (0.69 of capacity against a breach at about 0.70). Any real overhead not in the model (Traefik, GIL contention, Redis latency) pushes the players' side up. Tuning must anchor on measured steady-state p95 under 5 bots.
2. **Power-ups dominate.** One power-up is worth about five normal players. If power-ups feel too decisive, lower `HEAVY_MULT` to 3 or 4 before touching anything else.
3. **The lag is real.** The model's first extra pod is ready at about 40 s and eight pods at about 55 s. The warmup of 45 s is the design response; if measured lag is longer, increase `GRACE_SECONDS` rather than weakening the players.

## 15.3 Tuning procedure (milestone M6)

Pin machines first (section 13.5, rule 1). Open three watch windows:

```
kubectl -n storm get hpa -w          # autoscaler decisions
kubectl -n storm get pods -o wide -w # pods appearing, and where
kubectl -n storm top pods            # fresh CPU numbers on demand
```

Run A and Run B (chapter 12). Record per run: winner, peak pods, highest battle p95, seconds from Start to the first HPA scale-up, and the p95 at t = 60 s. Change **one** knob at a time:

| Observation | Change |
|---|---|
| Players win Run A (cloud never recovers) | Lower `WORK_MS` to 35, or raise `THRESHOLD_MS` to 700 |
| Cloud wins Run B easily | Raise `WORK_MS` to 70, or `HEAVY_MULT` to 6, or lower `BREACH_SECONDS` to 15 |
| HPA reaches 10 within seconds and nothing changes after | Lower `maxReplicas` to 8 so capacity runs out earlier and the fight is about timing |
| Pods sit Pending in a normal round | Lower `maxReplicas` to 8 or the API CPU request to 200m |
| API pods restart during battle | Liveness failing: raise its `timeoutSeconds` to 10, or lower `WORK_MS` |
| Board numbers jump | Normal under 5 samples; the board shows `-` |
| Latency is high with idle pods | Check Traefik CPU and the Redis pod |

Stopping rule: Run A is a cloud win in 3 of 3, Run B is a players win in at least 2 of 4, and the two-power-ups-at-once test is a cloud win. Then rehearse with real people (TC-L-04).

## 15.4 Machine loop capacity

| Item | Value |
|---|---|
| Trigger | Average worker CPU above 60 percent for about 3 consecutive one-minute points |
| Added | One machine per alarm period (target tracking may add several if far above target) up to `max_size` |
| Time to useful | about 5 to 6 minutes (alarm 3, launch 1, k3s install and Ready 1 to 2) **[M]** |
| Scale-in | After about 15 minutes of CPU below the target-tracking lower bound |
| What it cannot do | React to Pending pods directly (idle pods use no CPU); the Cluster Autoscaler or Karpenter would. This limitation is stated in D-013 |

Finale design to make the CPU proxy work: 100 bots at 2 requests per second keep the existing pods fully busy, so worker CPU is above 60 percent while Pending pods wait. The machine loop therefore fires. This is a property of the demo load, not of the proxy in general.

## 15.5 Scale-in behaviour

HPA waits 60 s below target and removes at most 2 pods per 15 s, so ten pods fall to two in about 2 minutes after the bots stop. The extra worker leaves 10 to 15 minutes later. The board shows terminating pods as grey boxes for 4 s before removal.

## 15.6 Load levels and expected observations

| Load | Players or bots | Expected pods | Expected p95 | Expected machine action |
|---|---|---|---|---|
| Idle | 0 | 2 | none | none |
| Class demo | 5 players | 6 to 10 after 60 s | 200 to 600 ms | none |
| Heavy demo | 5 players + 3 to 5 power-ups | 10 | above 500 ms for several seconds | none (pinned) |
| Finale | 100 bots at 2 req/s | 10 to 20 | above 1000 ms until a machine joins | ASG +1 or +2 workers |
| Aftermath | 0 | back to 2 in about 2 min | none | worker leaves after 10 to 15 min |
