# Phase 2 roadmap (Omniboard Core)

This document is the **Phase 2 checklist** versus the repo. Status values: **Done**, **Partial**, **Deferred**.

| # | Objective | Status | Evidence |
|---|-----------|--------|----------|
| 1 | Persistent runtime service (tray, autostart, global shortcut, summon, lifecycle) | **Done** | `apps/desktop/electron/main.ts` (tray, `globalShortcut`, login items, summon); runtime JSON under `app.getPath("userData")/data/runtime-state.json`; `desktop:restart` IPC; `docs/PHASE2_MACOS.md` + `docs/com.omniboard.core.launchagent.plist.example` |
| 2 | Live voice assistant mode (PTT, slices, wake placeholder, streaming path) | **Partial** | `app/voice/interfaces.py` (`ModularWakePlaceholder`), `POST /voice/live-chunk` + `wake_placeholder`, `POST /voice/wake-check`; **Deferred:** true always-on DSP wake word / native VAD / SSE merge |
| 3 | System observation engine (gated, transparent, macOS-safe frontmost) | **Done** | `app/observation/log.py`, `app/observation/frontmost.py`, `app/observation/config.py` (transparency copy), `main.py` frontmost poll, Settings `observation.frontmost_app`, `OBSERVATION_LOGGED` → bus |
| 4 | Agent orchestration expansion | **Done** | `app/agents/orchestrator.py` (specialists + fanout on `CHAT_*`, `OBSERVATION_LOGGED`, `WORKFLOW_SUGGESTION_ACCEPTED`); `AGENT_MESSAGE` + schedule poller in `app/main.py` |
| 5 | Personal context engine + retrieval in chat | **Done** | `/context/*`, Chroma in `memory_service`; orchestrator `_augment_messages` via `build_memory_snippets_runnable` (`app/services/langchain_pipeline.py`) |
| 6 | Workflow learning + explicit accept/dismiss | **Done** | `GET /workflows/suggestions`, `POST /workflows/suggestions/dismiss`, `POST /workflows/suggestions/accept` (`app/routers/workflows.py`) |
| 7 | API connector framework | **Done** | `app/connectors/plugins/*`, permissions + master gate in `lifecycle.py`; `GET /connectors/registry-manifest` + `app/connectors/registry_manifest.json` |
| 8 | UI evolution (memory preview, status strip, overlay) | **Done** | `SettingsPanel.tsx` (`/memory/recent`, export/delete/restart); `AssistantPanel.tsx` + `TitleBar.tsx` diagnostics strip; global summon shortcut |
| 9 | Settings + permissions + local GDPR-style controls | **Done** | SQLite `settings` router; toggles including `feature.connectors_master`, `observation.frontmost_app`; `GET /settings/local-data/export`, `POST /settings/local-data/delete` |
| 10 | Debugging + stabilization | **Partial** | `GET /diagnostics` extended; smoke tests expanded; **`pytest` requires a working `chromadb` install** (may fail on unsupported CPython / missing wheels in some dev envs). |

## Deferred (hard blockers or follow-on)

- **On-device wake word SDK** (Porcupine / native) — placeholder only; no licensed wake DSP in-tree.
- **True streaming voice merge + server VAD** — multipart timed slices only today.
- **Real window-title / AX observation** — requires native helper + TCC prompts beyond `osascript` app name.

## Manual verification hints

- Toggle `feature.connectors_master` **on**, grant `ConnectorPermission.allow_execute` for `mock_gmail`, then `POST /connectors/execute` with `{"connector_id":"mock_gmail","action":"ping"}`.
- Enable `OMNIBOARD_OBSERVATION_ENABLED`, `feature.observation`, optionally `observation.frontmost_app` (macOS) — watch `observation_events` and `/diagnostics` observation rate.
- Run `pytest` from `services/api` inside a Python version supported by your `chromadb` wheels (Chroma may not yet ship wheels for bleeding-edge CPython; use 3.11/3.12 venv if `pip install` fails on `chroma-hnswlib`).
