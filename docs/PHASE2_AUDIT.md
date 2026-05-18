# Phase 2 — Architecture audit (Omniboard Core)

This document maps the **current** v0.1 codebase (no speculative features), highlights **duplication risks**, **extension seams**, **macOS vs Linux** notes, and an **ordered backlog** for Phase 2 work items 1–10 (inferred from the product direction: local-first assistant, multi-agent growth, desktop integration, and data connectors).

---

## 1. Folder trees (snapshot)

### `apps/desktop/`

```
apps/desktop/
├── electron/
│   ├── main.ts              # BrowserWindow, IPC, privileged fetch to API
│   └── preload.ts           # contextBridge → window.api (narrow surface)
├── scripts/
│   └── build-electron.mjs   # esbuild bundles main/preload; defines API URL
├── src/
│   ├── App.tsx
│   ├── main.tsx
│   ├── config.ts            # VITE_API_URL for renderer
│   ├── components/          # AssistantPanel, ChatWindow, VoiceBar, Settings, …
│   ├── hooks/               # useDragMove, useAudioRecorder
│   ├── styles/
│   └── types/               # window.api TypeScript declarations
├── index.html
├── package.json
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
└── tsconfig.json
```

### `services/api/app/`

```
services/api/app/
├── main.py                  # FastAPI app, lifespan, router includes
├── core/                    # pydantic-settings (env + .env)
├── db/                      # SQLAlchemy session + init
├── models/                  # ORM (settings KV)
├── routers/                 # chat, voice, memory, automation, settings, files
├── services/                # Ollama HTTP, Chroma, Whisper, files, automation exec
├── agents/                  # Orchestrator + Chat/Memory/Voice/Automation agents
├── events/                  # asyncio EventBus + string constants
├── workers/                 # BackgroundQueue (asyncio tasks)
├── connectors/              # LLMConnector + OllamaConnector (LLM boundary)
├── memory/                  # facade re-exporting memory_service
└── automation/            # facade re-exporting automation helpers
```

Supporting files live under `services/api/` (`requirements.txt`, `alembic/`, `scripts/`).

---

## 2. Main entrypoints and responsibilities

| Layer | File | Role |
|-------|------|------|
| API bootstrap | `services/api/app/main.py` | `lifespan`: mkdir data dirs, `init_db()`, `init_persistent_clients()`, attach `EventBus`, `OrchestratorAgent`, `BackgroundQueue` to `app.state`. Registers routers + CORS + `/health`. |
| HTTP | `app/routers/*.py` | Thin handlers: validation + `Depends(get_orchestrator)` etc. |
| Coordination | `app/agents/orchestrator.py` | Composes `ChatAgent`, `MemoryAgent`, `VoiceAgent`, `AutomationAgent`, `OllamaConnector`; augments chat with LangChain memory snippets; publishes bus events. |
| LLM plug-in | `app/connectors/ollama_connector.py` | Implements `LLMConnector` (distinct from integration “plugins” for Gmail/Discord-style data). |
| Realtime-ish bus | `app/events/bus.py` | In-process async pub/sub (`publish` spawns tasks per handler). |
| Background | `app/workers/background.py` | `asyncio.create_task` wrapper with exception logging. |
| Persistence | `app/services/memory_service.py` + `app/memory/__init__.py` | Chroma helpers; `memory` package is a **navigation alias** (not a second engine). |
| Voice | `app/routers/voice.py` + `app/services/voice_service.py` | Multipart → faster-whisper or stub. |
| Automation | `app/routers/automation.py` + `app/services/automation.py` | argv-only subprocess; **macOS** `open -a` + allow-list; **Linux** `gtk-launch` / `gio` + `.desktop` ids. |
| Desktop | `apps/desktop/electron/main.ts` | Window + IPC; fetches API (settings, chat). |
| Renderer | `apps/desktop/src/components/AssistantPanel.tsx` | Composes UI; settings toggles `SettingsPanel`. |

---

## 3. Current architecture (mental model)

1. **Electron** hosts a frameless, always-on-top React HUD. **Preload** exposes `window.api` (chat, voice upload, settings, window chrome, shell).
2. **FastAPI** is the single HTTP authority for LLM, memory, voice, automation, files, and settings.
3. **Orchestrator** is the integration point for “multi-agent” evolution: today it mostly sequences memory recall + chat and emits **event bus** notifications.
4. **Chroma + SQLite** split concerns: vectors vs structured KV settings.
5. **Ollama** is the default LLM runtime; the connector boundary is already present (`LLMConnector`).

---

## 4. Duplication risks

| Risk | Where | Mitigation |
|------|-------|------------|
| Two “memory” stories | Chroma (`memory_service`) vs LangChain runnable (`langchain_pipeline`) | Keep Chroma authoritative for persistence; LangChain stays a **retrieval/rerank** helper. Document the split; avoid writing duplicate vector clients. |
| Settings in two places | SQLite via `/settings` vs `.env` for automation allow-lists | README already flags drift; Phase 2 should either **sync** env→DB on startup or **single source** for automation policy. |
| API URL duplication | `VITE_API_URL`, esbuild `__OMNIBOARD_API_URL__`, renderer `config.ts` | Keep esbuild + Vite aligned via root docs; optional future: one generated `config.json` from CI. |
| IPC vs preload `fetch` | `chat:send` via main vs `voice.sendBlob` in preload | Acceptable split (size/latency); centralize **error shaping** and logging conventions (Phase B). |
| “Agent” vs “router” logic | Routers should stay thin | Continue pushing orchestration into `OrchestratorAgent` / future graphs. |

---

## 5. Extension points (use these seams)

| Seam | Purpose |
|------|---------|
| `LLMConnector` | Swap/add local LLM runtimes without touching chat streaming contracts. |
| `EventBus` + `app/events/types.py` | Add subscribers (metrics, specialist agents, automation validators) without router changes. |
| `OrchestratorAgent` | Compose specialists, tool calls, and policy layers. |
| `BackgroundQueue` | Offload indexing, connector sync, observation processing (future). |
| `app/routers` | Add REST/WebSocket surfaces; keep handlers delegating to services/agents. |
| `app/connectors/plugins/` (Phase B scaffold) | Mock **integration** connectors (Gmail/Discord) distinct from `LLMConnector`. |
| `app/observation/` (Phase B stub) | Future screen/window observation behind explicit consent + killswitch. |

---

## 6. macOS vs Linux notes

| Topic | Linux (current docs bias) | macOS |
|-------|---------------------------|--------|
| App launch automation | **macOS:** `open -a` + allow-list; **Linux:** `gtk-launch` / `gio` + `.desktop` ids | Optional **AppleScript** flows remain future work if you need deeper control than `open -a`. |
| Global shortcuts | X11/Wayland varies | Electron `globalShortcut` + **Accessibility** permission for some capture patterns; document in `docs/PHASE2_MACOS.md`. |
| Tray / menubar | StatusNotifier / AppIndicator | Native **Menu bar** via `Tray` + template icons. |
| Launch at login | `.desktop` autostart | `app.setLoginItemSettings` (Electron) — primary path for Omniboard desktop. |
| ffmpeg / Whisper | `apt install ffmpeg` | `brew install ffmpeg`; Apple Silicon vs Intel performance differs. |
| Paths / sandbox | XDG dirs common | macOS user paths + future hardened runtime (not in v0.1). |

---

## 7. Phase 2 backlog (ordered items 1–10)

1. **Renderer streaming** — Wire `/chat` `stream: true` to the React UI (SSE or chunked reader); align with orchestrator streaming today.
2. **SQLite schema evolution** — Promote Alembic migrations for settings + future tables (beyond `create_all`).
3. **Automated smoke tests** — `pytest` + `httpx.AsyncClient` for `/health`, `/diagnostics`, `/chat` (stubbed connector), `/memory/*`.
4. **Desktop packaging** — `electron-builder` with macOS targets first (dmg/zip); codesign/notarization checklist.
5. **Observation pipeline** — Implement capture behind `OMNIBOARD_OBSERVATION_ENABLED`, consent UX, retention policy, and redaction (build on Phase B stub package).
6. **Real integration connectors** — OAuth + rate limits for Gmail/Discord/etc., reusing `BaseConnector` plugin shape from mocks.
7. **Specialist agent graphs** — Promote stub specialists into LangGraph (or similar) with explicit tool boundaries; keep single Chroma memory authority.
8. **Cross-platform automation parity** — **`open -a` is implemented**; optional policy UI / AppleScript remain follow-ons; keep Linux path as secondary.
9. **Diagnostics + support bundle** — Expand `/diagnostics` (versions, disk, model tags) without leaking secrets; export redacted bundle from UI.
10. **Security review pass** — Threat model for file workspace, automation argv rules, and future observation data at rest.

---

## 8. Phase B (this session) scope recap

Stability: structured logging, optional request ID middleware, `/diagnostics`, Electron logging/error helpers, Diagnostics UI.

macOS runtime: tray, global shortcut, login item hook, optional start hidden/minimized, clean shutdown.

Scaffolding: `observation/` stub, mock integration connectors + lifecycle registry, specialist stub agents registered on the orchestrator without duplicating memory engines.

Deferred: real observation, real OAuth connectors, streaming UI, packaging/signing, Alembic promotion, pytest suite (item 3 partially deferrable until next session).
