# Phase 3 — Intelligence, actions, and resident runtime

Approved workstreams. **3.1 is in progress** (agent tools).

## North star

Omniboard is part of the Mac workflow: **menu bar presence**, optional **wake word**, and an assistant that can **do things** (not only chat).

---

## Track A — Resident runtime (Ollama-style)

Like Ollama’s menu bar icon: Omniboard is always “on” when the user wants it.

| # | Deliverable | Status |
|---|-------------|--------|
| A1 | **Packaged app** (.dmg / `electron-builder`) — install once, not `npm run dev` | Planned |
| A2 | **Menu bar tray** always visible when running; icon shows idle / listening / busy | Partial (tray exists; needs branded icon + states) |
| A3 | **Launch at login** — `open at login` in Settings + signed bundle validation | Partial |
| A4 | **Background API** — API starts with app or LaunchAgent; health in tray menu | Planned |
| A5 | **Summon shortcuts** — global shortcut (exists) + optional click tray to open HUD | Partial |
| A6 | **Wake word “Omniboard”** — on-device keyword → show/focus HUD (not full STT always-on) | Planned |
| A7 | **Privacy UX** — clear mic/camera/observation toggles; no hidden capture | Partial |

**Wake word note:** True always-listening STT is expensive and fragile. Target: **keyword spotting** (e.g. Porcupine / openWakeWord custom “Omniboard”) → then open HUD or start orb session. Requires licensed/on-device model + explicit opt-in.

---

## Track B — Phase 3.1 Agentic core (coding now)

| # | Deliverable | Status |
|---|-------------|--------|
| B1 | Tool registry (`launch_app`, `get_frontmost_app`, `list_allowed_apps`) | In progress |
| B2 | Tool executor (allow-list enforced) | In progress |
| B3 | Ollama tool loop (max 3 steps) | In progress |
| B4 | Wire into `/conversations/.../send` streaming | In progress |
| B5 | Tests + env `OMNIBOARD_AGENT_TOOLS_ENABLED` | In progress |

**Workflow W1:** User: “Open Safari” → tool `launch_app` → assistant confirms with real result.

---

## Track C — Smarter cognition (3.2)

Model routing (fast vs capable), better memory, specialist routing, prompt tuning.

---

## Track D — Desktop actions (3.3)

Settings UI for allowed apps, files tools, `open_url`, observation injected every turn.

---

## Track E — Connections (3.4)

First real OAuth connector + `connector_execute` tool.

---

## Build order

1. **B (3.1)** — tools in chat ✅ `launch_app` working  
2. **macOS services** — see [`PHASE3_MACOS_SERVICES_PLAN.md`](./PHASE3_MACOS_SERVICES_PLAN.md) (Calendar, Contacts, Mail, Notes, Maps, …)  
3. **A2–A5** — resident polish (tray states, login item, packaging)  
4. **A6** — wake word MVP  
5. **C → relational layer → E (cloud)**
