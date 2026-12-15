---
name: build-pages
description: Implement or change the phone page (P1 to P5) and the projector page (B1 to B5 and host bar H1). Use for tasks T-034 and T-035 or any change under services/board/static.
---
# Build the pages

Read first: `docs/prd/11-ui-ux.md` (all of it), `04-game-design.md` (phases), `05-functional-requirements.md` (FR-P-*, FR-B-*, FR-H-*), `18-testing.md` (TC-U-*).

Rules:

- Two files: `services/board/static/play.html` and `board.html`. Inline CSS and JavaScript; no framework, no build (D-008).
- Only `textContent` for player text (TC-U-20 is a real XSS test; FR-S-07). Never `innerHTML`, never `insertAdjacentHTML` with player strings.
- Phone: store the player in `localStorage` key `tapstorm.player`; poll `/lite` every 2 s (FR-P-05, D-042; the older "1 s" in D-007 and Appendix C.3 is superseded); fire loop 100 ms, 3 in flight; send `X-Player` and `X-Last-Rtt`; handle 403 by clearing storage and showing P5; offline banner after 10 s; wake lock where available; block context menu and double-tap zoom on the button.
- Projector: `EventSource('/events')`; render pods by state with the reason on Pending pods; node columns; dots flying to pods, capped at 300 elements; leaderboard top 5 with BOT labels; breach bar; p95 sparkline with threshold line; host bar only when the URL has `?key=`.
- Degraded states are real screens (chapter 11.7): Redis down, Kubernetes unreadable, stream reconnecting.
- Accessibility: contrast 4.5:1, colour never the only signal, reduced motion replaces flights with pulses, keyboard `F` and `H`, touch targets 44 px (NFR-UX-01 to NFR-UX-10).
- Host bar: Reset players asks for confirmation (FR-H-08); winner banner for 8 s (FR-G-13).
- Layout must fit 1920x1080 and 1280x720 without scrolling.

Check by running the Compose stack and walking the TC-U cases (TC-U-01 to TC-U-20); run `bash scripts/verify.sh` (it syntax-checks inline JavaScript). Finish with the 8-item checklist of PRD 11.10 (task T-039).
