# Omniboard Core — `services/api`

This directory is the **FastAPI service** for Omniboard Core. Treat it as a standalone Python project: create a virtual environment **here**, install `requirements.txt`, and run `uvicorn` with this folder as the working directory so relative paths (`./data/...`) resolve predictably.

## Quick start

```bash
cd services/api
# Use Python 3.12 or 3.11 (Chroma / chroma-hnswlib — avoid 3.13+ for pip installs).
python3.12 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

## Layout (why these folders exist)

- `app/main.py` — application factory wiring routers, CORS, and lifespan hooks.
- `app/core/` — typed settings (`pydantic-settings`) loaded from `.env`.
- `app/db/` + `app/models/` — SQLite via SQLAlchemy (`settings` KV table in v0.1).
- `app/routers/` — HTTP surface only; keep logic out of here.
- `app/services/` — integrations (Ollama HTTP, Chroma memory, Whisper, files).
- `app/agents/` — multi-agent seams (`OrchestratorAgent`, specialists, deps).
- `app/events/` — asyncio event bus for in-process agent coordination.
- `app/workers/` — background task queue wrapper (`asyncio.create_task`).
- `app/connectors/` — LLM API abstraction + Ollama implementation + `plugins/` mocks.
- `app/observation/` — **disabled-by-default** scaffolding for future capture features.
- `app/middleware/` — request correlation + structured access logs.
- `app/memory/` + `app/automation/` — small facades so beginners can browse by topic.
- `alembic/` — migration scaffold (v0.1 still uses `create_all` for speed).

## Observability

- **Structured logs:** controlled by `OMNIBOARD_LOG_JSON` + `OMNIBOARD_LOG_LEVEL` (see root `.env.example`).
- **Request IDs:** optional `X-Request-ID` middleware (`OMNIBOARD_ENABLE_REQUEST_ID_MIDDLEWARE`).
- **Diagnostics:** `GET /diagnostics` returns safe reachability metadata (Ollama ping, plugin mocks, observation flags).

## Observation / privacy (v0.1)

The `app/observation/` package is a **stub** only — it does not capture screen pixels, window titles, or audio from the OS. Keep `OMNIBOARD_OBSERVATION_ENABLED=false` until a consent-first implementation lands.
