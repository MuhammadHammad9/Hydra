# 4. Game design specification

This chapter is the **rulebook**. The board service implements it; the phone page displays it; the bots and tests exercise it. Numbers in `code font` are defaults of environment variables (Appendix C).

## 4.1 Rules at a glance

| Rule | Value | Variable | Where enforced |
|---|---|---|---|
| Round length | 150 s | `ROUND_SECONDS` | board |
| Warmup (breach does not count) | first 45 s | `GRACE_SECONDS` | board |
| Win threshold for players | p95 latency at or above 500 ms | `THRESHOLD_MS` | board |
| Breach duration to win | 20 s in a row | `BREACH_SECONDS` | board |
| p95 window | last 10 s of served requests | constant `WINDOW_S` | board |
| Minimum samples for a p95 | 5 | constant `MIN_SAMPLES` | board |
| CPU per normal tap | 50 ms of thread CPU time | `WORK_MS` | api |
| Power-up multiplier | 5 (so 250 ms per tap) | `HEAVY_MULT` | api |
| Power-up duration | 10 s | `POWER_SECONDS` | api |
| Power-ups per player per round | 1 | fixed | api (Redis NX key) |
| Rate limit per player | 12 requests per second, then HTTP 429 | `RATE_LIMIT` | api |
| Client fire rate | 1 request per 100 ms, at most 3 in flight | constants in phone page | phone |
| Max players | 300 | `MAX_PLAYERS` | api |
| Banner display after round | 8 s | constant `BANNER_S` | board and pages |

## 4.2 Phases and transitions

The board owns one finite-state machine with four phases.

![Figure 4.1: Game state machine](img/fig_states.svg)

| From | Event | To | Side effects |
|---|---|---|---|
| LOBBY | Host presses **Start round** | WARMUP | `round_id += 1` (Redis `storm:round_id`), delete `storm:score`, set `start = now`, `end = now + ROUND_SECONDS`, clear breach and history |
| WARMUP | `now - start >= GRACE_SECONDS` | BATTLE | Breach counter starts at 0 |
| BATTLE | p95 >= threshold continuously for `BREACH_SECONDS` | OVER (winner = players) | Freeze leaderboard, store `winner_at` |
| WARMUP or BATTLE | `now >= end` | OVER (winner = cloud) | Same |
| OVER | Host presses **Start round** | WARMUP | As above |
| any | Host presses **Reset round** | LOBBY | Keep players; clear clock, winner, breach; keep last results in memory until next start |
| any | Host presses **Reset players** | LOBBY | Delete `storm:players` and `storm:score`; every phone gets 403 on its next fire and shows P5 |

Rule notes:

- The win check runs only in BATTLE. A breach during WARMUP is ignored, and the counter starts from zero when BATTLE begins. This gives the autoscaler a fair start; without it two cold pods would lose every round in seconds.
- If the p95 is undefined (fewer than 5 samples in the window) the breach counter resets to 0 **[P]**. Silence is not a breach.
- A round has exactly one winner. If the clock expires on the same snapshot tick as a completed breach, the players win (checked first).
- Phase is derived on every snapshot tick (250 ms), so transitions have at most 250 ms jitter.

## 4.3 What counts as a tap

| Situation | Burns CPU | Adds score | Publishes event | Response |
|---|---|---|---|---|
| Valid tap, normal | 50 ms | +1 | yes | 200 |
| Valid tap, power-up active | 250 ms | +5 (`HEAVY_MULT`) | yes, `h=true` | 200 |
| Rate limit exceeded | no | no | no | 429 |
| Unknown player | no | no | no | 403 |
| Any phase (lobby, warmup, battle, over) | yes | yes in Redis | yes | 200 |

**Δ prototype / D-020:** the API never refuses taps by phase. Practice taps in LOBBY and the long finale (100 bots for 10 minutes, far beyond one round) both need real load outside a round. To stop post-round taps from changing the final standings, the **board freezes the leaderboard** at the moment of OVER and shows the frozen copy until the next Start. Scores in Redis keep rising; they are cleared on Start.

## 4.4 Latency definition (the game's single measure)

The game does not use the phone's round trip. Latency means **server-side processing time of one request, from the moment the pod's ASGI layer receives it to the moment the handler has finished burning CPU**.

| Design point | Decision | Reason |
|---|---|---|
| Where measured | A tiny ASGI middleware stores `t0 = perf_counter()` at request entry; the handler computes `ms = (perf_counter() - t0) * 1000` after the burn | Includes time spent waiting for a free worker thread, which is the queueing the autoscaler is meant to remove (**Δ prototype**: the prototype started its timer inside the handler and would under-report when the thread pool was saturated) |
| What it excludes | Network from phone to ALB, TLS, ALB and Traefik hops | Distance from Pakistan to the region would otherwise decide the game (about 250 ms to us-east-1) |
| Window | Events received by the board in the last 10 s (by board receive time) | Recent enough to react, long enough to smooth |
| Statistic | p95, nearest rank on the sorted window: index `round(0.95 * (n - 1))` **[P]** | Simple, deterministic, testable |
| Minimum n | 5 | Avoid wild values from tiny samples |
| Display | Integer milliseconds, or `-` when undefined | |

Why this is a fair proxy: queueing time inside the pod grows with CPU saturation, which is exactly what HPA scaling reduces, so players are fighting the autoscaler and nothing else.

## 4.5 Power-up

| Property | Value |
|---|---|
| Activation | `POST /api/power` with `X-Player` |
| Effect | Sets Redis key `storm:heavy:<player>` with a 10 s expiry; while it exists every tap by that player costs `HEAVY_MULT x WORK_MS` |
| Limit | One per player per round, enforced by `SET storm:power_used:<round_id>:<player> 1 NX EX 3600`; the second attempt returns 409 |
| Phase | Allowed in WARMUP and BATTLE (and technically in LOBBY, but the phone disables the button) |
| Visibility | Board shows a count of players with an active power-up (`heavy_now`) and colours their dots with a ring |
| Strategy | One power-up from one player already produces about 2.5 vCPU of demand (10 taps/s x 250 ms), so bursts overwhelm two pods but not eight. Staggered power-ups, one every ten seconds, keep demand above capacity longer than the autoscaler can respond |

## 4.6 Scoring and leaderboard

- Score is the sum of points: 1 per normal tap, `HEAVY_MULT` per power-up tap (**[P]**, `ZINCRBY storm:score`).
- Leaderboard shows the top 5 by score with name, colour and a BOT label for bots; the phone shows the player's own score and rank.
- Ties are broken by Redis sorted-set order (lexicographic by player id); tie order is not part of the game contract.
- The leaderboard is a *vanity* measure. Winning is a team result (players vs cloud).

## 4.7 Bots in the game

Bots are first-class players for load but never disguised. The API enforces the `BOT-` prefix when `bot=true` (**[P]**). The board shows a BOT tag next to the name and counts humans and bots separately (`humans`, `players`). A video or class demo MUST state when bots are running. Bots may be capped at 100 per run because the HPA, Redis and the ALB are the real limits, not the bot machine.

## 4.8 Balance model and starting values

The game is only fun if it is close. The balance depends on four numbers: `WORK_MS`, `HEAVY_MULT`, per-pod CPU request/limit and the node capacity. Chapter 15 contains the capacity model. Its conclusions, all **[M]** (to be measured in M6):

| Scenario | Model result with defaults | Meaning |
|---|---|---|
| 5 steady players, no power-ups | Cloud wins; after about 55 s the cluster has 8 or more pods and utilisation settles near 0.69 of capacity, only slightly below the breach point | The starting point is correct but fragile; a 10 percent error in `WORK_MS` flips it |
| 5 steady players with power-ups staggered every 10 s from t = 60 | Players win at about t = 79 | Skilled play beats the cloud; this is the intended lesson |
| 5 players, two power-ups at the same instant | Cloud wins; the breach lasts about 10 s | One burst is absorbed; timing matters |
| Same as the second row with `HEAVY_MULT=4` and `WORK_MS=35` | Cloud wins | These values are too weak; they are the lower bound for tuning |

The tuning loop is in chapter 15: change one variable at a time, run bots (Run A and Run B), and stop when the first row is a cloud win, the second row is a players win in at least half of the runs, and the third row is a cloud win.

## 4.9 Edge cases and decisions

| Case | Behaviour |
|---|---|
| Start pressed during a round | Treated as a new round: id increments, scores cleared. The host UI asks nothing; the button is disabled in WARMUP and BATTLE to prevent accidents |
| Two hosts press Start at once | Second call wins; state changes are guarded by one `asyncio.Lock` |
| Player joins mid-round | Allowed; score starts at 0; power-up still available |
| Player opens two tabs | Same `localStorage` id; both can fire; rate limit applies per player id, not per tab |
| Player name collision | Allowed; ids are unique, names are labels |
| Name contains symbols | Sanitised to `[A-Za-z0-9 _-]`, trimmed, 16 characters; empty result returns 400 (**[P]**) |
| Bot name | Forced prefix `BOT-`; runs add a tag (`BOT-x3f-07`) so two runs never collide **[P]** |
| Board restarts mid-round | Round resets to LOBBY with players intact in Redis; documented trade-off D-010 |
| Redis restarts mid-round | Players, scores and the power-up flags vanish; phones get 403 and show P5; the board recovers its subscription within 1 s |
| All pods busy at the end of the round | Cloud wins by clock; this is a legitimate outcome |
| Clock skew between pods | Irrelevant: the board stamps events with its own receive time |
| Extremely slow request (over 5 s) | Counted at its true latency; the ALB timeout (120 s) is not reached |
