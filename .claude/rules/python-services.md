---
paths:
  - "services/**/*.py"
  - "tools/**/*.py"
---
# Python service rules

- Read settings once at import into a frozen dataclass; invalid values must raise at start-up.
- API: `POST /api/fire` is a plain `def` (thread pool); `/api/health` is `async def`. Latency starts in a pure ASGI middleware (D-009).
- `burn_cpu` loops on `time.thread_time()`, never `time.sleep` or wall time (D-011).
- Redis keys and event fields are fixed by PRD chapter 8; do not rename.
- No per-tap logging. No broad `except Exception: pass`; log once and degrade as chapter 10 describes.
- Error bodies are FastAPI's `{"detail": "..."}`.
- Pin nothing new without a decision record; versions are in D-032.
- Tests use `fakeredis` and `moto`; no network.
