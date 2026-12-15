---
paths:
  - "services/board/static/**"
---
# Page rules (phone and projector)

- One file per page, inline CSS and plain JavaScript. No framework, no build step (D-008).
- Player-supplied text goes in with `textContent`. Never `innerHTML` for it.
- Use relative URLs only (`/api/...`, `/events`); no CORS.
- Phone fire loop: one request per 100 ms, at most 3 in flight; stop within 100 ms of release.
- Projector: cap dot elements at 300; honour `prefers-reduced-motion`; no scroll at 1920x1080 or 1280x720.
- Screens and states are defined in PRD chapter 11 (P1 to P5, B1 to B5, H1). Colours and sizes come from there.
