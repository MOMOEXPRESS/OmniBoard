# Omniboard

Local-first desktop voice assistant for macOS, built with Electron + FastAPI.

Omniboard is designed to execute real desktop tasks (open apps, search in Safari, reminders, notes, calendar, maps, mail helpers) with deterministic tool execution, fast feedback, and explicit success/failure reporting.

## What It Is For

- Hands-free or tap-to-speak desktop control
- Multi-step requests like:
  - "Open Safari and search X, then add a reminder"
  - "Schedule Y next Monday and write a note"
- Local-first workflows using Ollama + local tooling

## High-Level Architecture

- `apps/desktop`: Electron + React UI (main panel + overlay orb + captions)
- `services/api`: FastAPI orchestration and tool execution
- Reasoning path:
  1. utterance normalization + comprehension
  2. deterministic `TaskGraph` planning/execution
  3. per-task status updates + honest aggregation
- Integrations:
  - Ollama for chat/model tasks
  - faster-whisper for STT
  - ChromaDB for memory snippets
  - macOS automation tools (allow-list gated)

## Key Features

- Deterministic multi-task execution with dependency waves
- Honest result reporting (success/partial/failure per task)
- Overlay captions with live progress cues ("Searching…", "Adding reminder…")
- Voice runtime recovery hardening (second-turn stability)
- Mic-reactive orb visuals + overlay quick controls
- Golden comprehension test phrases for regression safety

## Quick Start

### Prerequisites

- macOS
- Node 20+
- Python 3.11 or 3.12
- Ollama running locally

### 1) Bootstrap

From repo root:

```bash
bash "/Users/j.pebalemaurice/Omniboard/scripts/bootstrap.sh"
```

### 2) Configure env

If missing:

```bash
cp "/Users/j.pebalemaurice/Omniboard/.env.example" "/Users/j.pebalemaurice/Omniboard/.env"
```

Set API URL for desktop build/runtime:

```bash
export VITE_API_URL=http://127.0.0.1:8765
```

Optional debug:

```bash
export DEBUG_OMNIBOARD=true
export VITE_DEBUG_OMNIBOARD=true
```

### 3) Start app

```bash
cd "/Users/j.pebalemaurice/Omniboard"
npm run dev
```

This starts:
- FastAPI on `127.0.0.1:8765`
- Desktop UI (Vite + Electron)

## Useful Dev Commands

### API tests (targeted)

```bash
source "/Users/j.pebalemaurice/Omniboard/services/api/venv/bin/activate"
python -m pytest "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_comprehension_multitask.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_slot_sanitizer.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_golden_comprehension.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_tier_b.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_tier_d.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_fast_actions.py" "/Users/j.pebalemaurice/Omniboard/services/api/tests/test_macos_services.py" -q
```

### Desktop typecheck

```bash
cd "/Users/j.pebalemaurice/Omniboard/apps/desktop"
npm run lint
```

## Troubleshooting (Short)

- **Desktop cannot reach API**
  - Ensure `VITE_API_URL=http://127.0.0.1:8765`
  - Check API health: `curl http://127.0.0.1:8765/health`

- **Ollama responses fail**
  - Confirm Ollama is running on `127.0.0.1:11434`
  - Pull a model used by `.env`

- **Voice/mic issues**
  - Enable mic permissions in macOS Privacy settings
  - Use the overlay/main voice debug panel when `VITE_DEBUG_OMNIBOARD=true`

- **Automation actions blocked**
  - Verify app/tool allow-lists in `.env`
  - Grant macOS Automation permissions when prompted

## Notes

- Core path is local-first and deterministic-first for reliability.
- Some advanced items (wake-word production hardening, multi-monitor overlay targeting, deeper permissions UI) are still roadmap work.
# Omniboard Core (v0.1)

## Project location

The repository root is intended to live at **`~/Omniboard`** (full path: `/Users/j.pebalemaurice/Omniboard`). If you still have this project opened from an older path under **`~/.cursor/projects/...`**, use **File → Open Folder…** in Cursor and select **`~/Omniboard`** so terminals, search, and Git line up with the same tree you use in a normal shell.

### OpenHuman (vendored + reasoning)

The full [OpenHuman](https://github.com/tinyhumansai/openhuman) source is vendored under **`vendor/openhuman/`** (GPL-3.0). **How Omniboard thinks and talks** (prompts, memory injection, intent routing) is adapted in Python — see **[`docs/REASONING.md`](docs/REASONING.md)** (`OMNIBOARD_REASONING_ENABLED=true` by default). Optional Rust sidecar: **[`docs/OPENHUMAN_INTEGRATION.md`](docs/OPENHUMAN_INTEGRATION.md)**.

---

Omniboard Core is a **local-first**, beginner-friendly **monorepo** for a floating desktop assistant:

- **Frontend:** Electron + React + TypeScript + Tailwind (Vite dev server + esbuild for Electron entrypoints).
- **Backend:** FastAPI in `services/api/` with **SQLite** (structured settings) + **ChromaDB** (vector memory) + **Ollama** (LLM) + **faster-whisper** (speech-to-text).
- **Automation:** explicit allow-lists for **shell argv** and **desktop app launches** (no `shell=True` with user-controlled strings).

This README is written for **macOS** users first (Apple Silicon or Intel). **Ubuntu / Linux** remains a supported secondary path for the API and desktop, with a few automation differences called out below.

### Quick start (bootstrap)

Once **Node 20+** and a **Python 3.11+** interpreter are on your `PATH` (and on macOS you have **Homebrew** / tooling per the sections below if you need them), run from the repo root:

```bash
bash scripts/bootstrap.sh
```

Or: `npm run bootstrap` (same script).

The script copies **`.env.example` → `.env`** when `.env` is missing, creates **`services/api/venv`** with **Python 3.11 or 3.12** (required for **Chroma** / `chroma-hnswlib` wheels — **3.13+ is rejected** for new venvs), installs **`requirements.txt`**, and runs **`npm install`** at the repo root and under **`apps/desktop`**. If you already have a **3.13** venv, delete it: **`rm -rf services/api/venv`**, install **`python@3.12`** from Homebrew, put it on **`PATH`**, then re-run the script.

Then start **Ollama**, export **`VITE_API_URL`**, and run **`npm run dev`** — see [Dev workflow](#dev-workflow-run-api--electron-together). Steps **4–5** in [macOS setup](#macos-setup-recommended-path) are the manual equivalent if you prefer not to use the script.

---

## Architecture (big picture)

1. The **Electron renderer** (React) renders a frameless, always-on-top “glass” panel and talks to a tiny `window.api` surface exposed by the **preload** script (`contextBridge`).
2. The privileged **Electron main** process performs IPC → `fetch()` to **FastAPI** on `127.0.0.1` (port configurable).
3. **FastAPI** exposes REST endpoints for chat, voice, memory, automation, files, and settings. Chat flows through an **orchestrator agent** that can augment prompts using Chroma snippets and emits **event bus** notifications for future multi-agent expansion.
4. **Ollama** remains the default LLM runtime on `http://127.0.0.1:11434`.

---

## Folder tree (important files)

```
Omniboard/                         # repo root (see “Project location” above)
├── README.md                      # You are here (architecture + workflows)
├── vendor/
│   └── openhuman/               # Vendored OpenHuman upstream (GPL-3.0)
├── scripts/
│   ├── bootstrap.sh             # One-shot venv + pip + npm + .env (see Quick start)
│   ├── vendor-openhuman.sh      # Refresh vendor/openhuman from GitHub
│   └── openhuman-core-serve.sh  # Build + run openhuman-core JSON-RPC sidecar
├── .env.example                   # Copy to `.env` at repo root
├── .gitignore
├── package.json                   # Root scripts (run API + desktop together)
├── apps/
│   └── desktop/                   # Electron + Vite + React + Tailwind
│       ├── electron/
│       │   ├── main.ts            # Window + tray + shortcuts + ipcMain fetch
│       │   ├── preload.ts         # contextBridge → window.api (narrow surface)
│       │   ├── api.ts             # Shared fetch helpers + ApiError
│       │   └── logger.ts          # DEBUG_OMNIBOARD gated logging
│       ├── scripts/
│       │   └── build-electron.mjs # esbuild bundles for main/preload
│       ├── src/
│       │   ├── App.tsx
│       │   ├── main.tsx
│       │   ├── config.ts
│       │   ├── components/        # AssistantPanel, ChatWindow, VoiceBar, Diagnostics…
│       │   ├── hooks/             # Audio recorder + drag helpers
│       │   ├── styles/
│       │   └── types/             # window.api TypeScript declarations
│       ├── index.html
│       ├── package.json
│       ├── vite.config.ts
│       ├── tailwind.config.js
│       ├── postcss.config.js
│       └── tsconfig.json
└── services/
    └── api/                       # FastAPI service (Python)
        ├── README.md              # API-focused quickstart
        ├── requirements.txt
        ├── pyproject.toml
        ├── alembic.ini
        ├── alembic/               # Migration scaffold (v0.1 still uses create_all)
        ├── scripts/
        │   └── safe_echo.py      # Demo argv-only script for allow-list drills
        └── app/
            ├── main.py            # App factory + lifespan + router includes
            ├── core/              # pydantic-settings configuration
            ├── db/                # SQLAlchemy engine/session
            ├── models/            # ORM models (settings KV)
            ├── routers/           # HTTP endpoints (thin)
            ├── services/          # Integrations (Ollama, Chroma, Whisper, files)
            ├── agents/            # Orchestrator + specialist agents
            ├── events/            # asyncio event bus + event constants
            ├── workers/           # BackgroundQueue (asyncio tasks)
            ├── connectors/        # LLMConnector + Ollama + plugins/ integration mocks
            ├── voice/             # Wake/stream interfaces (scaffold; Whisper stays in services/)
            ├── workflows/         # Pattern learning + suggestions (never auto-executes)
            ├── middleware/        # Request IDs + structured access logs
            ├── observation/       # Disabled-by-default observation stub (privacy-safe)
            ├── memory/            # Beginner-friendly facade over Chroma helpers
            └── automation/        # Beginner-friendly facade over sandbox helpers
```

### Why these folders exist (beginner cheat sheet)

| Location | Purpose |
|----------|---------|
| `apps/desktop` | Everything UI + Electron packaging concerns stay here so designers can ignore Python. |
| `services/api` | Everything HTTP + persistence + model integrations stay here so backend devs can ignore React. |
| `app/routers` | Only request/response shaping — keeps endpoints easy to scan in code review. |
| `app/services` | “Does real work” modules: HTTP to Ollama, Chroma persistence, Whisper, filesystem sandbox. |
| `app/agents` | Multi-agent coordination: orchestrator composes memory + chat; specialists are stubs/hooks for growth. |
| `app/events` | In-process pub/sub so agents can react without tight coupling (swap for Redis later). |
| `app/workers` | Central place to fire background asyncio tasks safely. |
| `app/connectors` | LLM boundary (`LLMConnector` + Ollama) **and** `plugins/` integration mocks. |
| `app/middleware` | Request correlation IDs + structured HTTP access logs. |
| `app/observation` | **Stub only** — future screen/window capture must ship with explicit consent. |
| `app/memory` / `app/automation` | “Topic navigation” packages that re-export the underlying services for readability. |

---

## macOS setup (recommended path)

### 1) Homebrew + ffmpeg

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install ffmpeg git
```

**WHY `ffmpeg`:** browser `MediaRecorder` output is often WebM/Opus; Whisper stacks commonly use ffmpeg-backed decoding.

### 2) Python 3.12 or 3.11 (required for Chroma)

**Use 3.12 or 3.11** — **not 3.13+** for `services/api/venv`: **`chromadb`** depends on **`chroma-hnswlib`**, which usually **does not ship wheels for the newest CPython** and then **pip tries to compile from source and fails**.

Use **Homebrew** or **pyenv** — pick one consistent toolchain for your machine:

```bash
brew install python@3.12
```

Ensure `python3.12` is on your `PATH` (Homebrew prints a `PATH` hint after install). Then run **`bash scripts/bootstrap.sh`** or create the venv with `python3.12 -m venv venv` under `services/api/`.

### 3) Node.js 20+

**Option A — nvm (recommended)**

```bash
curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
# restart shell, then:
nvm install 20
nvm use 20
```

**Option B — Homebrew**

```bash
brew install node@20
```

### 4) Python virtual environment (API)

Skip this block if you already ran **`bash scripts/bootstrap.sh`**.

```bash
cd services/api
python3.11 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 5) Node dependencies (root + desktop)

Skip if you used **`bash scripts/bootstrap.sh`**. From the repo root:

```bash
npm install
npm install --prefix apps/desktop
```

### 6) Configure environment

Skip if **`bash scripts/bootstrap.sh`** already created **`.env`**.

```bash
cp .env.example .env
```

**Important:** `VITE_API_URL` must match the FastAPI URL the UI calls (default `http://127.0.0.1:8765`). The Electron esbuild step reads `VITE_API_URL` when bundling `electron/main.ts` + `electron/preload.ts`:

```bash
export VITE_API_URL=http://127.0.0.1:8765
```

Optional desktop flags (Electron **main** process — export before `npm run dev`):

```bash
export DEBUG_OMNIBOARD=true          # verbose main/preload logs (also wired at esbuild time)
export OMNIBOARD_START_MINIMIZED=true
export OMNIBOARD_OPEN_AT_LOGIN=true
# export OMNIBOARD_GLOBAL_SHORTCUT="Command+Alt+O"
```

See `docs/PHASE2_MACOS.md` for Accessibility permissions (global shortcut), Login Items, and tray behavior.

### 7) Ollama model suggestion

```bash
curl -s http://127.0.0.1:11434/api/tags | head
ollama pull llama3.2
```

`llama3.2` is a good default “small but capable” local model for iteration; swap in `qwen2.5`, `mistral`, etc. as you prefer.

### 8) Whisper / faster-whisper notes

This repo uses **`faster-whisper`** (BSD-3, CTranslate2 backend). First transcription triggers **model weight downloads** (can be hundreds of MB depending on `OMNIBOARD_WHISPER_MODEL`).

For a UI-only dry run without downloads, set:

```bash
OMNIBOARD_VOICE_USE_STUB=true
```

Continuous listen in the desktop app additionally requires **Settings → Live voice slices** plus **Start live slices** in the Voice panel (no hidden microphone capture).

---

## Ubuntu / Linux setup (secondary)

After **Node 20+** and **Python 3.11+** are installed, you can use the same **`bash scripts/bootstrap.sh`** from the repo root as on macOS (paths use `bash`; ensure `python3.12` / `python3.11` / `python3` resolves to 3.11+).

### 1) System packages

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip build-essential \
  ffmpeg git curl
```

### 2) Node.js (pick one)

**Option A — nvm (recommended)**

```bash
curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
# restart shell, then:
nvm install 20
nvm use 20
```

**Option B — distro packages**

```bash
sudo apt install -y nodejs npm
```

### 3) Python virtual environment (API)

Skip if you ran **`bash scripts/bootstrap.sh`**.

```bash
cd services/api
python3.11 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 4) Node dependencies (root + desktop)

Skip if you ran **`bash scripts/bootstrap.sh`**.

From the repo root:

```bash
npm install
npm install --prefix apps/desktop
```

### 5) Configure environment

Skip if **`bash scripts/bootstrap.sh`** already created **`.env`**.

```bash
cp .env.example .env
```

**Important:** `VITE_API_URL` must match the FastAPI URL the UI calls (default `http://127.0.0.1:8765`). The Electron esbuild step reads `VITE_API_URL` when bundling `electron/main.ts` + `electron/preload.ts`:

```bash
export VITE_API_URL=http://127.0.0.1:8765
```

### 6) Ollama model suggestion

```bash
curl -s http://127.0.0.1:11434/api/tags | head
ollama pull llama3.2
```

### 7) Whisper / faster-whisper notes

This repo uses **`faster-whisper`** (BSD-3, CTranslate2 backend). First transcription triggers **model weight downloads** (can be hundreds of MB depending on `OMNIBOARD_WHISPER_MODEL`).

For a UI-only dry run without downloads, set:

```bash
OMNIBOARD_VOICE_USE_STUB=true
```

---

## Observation / privacy (v0.1)

The `services/api/app/observation/` package logs **only** when **`OMNIBOARD_OBSERVATION_ENABLED=true`** in the API environment **and** the SQLite toggle `feature.observation=true` (Settings panel). Rows land in the `observation_events` table (and optionally `OMNIBOARD_OBSERVATION_JSONL_PATH`). There is **no** screen capture, window title sniffing, or keystroke logging in this build — macOS-native focus APIs remain future work behind explicit consent.

The UI **Diagnostics** card calls `/diagnostics`, which returns only **non-secret** operational metadata.

---

## HTTP API surface (v0.1)

| Method | Path | Notes |
|--------|------|------|
| `GET` | `/health` | Liveness JSON |
| `GET` | `/diagnostics` | Safe snapshot: Ollama reachability, observation flags, mock plugins |
| `POST` | `/chat` | Orchestrator → Ollama (`stream` true/false) |
| `GET` | `/events/recent` | Recent in-process bus events (for UI indicators) |
| `GET` | `/workflows/suggestions` | Learned repeat patterns + pending suggestion (never auto-runs) |
| `POST` | `/workflows/suggestions/dismiss` | Dismiss pending workflow toast payload |
| `GET` | `/context/preferences` | Structured user preferences (JSON) |
| `POST` | `/context/preferences` | Upsert preference + mirror snippet to Chroma |
| `GET` | `/context/projects/{project_key}` | List project-scoped context rows |
| `POST` | `/context/projects` | Upsert project context + mirror snippet to Chroma |
| `GET` | `/connectors/permissions` | List connector execute permissions |
| `POST` | `/connectors/permissions` | Upsert `allow_execute` for a connector id |
| `DELETE` | `/connectors/permissions/{id}` | Remove a permission row |
| `POST` | `/connectors/execute` | Execute mock connector action (permission-gated) |
| `POST` | `/voice/live-chunk` | Multipart timed slice transcription (live voice mode) |
| `POST` | `/voice/live-session/reset` | Clear server-side merge buffer for a `session_id` |
| `POST` | `/memory/add` | Chroma persist |
| `POST` | `/memory/query` | Chroma semantic query |
| `POST` | `/memory/delete` | Chroma delete by id |
| `POST` | `/automation/safe-command` | argv-only allow-listed subprocess |
| `POST` | `/automation/launch-app` | **macOS:** `open -a` with allow-list; **Linux:** `gtk-launch` / `gio launch` with `.desktop` ids |
| `POST` | `/files/search` | filename substring search under `OMNIBOARD_FILES_WORKSPACE` |
| `POST` | `/files/organize` | extension-based folder moves (dry-run supported) |
| `GET` | `/settings/{key}` | SQLite KV |
| `POST` | `/settings` | SQLite KV |

Interactive docs: `http://127.0.0.1:8765/docs`

---

## Dev workflow (run API + Electron together)

First-time machine setup: **[Quick start (bootstrap)](#quick-start-bootstrap)**. Then ensure **Ollama** is running with a model pulled (see `.env` **`OMNIBOARD_DEFAULT_MODEL`**).

From the repo root (for example `~/Omniboard`):

```bash
export VITE_API_URL=http://127.0.0.1:8765
npm run dev
```

This runs:

- **API:** `uvicorn app.main:app --reload --host 127.0.0.1 --port 8765` with cwd `services/api/` (expects `services/api/venv`).
- **Desktop:** Vite on **5173** + Electron loading `http://127.0.0.1:5173`.

Ports:

| Service | Port |
|---------|------|
| Vite | 5173 |
| FastAPI | 8765 |
| Ollama | 11434 |

Run API alone (debug backend):

```bash
cd services/api
. venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Run desktop alone:

```bash
npm run dev --prefix apps/desktop
```

---

## Testing (automated smoke)

With the API virtualenv activated and dependencies installed:

```bash
cd services/api
. venv/bin/activate
pip install -r requirements.txt
pytest -q tests/test_smoke.py
```

If `pytest` or `fastapi` is missing, install from `requirements.txt` first (the CI-friendly layout keeps tests minimal).

## Testing (manual, v0.1)

### Health + diagnostics

```bash
curl -s http://127.0.0.1:8765/health
curl -s http://127.0.0.1:8765/diagnostics
```

### Chat → Ollama (non-streaming)

```bash
curl -s http://127.0.0.1:8765/chat \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Say hi in one sentence."}],"stream":false}'
```

### Memory → Chroma

```bash
curl -s http://127.0.0.1:8765/memory/add \
  -H 'Content-Type: application/json' \
  -d '{"text":"My favorite editor is Neovim","kind":"preference"}'

curl -s http://127.0.0.1:8765/memory/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"favorite editor","kind":"preference"}'
```

### Automation → safe argv command

```bash
curl -s http://127.0.0.1:8765/automation/safe-command \
  -H 'Content-Type: application/json' \
  -d '{"argv":["echo","hello-from-omniboard"],"timeout_sec":3}'
```

### Files (sandbox)

```bash
curl -s http://127.0.0.1:8765/files/search \
  -H 'Content-Type: application/json' \
  -d '{"pattern":".md","max_results":50}'
```

---

## Debugging

### Symptom → likely cause

- **CORS errors in renderer:** add your Vite origin to `OMNIBOARD_CORS_ORIGINS`.
- **`Connection refused` to Ollama:** ensure `ollama serve` is running and `OLLAMA_HOST` matches.
- **Whisper slow / OOM:** reduce `OMNIBOARD_WHISPER_MODEL` (`tiny`/`base`) and prefer `cpu` + `int8`.
- **`App launch disabled`:** set `OMNIBOARD_AUTOMATION_ALLOWED_APPS` — on **macOS**, comma-separated names for `open -a` (e.g. `Safari,Calculator`); on **Linux**, `.desktop` basenames from `/usr/share/applications`.
- **`Failed building wheel for chroma-hnswlib` / Chroma install errors:** the API venv must be **Python 3.11 or 3.12** (Chroma’s native dependency often has **no prebuilt wheel for 3.13+**). Fix: `rm -rf services/api/venv`, install Python 3.12 (`brew install python@3.12` on macOS), ensure `python3.12` is on your `PATH`, then `bash scripts/bootstrap.sh` (or recreate the venv manually with `python3.12 -m venv venv` under `services/api/`).

### Logs

- **API:** structured JSON lines by default (`OMNIBOARD_LOG_JSON=true`) including `http_request` access entries and optional `X-Request-ID` correlation.
- **Desktop:** DevTools opens automatically in dev (`apps/desktop/electron/main.ts`). Set `DEBUG_OMNIBOARD=true` before `npm run dev` for verbose main/preload logs (wired at esbuild time).

---

## Security model (non-negotiables)

- **No `shell=True`** for user-controlled strings.
- **Automation commands** must match **basename allow-list** in `OMNIBOARD_AUTOMATION_ALLOWED_COMMANDS`.
- **App launches** require a **non-empty** allow-list in `OMNIBOARD_AUTOMATION_ALLOWED_APPS` (secure default: launches are disabled until configured).
- **File APIs** resolve paths under `OMNIBOARD_FILES_WORKSPACE` and reject `..` escapes.

---

## Install verification note (this repo’s agent environment)

On some hosted agent runners, `npm install` / `python -m venv` can fail with `EPERM` due to sandbox policies, and `tsc` may be unavailable if `node_modules` was never installed. If that happens on your machine, rerun the same commands locally in a normal terminal — the repo layout and scripts are standard.

---

## Next steps

- Add **SSE/WebSocket** streaming to the renderer (API already supports `stream: true` on `/chat`).
- Promote **Alembic** to first-class migrations once the SQLite schema grows beyond a KV table.
- Add **pytest** + httpx `TestClient` smoke tests for `/health`, `/chat` (stub connector), and `/memory/*`.
- Package desktop releases with **electron-builder** (`.deb` / AppImage).

---

## License / tooling stance

This template intentionally uses **free/open-source** building blocks (Electron, React, FastAPI, Chroma, Ollama, faster-whisper, LangChain core/community). Model weights are downloaded by tooling at runtime and are **not** vendored in git.
