# 12. Bots and load tools

## 12.1 Purpose

Bots solve two problems: they fill empty seats when fewer than five people are present, and they generate the large load for the finale. They are **labeled players**, never hidden load. A bot that is not named `BOT-...` is a defect.

## 12.2 `tools/bots.py` specification

| Aspect | Specification |
|---|---|
| Language and libraries | Python 3.10+, `aiohttp`, standard library only otherwise |
| Interface | `python tools/bots.py --url URL [options]` |
| Options | `--url` base URL (required); `--bots` count (default 5); `--rate` taps per second per bot (default 8); `--duration` seconds (default 60); `--max-in-flight` per bot (default 3); `--power` each bot uses its power-up once at a random time; `--tag` name tag (default: random 3 characters); `--seed` random seed for reproducible timing |
| Start-up | Each bot calls `POST /api/join {name: "<tag>-NN", bot: true}`; the server returns the id and forces the `BOT-` prefix, giving `BOT-<tag>-NN` |
| Loop | Each bot sends one `POST /api/fire` every `1/rate` seconds with jitter of plus or minus 20 percent, never more than `max-in-flight` outstanding; a 429 reduces the next delay by none (the server limit simply holds) |
| Power-up | With `--power`, at a uniform random time in `[10 s, duration - 20 s]` the bot calls `POST /api/power` once; a 409 is ignored |
| Statistics | Every 5 s prints `t=15s sent=... ok=... 429=... err=... median_ms=...  p95_ms=...` where the latency is the client's round trip, not the game's server latency |
| Stop | Ctrl+C or end of duration: cancel tasks, print totals, exit code 0 |
| Failure handling | A join failure retries three times then drops that bot; a 403 rejoins once |
| Safety | Refuses a `--bots` value above 300 unless `--force` is given; refuses non-HTTP URLs |
| Output | Plain text; no colours (works in PowerShell and CI) |

## 12.3 Standard runs

| Run | Command | Purpose | Expected result (after tuning) |
|---|---|---|---|
| Smoke | `python tools/bots.py --url $URL --bots 2 --rate 4 --duration 20` | Wiring check | `err=0` |
| Run A | `--bots 5 --rate 10 --duration 150` | Steady players, no power-ups | Cloud wins, p95 above 500 ms early |
| Run B | `--bots 5 --rate 10 --duration 150 --power` | Players using power-ups at random | Close game |
| Fill seats | `--bots 3 --rate 6 --duration 150 --tag fill` | Make a 2-human round look like 5 players | Labeled on board |
| Finale | `--bots 100 --rate 2 --duration 600 --power` | Overload for the machine loop | Pods Pending, new worker joins |

On a Windows laptop use `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`; allow scripts once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 12.4 Laptop capacity of the bot runner

One asyncio process comfortably holds 100 bots at 2 taps per second (200 requests per second) on a normal laptop. The practical ceiling is the laptop's network and the Wi-Fi, not CPU. If the Wi-Fi drops requests, run the bot tool on the operator's second machine or through a phone hotspot and report `err` counts in the evidence.

## 12.5 `tools/results_graph.py`

| Item | Specification |
|---|---|
| Input | A result JSON downloaded from S3 (`aws s3 cp s3://<bucket>/results/<file> -`) |
| Output | `p95.png`: p95 over time with the 500 ms line, the warmup boundary and the winner annotated |
| Library | `matplotlib` (kept out of the service images) |
| Use | Figure in the report (chapter 20 evidence list) |

## 12.6 Test helpers

| Helper | Purpose |
|---|---|
| `tests/fake_clock.py` | Deterministic time for the rules engine |
| `tests/load_profile.py` | Generate a synthetic event stream (rate, latency distribution) for the board unit tests |
| `fakeredis` | In-memory Redis for API and board tests |
| `moto` | Mock S3 for the save test |
