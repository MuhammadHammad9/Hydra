# progress.md: Tap Storm build log

Updated at the end of every phase (and when a phase stops waiting for a human). `plan.md` holds the tasks and checks; this file says what actually happened, in order. Newest phase last. Numbers go in the Measurements table in `plan.md`, not here.

| Phase | Status | Tasks done | Waiting on |
|---|---|---|---|
| M0 Repository and tooling | In progress (2 of 3 tasks need only the human) | T-003 | First commit and fresh-session smoke test (T-001); Terraform, AWS CLI, AWS identity, budget alarm, OBS (T-002) |
| M1 to M9 | Not started | | |

## M0 Repository and tooling (started 2026-12-15)

Done so far (T-001, partial):
- Kit files, `.gitattributes`, `.editorconfig`, hook installed; `git config core.hooksPath .githooks` set (repo-local).
- Hook tested: a staged `kubeconfig-test.yaml` was blocked (exit 1) and the hook passed again after cleanup. The literal fake `.pem` test from the plan was not run, because this project's own permission rule denies creating `*.pem` files; the hook's pattern for `.pem` is in `scripts/check_secrets.sh` and is unexercised.
- `python scripts/check_plan_coverage.py` prints `plan coverage: COMPLETE`; `bash scripts/verify.sh` passes the checks that could run (coverage, secret scan) and skips ruff, tests, pages, Terraform and manifest validation.

Also done after your yes:
- Python 3.12.10 installed with winget (user scope). `.venv` created with it; ruff 0.17.7 and pytest 9.2.0 installed there (the dev tools only; service dependencies come with M1). `.venv` is git-ignored.
- `ruff check` and `ruff format --check` found real problems in `scripts/check_plan_coverage.py` (one unformatted file, two lines over 100 characters); fixed. Both now pass. `pytest` runs and finds no tests, as expected before M1.
- T-003 ticked: you kept every default for Q-01 to Q-06 and D-042; recorded as D-044 (D-001 and D-002 are now settled by default).

T-002 partial (after your yes): Terraform v1.17.3 and AWS CLI 2.44.0 installed with winget (open a new shell to get them on PATH). Still open in T-002: OBS, docker buildx check, `aws sts get-caller-identity`, budget alarm.

Not done, and why:
- No commit yet: you said not yet. T-001 stays open until the first commit and a smoke test in a fresh `claude` session (`/memory`, `/agents`, 16 skills).
- T-002: Terraform, AWS CLI v2 and OBS are not installed; `aws sts get-caller-identity` and the $5 budget alarm need your AWS account. Docker, kubectl and git were found earlier; `docker buildx` was not checked.
- The GitHub repository Hydra: visibility not checked.

Decisions this phase: D-042 (poll period 2 s), D-043 (coverage script and kit additions), D-044 (open questions settled by defaults).

## M1 API service (started 2026-12-15)

Built test-first in `services/api/`: `app.py` (settings dataclass, pure ASGI timing and 1 KB body middleware, `/api/health`, `/api/join`, `/api/fire`, `/api/power`), `tests/` (30 tests named after TC-A-01 to TC-A-15 plus contract checks), `requirements.txt` (fastapi 0.115.6, uvicorn 0.32.1, redis 5.2.1), `Dockerfile`, `.dockerignore`.

Results:
- `pytest services/api`: 30 passed, five full runs in a row. One earlier full run failed the health-latency test while ruff ran at the same time, so it is sensitive to machine load.
- Real finding: with Python's default 5 ms GIL switch interval, `/api/health` took 100 to 440 ms for the first calls while 40 threads spun (FR-A-01 wants under 50 ms). Setting the interval to 0.5 ms fixed it locally. Recorded as D-045; must be re-measured on the pod in T-051.
- Another finding: uvicorn's access log writes a line per request, against FR-A-13; the Dockerfile now passes `--no-access-log`.
- A manual run of uvicorn without Redis: health 200, join returned the JSON 500 `{"detail":"Internal error"}` and logged one error line.
- Ticked T-010, T-011, T-012 after an independent review (no blocking issues). Fixed from it: chunked bodies bypassed the 1 KB limit (now buffered and rejected with 413); Redis errors were logged twice with a traceback by uvicorn (now one line, no traceback); error and 413 responses lacked `Cache-Control: no-store`; a failed power-up write burnt the player's one use (now released); human names starting `BOT-` and the bare name `BOT-` are rejected (D-023); a player record without a colour no longer crashes. Weak tests tightened (rejected taps are not scored or published; the Redis-down test now fails after the rate-limit step). 35 tests pass.
- Left as nits: `HLEN` then `HSET` is not atomic so `MAX_PLAYERS` can be overshot slightly (the PRD specifies this); transitive dependencies are unpinned beyond the three PRD pins; two timing tests (health under 50 ms, `ms` close to wall time) can flake on a loaded machine.

Not done: T-013 acceptance needs a Docker image build and a run as uid 10001; the Docker Desktop daemon was not running, so it was skipped, not passed. The `Dockerfile` itself is unbuilt and untested. Timings are from this Windows laptop, not the pod.

## M3 Board service logic (T-030 to T-033, built early because Docker is paused)

Docker Desktop is not reachable right now, so T-013 (API image build) and T-038 (board image build) wait. Work moved to what needs no Docker.

Built in `services/board/`: `app.py` (settings, Board state, snapshots, SSE, small endpoints, host actions, S3 save, background tasks), `board_rules.py` (percentile and the four-phase engine), `board_cluster.py` (Kubernetes reader), tests, `requirements.txt` and `Dockerfile` (written, not built). `static/` is empty until T-034 and T-035 write the pages.

Results: 96 board and API tests pass in two full runs. An independent review found no blocking issues; fixed from it: Redis outage at subscribe time killed the event task; a malformed event was treated as a Redis outage; the breach bar kept climbing after the cloud won; a middleware wrapped the SSE stream (now a per-response header); every client re-serialised every snapshot (now once); a dead client could leak a queue; Kubernetes and Redis calls had no timeouts; `pod_seen` grew without bound; `p95` was a float. Tests made less vacuous or less timing-sensitive.

Known and left: the frozen leaderboard can miss taps from the last second before OVER (the players refresh every 1 s, as the PRD says); `/host/start` works in any phase, which differs slightly from the 4.2 table (fixed 2026-12-16 by D-054); `read_cluster` is untested against a real API server (T-041); the board file is 532 lines including the settings block, with rules and Kubernetes code moved to helper modules (NFR-MT-01). The board image has not been built, so its size and uid are unchecked.

T-034 to T-039 (pages, bots, compose) are next. Ticked: T-030, T-031, T-032, T-033.

## M3 Bots, results graph and both pages (T-034, T-035, T-036)

Built: `tools/bots.py` (labeled bots, power-up once, 5 s summaries, clean stop), `tools/results_graph.py`, `tools/requirements.txt` (aiohttp, matplotlib), `services/board/static/play.html` and `board.html`. 20 tool tests and 7 page and route tests added; the repo has 122 tests passing and `verify.sh` passes (Terraform and `kubernetes-validate` checks skipped there: not on the Git Bash PATH or not installed).

Checked by hand in the browser pane, against a local stack (fake Redis server, real API and board, a small proxy in the scratchpad): join with an XSS name (shown as text), reload keeps the player, hold-to-fire (21 requests in 2 s, at most one in flight, none after release, no context menu), power-up (10 s countdown, then USED), offline banner at 13 s and recovery, removed player (P5), result screen with the leaderboard. Board layout and states checked with synthetic snapshots at 1920x1080 and 1280x720 (no scroll, 300 dot cap).

Findings: the board reads its pages once at start-up, so editing a page needs a board restart (images are rebuilt anyway). The fake Redis server delivers pub/sub in bursts, so live dots were sparse: that is the test rig, not the board; dot delay is a T-051 measurement. Dots could stay on screen if a tab never fires animation `finish`; a 1.1 s fallback timer now removes them. D-046 records how the phone gets score and rank.

Not covered yet: real phones and touch input, 360x640 and 320x568 sizes, iOS, F/H shortcuts, reduced-motion emulation, TC-U-16 reconnect, the UI quality pass (T-039). Ticked: T-034, T-035, T-036. Next without Docker or AWS: T-037 compose files, T-040 manifest checks, T-042 runbook, T-043 pip-audit.

## M3/M4 offline deliverables (T-037, T-040, T-042, T-043 partly)

Built by three parallel authors and reviewed by three independent reviewers: `docker-compose.yml` and `dev/nginx.conf` (T-037), manifest checks, `k8s/secrets.md` and `tools/tests/test_manifests.py` (T-040), `docs/ops/runbook.md` (T-042). Reviewer findings were fixed: compose comment was backwards on why players win, and both API replicas shared one pod name; the runbook printed the host key, set `WORK_MS` on one deployment, used a pin command that AWS would reject after the finale, and missed pending instances in the empty-list check.

Dependency audit (T-043): a full-resolve `pip-audit` found 6 advisories in starlette. After asking the human, D-047 bumps `fastapi` to 0.168.1 and pins `starlette` 1.10.0; audit clean, 140 tests pass, `ruff` clean, 7 manifests validate. Ticked: T-040. Open with progress notes: T-037 (Docker), T-042 (second reader), T-043 (placeholders, image inspect, budget, plan read).

## UI pass and viva crib (T-039 automated half, T-083 draft)

Phone page: 320x568 and landscape 568x320 fit without scroll; a landscape layout was added. Contrast computed for every text pair; two failed (white on red, 3.3:1) and were fixed. Board: `H` shortcut, host bar hidden without a key, QR visible in lobby, no scroll at 1280x720. Console errors seen in the pane came from earlier loads while the local stack was restarting, none from the current pages.

`docs/viva.md` drafted and reviewed; the review caught a misuse of the [P] tag, a claimed rehearsal, and an over-broad NetworkPolicy and S3 role answer; all fixed. Not ticked: T-039 needs a cold read by someone else, T-083 needs the real numbers and mock vivas.

## UI redesign (2026-12-15, after T-039 automated half)

Both pages restyled as one "operator console" world: near-black, hazard-orange single accent, amber for status only, mono readouts, square corners, hairline grids, system font stacks (no web fonts, so it works on a venue network). Phone: tactile fire key (instant press, spring release, ripple rings while held, player colour on the bezel), 20-cell breach meter, score pop, staggered screen entry. Projector: cell-style header, pods heat toward orange with their request rate, Pending pods hatched, flowing "internet" strip, slam-in winner banner. JS logic, ids, constants and the fire loop are unchanged; only presentation plus three small helpers (`setScore`, `tick`, pod heat).
Checked in the browser pane: phone 375x812 and 320x568 (no scroll after a small-height rule), hold-to-fire still sends and stops on release, projector 1280x720 with bots and synthetic pods. Not re-checked: landscape phone, 1920x1080, reduced motion, real touch. 140 tests, ruff, plan coverage and secret scan pass. Nothing committed.

## Bug-fix pass (2026-12-16, branch `claude/bug-free-prototype`, not merged to `main`)

Found by running everything end to end on Linux (Python 3.12, real Redis, two API processes, board, nginx as the Ingress, Chromium via Playwright), then fixed with a test for each:
- API: TC-A-01 failed 7 of 7 runs; with 40 taps burning, `/api/health` waited 18 to 694 ms because `burn_cpu` held the GIL. SHA-256 over 64 KB releases it: 3 to 21 ms, 8 of 8 passes (D-051).
- Board: Start during a running round wiped scores and gave phones a new round id; now 409 (D-054). Scores of removed players (cached for 30 s by the API) showed as `?` rows; the leaderboard now keeps only existing players. Background failures logged every second; now once per outage and once on recovery. The catch-all error handler re-raised, so uvicorn printed tracebacks; replaced by an ASGI middleware. The board never exited on SIGTERM while `/events` was open; `--timeout-graceful-shutdown 3` and a quiet end of the stream fix it (D-055). Defaults now `t3.small` and $0.10 per hour (D-053).
- Phone: an empty player list no longer throws the phone out; it probes and leaves only on 403 (D-052). Fire and power errors count toward the API outage banner; a power-up that failed with 5xx can be pressed again; the result screen always shows the player's own line.
- Projector: an older snapshot never overwrites a newer one; fullscreen errors are caught.

Checks: 159 tests pass, `ruff` clean, 7 manifests validate, `terraform fmt -check` and `validate` pass (providers from releases.hashicorp.com; the lock file gained `linux_amd64` hashes, same versions), plan coverage COMPLETE, secret scan OK. Curl smoke test of every endpoint and status code (PRD 9.8) passes. A full round with 6 labeled bots: players won, 1,843 taps, 0 errors. Browser: 33 of 33 checks on both pages (join, XSS name as text, hold-to-fire rate, power-up, reload, dots, labeled leaderboard, result screen, banners, save error, no scroll at 1920x1080 and 1280x720, P5 after Reset players, 320x568) and 11 of 11 failure checks (offline banner at 9.8 s of API outage and recovery, reduced motion, board restart: reconnecting shown, back 2.1 s after restart, round reset to LOBBY, phone stays joined). Images: both build for linux/amd64 (built from a scratchpad copy that only adds this sandbox's proxy certificate for the pip step; the repo Dockerfiles are unchanged), run as uid 10001, have no pip; reported sizes 195 MB (API) and 289 MB (board), as before. The board image in a hardened container (read-only root, all capabilities dropped, no new privileges): `/healthz` answers, an open `/events` stream got 21 frames, `docker stop` took 3.3 s with a clean end of stream and no traceback (D-055). Not run here: real phones, anything on AWS.
