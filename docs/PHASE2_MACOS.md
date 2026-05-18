# Omniboard Core — macOS runtime guide (Phase 2)

Omniboard targets **macOS first** for the desktop shell. This page covers permissions, login items, shortcuts, and local dependencies.

---

## Permissions

### Accessibility (Input Monitoring)

Electron **`globalShortcut`** registers OS-wide hotkeys. On macOS, the user may need to grant **Accessibility** (or related Input Monitoring) access to **Cursor** (during dev) or **Omniboard** (when packaged) under:

**System Settings → Privacy & Security → Accessibility**

If the shortcut silently fails, verify the running app binary is checked here after first launch.

### Microphone

Voice capture uses the browser/Electron media APIs. macOS will prompt for **Microphone** access when recording starts.

**Continuous listen (experimental):** the renderer sends timed `MediaRecorder` slices to `POST /voice/live-chunk` only after you enable **Settings → Live voice slices** and press **Start live slices** in the Voice card. There is no always-on capture without those explicit controls.

---

## Observation logging (local SQL / optional JSONL)

When the API has `OMNIBOARD_OBSERVATION_ENABLED=true` **and** SQLite `feature.observation=true`, synthetic events (`chat_turn`, `voice_session`, `app_focus_stub`, `app_frontmost` when the second toggle is on) are written to the `observation_events` table. Optional `OMNIBOARD_OBSERVATION_JSONL_PATH` (relative to `services/api/`) appends JSONL lines for power users.

Real window-title / focus stream capture is **not** implemented; it would require a future native helper and additional TCC prompts beyond the coarse `app_frontmost` sampling described above.

---

## Login Items (Launch at login)

The Electron main process can register a **Login Item** using `app.setLoginItemSettings`.

- **Dev:** enabling launch-at-login points at the current Electron/dev binary path; behavior can differ from production builds.
- **Prod:** after packaging with `electron-builder` (future), validate the login item opens the signed app bundle.

Environment variable (main process):

- `OMNIBOARD_OPEN_AT_LOGIN=true` — attempts to enable the login item on startup (best-effort; user can still disable in System Settings).

---

## Menu bar tray

The tray icon uses a tiny bundled **template-style** image where supported. If you replace it, prefer a **22×22** (or 16×16) monochrome **Template** PNG for macOS menu bar clarity.

---

## Global shortcut (summon overlay)

Default accelerator (main process): **`Command+Option+O`**

- Summons (shows + focuses) the main window when hidden or minimized.
- Unregistered on `before-quit` to avoid orphaned OS registrations.

To change the accelerator later, centralize it in `apps/desktop/electron/main.ts` and keep docs in sync.

---

## Runtime state file + restart IPC

The Electron main process writes a small JSON snapshot (best-effort) to:

`~/Library/Application Support/<Electron app name>/data/runtime-state.json`

(Exact folder comes from `app.getPath("userData")`; see `runtimeStatePath()` in `apps/desktop/electron/main.ts`.)

Fields include `phase`, `summonShortcut`, `pid`, and timestamps — useful when correlating tray-only launches with API logs.

**Restart:** the preload exposes `window.api.desktop.restart()` → `app.relaunch()` + `app.exit(0)` for a clean in-place restart during development.

---

## Optional LaunchAgent (advanced)

If you prefer `launchd` over Electron Login Items, start from:

`docs/com.omniboard.core.launchagent.plist.example`

Most users should still rely on `app.setLoginItemSettings` + the `ui.open_at_login` SQLite key documented above.

---

## Observation transparency (local-first)

Observation rows are written only when **both** are true:

1. `OMNIBOARD_OBSERVATION_ENABLED=true` in the API environment, and  
2. SQLite `feature.observation=true` from Settings.

Optional **frontmost app name** sampling (macOS only) additionally requires SQLite `observation.frontmost_app=true`. The API polls a short `osascript` asking System Events for the **frontmost application name** — not window titles, not keystrokes. Tune cadence with `OMNIBOARD_OBSERVATION_FRONTMOST_POLL_SEC` (defaults to 90s; minimum sleep clamp is 30s in the poller).

When any observation row is persisted, the API also publishes `observation.logged` on the in-process bus so specialist agents can react without scraping SQL.


## ffmpeg and Homebrew (Whisper / audio decode)

Voice transcription stacks often rely on **ffmpeg** for decoding browser-recorded audio.

```bash
brew install ffmpeg
```

Apple Silicon vs Intel: prefer **`arm64`** native Python + venv for faster-whisper where possible.

---

## Optional start hidden / minimized

- **Environment:** `OMNIBOARD_START_MINIMIZED=true` — start with the main window hidden (tray remains available when enabled).
- **Settings key (SQLite):** `ui.start_minimized` — when set to the string `true`, same behavior after the API responds (falls back to visible if API is down).

---

## Debugging

- **`DEBUG_OMNIBOARD=true`** — verbose logs in Electron main + preload (build-time define via `scripts/build-electron.mjs`).
- **API structured logs** — see `.env.example` keys `OMNIBOARD_LOG_JSON`, `OMNIBOARD_LOG_LEVEL`.

---

## Linux / Ubuntu

Linux remains supported for API + headless workflows. Tray/shortcut/login-item behavior is **platform-conditional** in Electron; FreeDesktop `.desktop` autostart is **not** the primary path for Omniboard desktop going forward.
