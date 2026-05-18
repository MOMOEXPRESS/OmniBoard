# Status cross-reference (beginner-friendly audit)

This document maps **what was asked for** → **what exists in the repo** → **whether it works**, with manual test hints and known gaps. It complements [`PHASE2_ROADMAP.md`](./PHASE2_ROADMAP.md) (checklist) and [`PHASE2_AUDIT.md`](./PHASE2_AUDIT.md) (architecture).

---

## 1) Phase 1 — original Omniboard Core v0.1 vision

| User-facing idea | Status | How (key files / routes) | Works? (manual hint) | Gaps |
|------------------|--------|--------------------------|----------------------|------|
| **Floating desktop assistant** | **Done** | Frameless Electron window: `apps/desktop/electron/main.ts`, `apps/desktop/src/App.tsx`, glass UI components | `npm run dev` from repo root — HUD appears, always-on-top behavior | Packaging / codesign not first-class yet |
| **Ollama chat** | **Done** | `POST /chat` → orchestrator → `app/connectors/ollama_connector.py`; UI `apps/desktop/src/components/ChatWindow.tsx` via `window.api.chat` | `curl` non-streaming example in root `README.md`; send a message in the Chat card | Renderer does **not** stream tokens yet (see §5) |
| **Whisper / voice-to-text** | **Done** | `app/routers/voice.py`, `app/services/voice_service.py` (faster-whisper); desktop `VoiceBar.tsx`, `useAudioRecorder.ts` | Record in Voice card or use `OMNIBOARD_VOICE_USE_STUB=true` for dry runs | First run downloads model weights; CPU/GPU tuning via env |
| **App launch (automation)** | **Done** | `POST /automation/launch-app`, `app/services/automation.py` — **macOS:** `open -a` + allow-list; **Linux:** `gtk-launch` / `gio launch` + allow-list | Set `OMNIBOARD_AUTOMATION_ALLOWED_APPS` per platform; `curl` POST with `{"app_id":"Safari"}` on Mac | Keep allow-lists minimal; names are case-insensitive on macOS when matching the list |
| **Memory (vector recall)** | **Done** | Chroma in `app/services/memory_service.py`; `/memory/*`; LangChain snippets in `app/services/langchain_pipeline.py` | `curl` `/memory/add` then `/memory/query` (README) | Chroma wheels / Python version sensitivity (§2, §5) |
| **Draggable / movable UI** | **Done** | `apps/desktop/src/hooks/useDragMove.ts`, title bar / `no-drag` regions in components | Drag the custom title bar; form controls use `no-drag` | Fine-tuning hit targets is subjective |
| **File organization** | **Done** | `POST /files/search`, `POST /files/organize`, `app/services/files_service.py` | Point `OMNIBOARD_FILES_WORKSPACE` at a test folder; try search + dry-run organize | Sandboxed to workspace root only (by design) |
| **Local-first** | **Done** | Ollama default, local SQLite settings, local Chroma, optional JSONL observation path | Airplane-mode style test: chat/memory still work if Ollama is local | Connectors / OAuth would add network when built |
| **Modular backend** | **Done** | Routers under `app/routers/`, services, agents, event bus `app/events/bus.py` | Open `services/api/app/main.py` router includes; hit `/docs` | Some “stubs” remain intentional extension points |
| **Settings** | **Done** | SQLite KV `app/routers/settings.py`, `SettingsPanel.tsx` | Toggle flags in Settings; confirm via `GET /settings/{key}` | Env vs SQLite drift for automation allow-lists (called out in `PHASE2_AUDIT.md`) |

---

## 2) Phase 2 — ten objectives (aligned with `docs/PHASE2_ROADMAP.md`)

The table below mirrors the roadmap checklist and adds **how implemented** and **known issues**.

| # | Objective (short) | Roadmap status | How implemented | Known issues / notes |
|---|-------------------|----------------|-----------------|----------------------|
| 1 | Persistent runtime (tray, autostart, shortcut, summon) | **Done** | `apps/desktop/electron/main.ts` — `Tray`, `globalShortcut`, `app.setLoginItemSettings`, runtime JSON under `userData`, `desktop:restart` IPC; docs `docs/PHASE2_MACOS.md`, `docs/com.omniboard.core.launchagent.plist.example` | **Dev** login item points at dev binary vs **packaged** app — validate after `electron-builder` |
| 2 | Live voice (PTT, slices, wake placeholder, streaming path) | **Partial** | `app/voice/interfaces.py` (`ModularWakePlaceholder`), `POST /voice/live-chunk`, `wake_placeholder`, `POST /voice/wake-check`; renderer `useLiveVoiceTimeslice.ts`, `VoiceBar.tsx` | No licensed on-device wake DSP; **true** streaming merge + server VAD **deferred** (roadmap) |
| 3 | System observation (gated, macOS-safe frontmost) | **Done** | `app/observation/log.py`, `frontmost.py`, `config.py`; `main.py` poller; Settings `observation.frontmost_app`; `OBSERVATION_LOGGED` → bus | **Not** full AX / window titles — `osascript` **frontmost app name** only when toggled + env enabled |
| 4 | Agent orchestration expansion | **Done** | `app/agents/orchestrator.py` — specialists, fan-out on `CHAT_*`, `OBSERVATION_LOGGED`, `WORKFLOW_SUGGESTION_ACCEPTED`; `AGENT_MESSAGE` + schedule poller in `main.py` | Specialists can grow in complexity; monitor bus load |
| 5 | Personal context + retrieval in chat | **Done** | `/context/*`, Chroma persistence, orchestrator `_augment_messages` / `build_memory_snippets_runnable` | Same Chroma / Python constraints as row 10 |
| 6 | Workflow learning + accept/dismiss | **Done** | `app/routers/workflows.py`, `app/workflows/learning.py` | Suggestions never auto-execute (by design) — UX education |
| 7 | API connector framework | **Done** | `app/connectors/plugins/*`, permissions + master gate `lifecycle.py`; `GET /connectors/registry-manifest` + `registry_manifest.json` | Mocks today; real OAuth connectors **deferred** |
| 8 | UI evolution (memory preview, status strip, overlay) | **Done** | `SettingsPanel.tsx` (`/memory/recent`, export/delete/restart); `AssistantPanel.tsx`, `TitleBar.tsx` diagnostics; global summon | Polish iteration as features grow |
| 9 | Settings + permissions + local data controls | **Done** | Settings router, toggles `feature.connectors_master`, `observation.frontmost_app`; `GET /settings/local-data/export`, `POST /settings/local-data/delete` | Users must understand macOS Accessibility for shortcuts |
| 10 | Debugging + stabilization | **Partial** | `GET /diagnostics` extended; `services/api/tests/test_smoke.py` | **`pytest` + Chroma**: use **Python 3.11/3.12 venv** if **3.13** fails on `chromadb` / **`chroma-hnswlib`** wheels; **`apps/desktop/scripts/build-electron.mjs`** uses TypeScript-style **`as const` inside `.mjs`** — fine under typical toolchains but can confuse “pure JS” expectations / some runners |

---

## 3) macOS adaptation vs Linux-first material

| Area | Linux-first / secondary docs | macOS adaptation today |
|------|------------------------------|-------------------------|
| **README audience** | Ubuntu section for API + desktop | **macOS first** in root `README.md` (Homebrew, ffmpeg, Accessibility) |
| **Global shortcuts** | Variable on X11/Wayland | Electron `globalShortcut` + **Accessibility / Input Monitoring** (`docs/PHASE2_MACOS.md`) |
| **Tray** | StatusNotifier-style expectations | Native **menu bar** `Tray` + template icon notes |
| **Launch at login** | `.desktop` autostart mentioned as non-primary | **`app.setLoginItemSettings`** + env `OMNIBOARD_OPEN_AT_LOGIN`; optional LaunchAgent example |
| **App launch automation** | `gtk-launch` / `gio` + `.desktop` ids in `automation.py` | **Same code path is still Linux-oriented**; macOS **`open -a`** parity is backlog (`PHASE2_AUDIT.md` §6–7) |
| **Observation** | N/A | **Frontmost app name** via `osascript` when `observation.frontmost_app=true` + env gate — not window titles |
| **Paths / audio** | `apt install ffmpeg` | `brew install ffmpeg`; Apple Silicon vs Intel performance notes |

---

## 4) Explicit “not working / deferred / stub” list

Use this section to set expectations — these are **intentional gaps** or **hard dependencies**, not secret bugs.

| Topic | Reality in this repo |
|-------|----------------------|
| **Real wake-word engine** | **Placeholder only** (`ModularWakePlaceholder`); no Porcupine / native always-on DSP in-tree (see `PHASE2_ROADMAP.md` Deferred). |
| **Deep OS observation** | **Stub + gated logging**; frontmost **app name** sampling only on macOS when enabled — **no** keystroke logging, **no** screen capture, **no** AX window-title stream. |
| **Packaged autostart vs dev Login Items** | **Dev** binary in Login Items differs from **production** bundle — verify after packaging. |
| **Streaming chat in renderer** | API supports `stream: true` on `/chat`, but **`ChatWindow.tsx` waits for a full reply** via IPC — no SSE/token streaming in the UI yet (`README.md` Next steps). |
| **macOS app launch parity** | **`open -a`** is implemented in `automation.py` when allow-listed; Linux still uses **FreeDesktop** launchers. |
| **Python 3.13 + Chroma** | **`chromadb` / native deps** may lack wheels → use **3.11/3.12 venv** for `pytest` and local dev if installs fail. |
| **Real integration connectors** | **Mock** plugins + permission gates; OAuth / rate limits **not** implemented. |
| **Alembic-first migrations** | Scaffold exists; v0.1 still leans on `create_all` for rapid iteration (`README.md`). |

---

## 5) Next steps (prioritized)

1. **Renderer streaming for `/chat`** — largest UX win; API already supports `stream: true`.
2. **Packaging** — `electron-builder` + validate Login Items + global shortcut against signed bundle.
3. **Test / CI Python pin** — document and enforce **3.11/3.12** for Chroma until upstream wheels cover newer CPython.
4. **`build-electron.mjs`** — TypeScript-only `as const` removed so Node 20 can execute the script as plain JS.
5. **Observation Phase 3** — consent UX + native helper if window titles / richer signals are required.

**Local onboarding:** `bash scripts/bootstrap.sh` (see root `README.md`) creates venv, installs deps, and seeds `.env`.

---

## Quick file index (where to look first)

| Concern | Path |
|---------|------|
| Desktop shell, tray, shortcuts | `apps/desktop/electron/main.ts` |
| Local bootstrap (venv, npm, `.env`) | `scripts/bootstrap.sh`, `npm run bootstrap` |
| Preload / IPC surface | `apps/desktop/electron/preload.ts`, `apps/desktop/src/types/window-api.d.ts` |
| API composition | `services/api/app/main.py` |
| Chat + orchestration | `services/api/app/routers/chat.py`, `services/api/app/agents/orchestrator.py` |
| Voice | `services/api/app/routers/voice.py`, `services/api/app/services/voice_service.py` |
| Observation | `services/api/app/observation/` |
| Phase 2 checklist source of truth | `docs/PHASE2_ROADMAP.md` |

When in doubt, run **`GET /diagnostics`** and read **`docs/PHASE2_MACOS.md`** for macOS-specific runtime behavior.

---

## Workspace location (migration note)

The **canonical** tree for ongoing work is **`/Users/j.pebalemaurice/Omniboard`**. While Cursor has the project open under **`~/.cursor/projects/.../omniboard-core`**, the OS may refuse a plain **`mv`** of that folder elsewhere (**Operation not permitted**). This copy under **`~/Omniboard`** was populated with **`cp -a`** so nothing was deleted. After you re-open the workspace from **`~/Omniboard`** and verify `npm run dev` and your venv, you may **manually** archive or remove the old `.cursor/projects/.../omniboard-core` copy if you no longer need it.
