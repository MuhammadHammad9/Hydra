---
name: build-bots
description: Implement or change tools/bots.py, tools/results_graph.py and test helpers. Use for tasks T-036 and T-037 or when load generation needs a new option.
---
# Build the bot and result tools

Read first: `docs/prd/12-bots-tools.md`, `05-functional-requirements.md` (FR-T-*, FR-R-05), `18-testing.md` (TC-T-*, TC-E-06).

Rules:

- `bots.py` uses `aiohttp` only; options and defaults are in chapter 12.2 and Appendix C.4.
- Every bot joins as `{"name": "<tag>-NN", "bot": true}` and the server forces `BOT-`. Never hide that bots are bots (D-023). The default `--tag` is random so two runs never share names.
- Each bot sends one fire per `1/rate` seconds with 20 percent jitter, never more than `--max-in-flight` outstanding.
- `--power` uses the power-up once at a random time in `[10 s, duration - 20 s]`; ignore 409.
- Print a summary every 5 seconds and totals at exit; exit code 0 on Ctrl+C. Plain text only.
- Refuse more than 300 bots without `--force`; refuse non-HTTP URLs.
- `results_graph.py` reads a saved round JSON (schema in chapter 8.6) and draws p95 over time with the threshold line using matplotlib.

Done when: TC-T-01 to TC-T-04 pass and a 6-bot local round finishes (TC-E-01).
