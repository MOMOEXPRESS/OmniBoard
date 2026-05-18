# Omniboard master plan — goals, optimizations, UI vision, delivery

Single map for: **what’s broken**, **what we want**, **how we get there**, and **every speed/reliability detour** worth considering.

Related docs:
- [`REASONING_ARCHITECTURE.md`](./REASONING_ARCHITECTURE.md) — current reasoning logic
- [`COMPREHENSION_AND_SIRI_UI_PLAN.md`](./COMPREHENSION_AND_SIRI_UI_PLAN.md) — comprehension + overlay detail
- [`PHASE3_PLAN.md`](./PHASE3_PLAN.md) · [`PHASE3_MACOS_SERVICES_PLAN.md`](./PHASE3_MACOS_SERVICES_PLAN.md)

**UI reference (confirmed 2026-05-15):** `assets/Capture_d_e_cran_2026-05-15_a__14.12.10-d1ddc812-1a95-4f6e-a434-19bc344e35c4.png` — see §8b.

**Build order confirmed by user:** **Brains first (P1)** → overlay UI (P5) after. Overlay **keeps tap-to-speak on the orb** (`useOrbVoice` / `toggleOrbSession`).

---

## 0. North-star goals (what we maximize)

| # | Goal | Measure |
|---|------|---------|
| G1 | **Understand compound speech** — “do A on X and B on Y” | ≥95% on 50-phrase golden set |
| G2 | **Execute all tasks** — none dropped after the first | 100% task completion or explicit failure per task |
| G3 | **Fast** — actions feel instant | p50 &lt;2s for 2-tool deterministic path; p95 &lt;8s voice E2E |
| G4 | **Reliable** — no fake “I did it” | Every claim maps to `tool.ok` JSON |
| G5 | **Forgiving** — typos, ASR errors | Fuzzy match or one clarifying question |
| G6 | **Cursor-like roles** — specialists do real work | Each task has `role` + audit trace |
| G7 | **Siri-like summon** — “Omniboard” → small orb, bottom-right | Overlay &lt;200ms to visible; wake opt-in |
| G8 | **Resident Mac app** — menu bar, always available | Tray states; launch at login |
| G9 | **Local-first** — Ollama + on-device tools | No cloud required for core loop |

---

## 1. Optimization playbook (fast paths & detours)

Use the **cheapest path that still satisfies G4**. Escalate only when confidence is low.

```text
                    ┌─────────────────────────────────────┐
                    │         User utterance               │
                    └─────────────────┬───────────────────┘
                                      ▼
              ┌───────────────────────────────────────────────┐
              │ L0: Normalize (fillers, ASR fixes, trim)       │  ~0ms
              └─────────────────────────┬─────────────────────┘
                                        ▼
              ┌───────────────────────────────────────────────┐
              │ L1: Rule segment + classify + slots (comprehension)│  ~1–5ms
              └─────────────────────────┬─────────────────────┘
                          confidence ≥ 0.85?
                    yes ──┴── no
                     ▼         ▼
    ┌────────────────────┐   ┌────────────────────────┐
    │ L2: Deterministic   │   │ L4: Small LLM planner   │  tiny model, JSON only
    │     TaskExecutor    │   │     (1 round max)       │
    │     parallel tools  │   └───────────┬────────────┘
    └─────────┬──────────┘               ▼
              │              ┌────────────────────────┐
              │              │ L5: Full tool loop      │  current Ollama tools
              │              │     (bounded iterations)  │
              │              └───────────┬────────────┘
              ▼                          ▼
    ┌────────────────────┐   ┌────────────────────────┐
    │ L3: Template        │   │ L6: Chat stream only    │  no tools
    │     aggregator      │   │     + memory RAG        │
    │     (no final LLM)  │   └────────────────────────┘
    └─────────┬──────────┘
              ▼
         User reply + optional TTS
```

### Detours & accelerators (by layer)

| Technique | Saves | Risk | When |
|-----------|-------|------|------|
| **Skip Chroma** on action/task graphs | 50–300ms + tokens | Miss context for “remember when we…” | `is_action` or graph has no `memory_*` intent |
| **Skip final Ollama stream** after tools | 2–30s | Robotic phrasing | `OMNIBOARD_SKIP_LLM_AGGREGATOR=true` + all tools succeeded |
| **`asyncio.gather` independent tasks** | Sum → max latency | Race if false dependency | Tasks with empty `depends_on` |
| **Pre-warm Whisper** (background thread) | 1–3s first utterance | RAM | App launch / tray start |
| **Pre-warm Ollama model** (`/api/generate` noop) | 1–5s cold | RAM | Optional setting |
| **Regex / dictionary launch** before LLM | Full tool round | Miss odd phrasing | Single-app open only (keep as L1 subset) |
| **Cache allow-list fuzzy index** | Per-turn string ops | Stale until env reload | App name resolution |
| **AppleScript connection reuse** | 100–500ms/task | Process pool complexity | Phase 2 macOS perf |
| **EventKit instead of AppleScript** (Calendar) | 200ms–2s | PyObjC + TCC packaging | After MVP stable |
| **URL schemes for Maps** (already) | No script | N/A | Keep |
| **Stream per-task status to UI first** | Feels instant | Noise if too chatty | “Opening Safari…” before slow tools finish |
| **Speculative execution** | Wall-clock | Wrong action if misclassified | Only confidence ≥0.95 + reversible ops (launch) |
| **Two-tier models** | Planner latency | Ops complexity | `tiny` plan + `main` chat only |
| **Fix tool loop → use augmented messages** | Fewer bad tool picks | Larger prompts | When memory needed for tool choice |
| **Don't open full app window on summon** | Context switch | Discovery | Overlay-only path (UI) |
| **Keyword spotting vs full STT always-on** | CPU/battery | Extra SDK | Wake word only until utterance end |

### Reliability detours (not speed, but mandatory)

| Technique | Prevents |
|-----------|----------|
| Per-task `ok` in aggregator | “Opened reminder in Safari” |
| Scoped segments (`on Safari` binds launch only) | Cross-app confusion |
| Golden test suite (50+ multi-intent) | Regressions |
| `GET /diagnostics` + task trace in logs | Support/debug |
| User confirm for write/destructive | Calendar create, send mail |
| Explicit partial-failure replies | Silent drop of task 2 |

---

## 2. Workstream plans (issue → now → target → how)

### 2.1 Multi-task comprehension

| | |
|--|--|
| **Issue** | One utterance with multiple jobs only runs the first (or LLM picks one). “Open Safari and remind me…” loses the reminder. |
| **Now** | Full-string fast paths; Ollama max 3 tool iterations; no segmentation. |
| **Target** | Every compound request → `TaskGraph` → all tasks run (parallel or sequential). |
| **How** | `comprehension.py` (segment, classify, slots) → `task_graph.py` → `task_executor.py` → `aggregator.py`; wire in `orchestrator` **before** fast path; deprecate whole-string `try_fast_macos_reply` for compounds. |
| **Optimize** | L1 deterministic path; gather parallel; template aggregator; golden tests in CI. |

---

### 2.2 Reasoning / orchestrator

| | |
|--|--|
| **Issue** | Reasoning prepares augmented messages but tool loop uses **raw** history; intent hints are tags only, not a plan. |
| **Now** | `ReasoningTurnEngine` + `intent_router` hints; single exit after first fast match. |
| **Target** | Comprehension drives execution; reasoning augments **chat-only** turns and optional planner fallback. |
| **How** | Reorder: `comprehend → execute graph → (optional) LLM polish`; pass `TaskGraph` into tool loop when L4/L5; skip memory on pure action graphs. |
| **Optimize** | Trivial greetings stay on `FAST_SYSTEM`; action graphs skip Chroma entirely. |

---

### 2.3 Specialist / sub-agents (Cursor-like)

| | |
|--|--|
| **Issue** | Specialists are event-bus stubs; user expects Cursor-style delegated work. |
| **Now** | `AutomationRoleAgent.on_event` → no-op; all tools via single executor. |
| **Target** | `TaskRouter` assigns `role_automation` \| `role_memory` \| `role_research`; executors run and return structured results. |
| **How** | `AutomationRoleExecutor.run(task)`; memory/research later; orchestrator calls executor not bus for tasks. |
| **Optimize** | Parallel automation tasks in one wave; bus only for telemetry/analytics. |

---

### 2.4 Speed & latency

| | |
|--|--|
| **Issue** | Compound actions wait on 1–3 Ollama rounds + final stream (often 10–45s local). |
| **Now** | Fast path only for single-intent regex; else full tool loop + stream. |
| **Target** | p50 &lt;2s for 2+ tool graphs without main LLM. |
| **How** | L2+L3 path default for high confidence; stream task status immediately; pre-warm voice model. |
| **Optimize** | See §1 table; env flags documented in `REASONING_ARCHITECTURE.md` §8. |

---

### 2.5 Reliability & honesty

| | |
|--|--|
| **Issue** | Model claims actions not backed by tools; wrong app context (Safari vs Reminders). |
| **Now** | Canned replies for launch-only; mixed tools still use LLM stream. |
| **Target** | Aggregator reads only tool JSON; per-task success/fail lines. |
| **How** | Extend canned pattern to all tools; system rule + tests that forbid success text without `ok:true`. |
| **Optimize** | Structured trace returned to UI for power users. |

---

### 2.6 Typo & ASR tolerance

| | |
|--|--|
| **Issue** | “safri”, “350pm”, “reminde” miss regex and tools. |
| **Now** | Strict regex; no fuzzy app index; reminders lack due time. |
| **Target** | Closest allow-listed app; parsed due datetime; one clarifying question if ambiguous. |
| **How** | `rapidfuzz` or edit distance on allow-list; `dateparser` / time rules; extend `reminders_add` AppleScript. |
| **Optimize** | Cache normalized utterance per session for follow-ups. |

---

### 2.7 macOS services (tools)

| | |
|--|--|
| **Issue** | Limited tools; incomplete slots (no reminder time); Mail/Notes not wired. |
| **Now** | Calendar read, maps, contacts, reminders list/add (no due), launch_app. |
| **Target** | Full Tier-1 read/write per `PHASE3_MACOS_SERVICES_PLAN.md`; correct routing Reminders vs Calendar. |
| **How** | Continue macOS module pattern; comprehension maps intents → tools; confirm UI for writes. |
| **Optimize** | EventKit for calendar read; batch AppleScript; permission cache in diagnostics. |

---

### 2.8 Voice pipeline

| | |
|--|--|
| **Issue** | One transcript string enters chat; errors compound in comprehension. |
| **Now** | Orb → single Whisper → `sendMessage`; Web Speech preview. |
| **Target** | Same `TaskGraph` as typed chat; show parsed plan on orb before execute. |
| **How** | `comprehend(transcript)` in desktop before API or API endpoint `/comprehend` for preview. |
| **Optimize** | tiny Whisper default; VAD unchanged; don’t run live-chunk + orb together. |

---

### 2.9 Memory / RAG

| | |
|--|--|
| **Issue** | Memory injected when harmful for tool turns; not linked to contacts/tasks. |
| **Now** | Chroma top-k on user message; skipped for `is_action_request`. |
| **Target** | Memory only on `memory_recall` tasks; optional relational metadata later. |
| **How** | Router sends recall intents to `role_memory`; don’t inject on automation graphs. |
| **Optimize** | Keep TokenJuice compaction; smaller k for speed. |

---

### 2.10 Siri-style overlay UI

| | |
|--|--|
| **Issue** | Assistant lives in full app window; large center orb; not “always there” like Siri. |
| **Now** | `JarvisOrb` ~140px in conversation panel; tray + global shortcut summon **main window**. |
| **Target** | Say “Omniboard” → compact overlay bottom-right; listen → act → brief reply → auto-dismiss. |
| **How** | See §8; Electron transparent `BrowserWindow`; reuse orb visual at ~64–80px; wire `useOrbVoice`. |
| **Optimize** | Don’t focus main window on summon; tray reflects state; optional expand to full chat. |

---

### 2.11 Resident runtime (menu bar, wake word)

| | |
|--|--|
| **Issue** | Dev mode (`npm run dev`); wake word placeholder only. |
| **Now** | Tray exists; `ModularWakePlaceholder`; no Porcupine. |
| **Target** | .dmg, login item, wake “Omniboard”, API with app. |
| **How** | `electron-builder`; opt-in wake in Settings; keyword SDK in main process → `showOverlay()`. |
| **Optimize** | API in child process or LaunchAgent; health in tray menu. |

---

### 2.12 Permissions & settings UX

| | |
|--|--|
| **Issue** | Allow-list via `.env`; Calendar/Reminders TCC opaque. |
| **Now** | `OMNIBOARD_AUTOMATION_ALLOWED_APPS`; errors mention System Settings. |
| **Target** | Settings UI: apps picker + permission status per service. |
| **How** | Desktop settings panel; diagnostics drives ✅/❌; deep links to Privacy. |
| **Optimize** | Probe permissions on startup (light AppleScript ping). |

---

## 3. UI vision (confirmed from your reference screenshot)

### Mental model: **Siri-like resident strip, bottom-right — captions left, orb right**

Your mock (red annotations on the macOS desktop) locks layout:

| Element | Your mock | Product spec |
|---------|-----------|----------------|
| **Orb** | Red circle, bottom-right, above Dock | **~56–72px** tappable control; same behavior as today: **tap to start / tap to stop** (`useOrbVoice.toggleOrbSession`) |
| **Live captions** | Three horizontal lines **to the left** of the orb | 1–3 lines of live transcript + status (“Opening Safari…”) + short reply; right-aligned block ending beside orb |
| **Placement** | Floats over wallpaper/apps | Frameless Electron overlay; `visibleOnAllWorkspaces`; margin **16–24px** from right, **~80–100px** above Dock (safe area) |
| **Chrome** | No window frame | Transparent background; optional subtle glass behind caption text only |
| **Summon** | (Later) “Omniboard” + tray/shortcut | Overlay appears **without** forcing full app window; main app for history/settings via “Expand” |

### Layout (matches your drawing)

```text
┌──────────────────────────────────────────── desktop ───┐
│  [menu bar: Omniboard icon]                             │
│                                                         │
│              (folders, apps — unchanged)                │
│                                                         │
│              ┌─────────────────────────┐  ┌────┐        │
│              │ line 3 (reply / status) │  │    │        │
│              │ line 2 (live words…)    │  │ ◉  │ ← tap │
│              │ line 1 (listening…)   │  │orb │        │
│              └─────────────────────────┘  └────┘        │
│ ═══════════════════════════════ dock ══════════════════ │
└─────────────────────────────────────────────────────────┘
     captions grow LEFTWARD ◄──              orb fixed corner
```

### Interaction (non-negotiable — you confirmed)

1. **Press orb** → start listen session (mic + live captions + VAD / tap-stop).  
2. **Press orb again** (or silence) → finalize → Whisper → **comprehension (P1)** → execute tasks → show brief reply in caption area.  
3. Optional second tap or timeout → dismiss overlay (settings).  

Wake word (later) only **opens** this same overlay + starts listen — it does not replace tap.

### What it is **not**

- Not the large **center** `JarvisOrb` in Conversation as the primary surface (keep for full-chat mode or remove later).  
- Not in-app only — must work when Omniboard window is in background.  
- Not replacing tool execution — UI reflects `TaskGraph` progress after P1.

---

## 4. Unified delivery timeline

Prioritize **brains first, shell second** so overlay summons something that already handles multi-task.

| Phase | Weeks (rough) | Deliverables | Goals hit |
|-------|---------------|--------------|-----------|
| **P0** | 0.5 | Golden test list; env flags; fix tool/raw message wiring | G4, G9 |
| **P1** | 1–2 | Comprehension + TaskGraph + parallel executor + aggregator + reminder due time | G1, G2, G3, G4 |
| **P2** | 1 | Fuzzy apps + time parsing + 50 tests CI | G5 |
| **P3** | 1 | Specialist executors + task trace | G6 |
| **P4** | 1 | Voice shows plan; stream per-task status | G3, G7 partial |
| **P5** | 1–2 | Overlay window U1–U2 (shortcut/tray summon first) | G7 — **in progress (U1–U2 shipped)** |
| **P6** | 1–2 | Wake word U3 + tray states + .dmg/login item | G7, G8 |
| **P7** | ongoing | Mail/Notes/calendar create, Settings permissions | G1, G12 |

**Parallel track:** macOS tools expand as comprehension intents grow.

---

## 5. Decision log (defaults unless you change them)

| Question | Default |
|----------|---------|
| Reminder vs Calendar for “at 3:50” + “remind” | **Reminders** |
| Build order | **P1 comprehension before P5 overlay** — **confirmed by user** |
| Overlay interaction | **Tap orb** to speak (same as `useOrbVoice`) — **confirmed by user** |
| Final LLM after tools | **Off** when all `ok:true` (template aggregator) |
| Wake word | **Opt-in**; keyword only until utterance ends |
| Main window on summon | **No** — overlay only; “Expand” opens app |
| Image required for | Overlay visual tokens (P5); not for P1 |

---

## 6. §8b Visual spec (from reference image)

**Asset:** `Capture_d_e_cran_2026-05-15_a__14.12.10-d1ddc812-1a95-4f6e-a434-19bc344e35c4.png`

| Token | Value (implement in P5) |
|-------|-------------------------|
| Orb size | 64px default (56–72 range) |
| Orb position | Anchor bottom-right of **visible display** (per-screen in multi-monitor later) |
| Caption block | Max width ~320px; 2–3 lines; `text-align: right`; sits immediately left of orb with 8–12px gap |
| Typography | System UI / SF Pro; 13–15px; high contrast on glass or dark pill |
| Idle orb | Subtle ring (zinc/emerald like `JarvisOrb`) |
| Listening | Green pulse + VAD level ring (reuse existing orb logic) |
| Processing | Amber/zinc pulse; caption shows task strip from P4 |
| Dismiss | Auto 10s after reply; click outside or Escape; orb tap when idle closes |
| Component split | `OverlayHud.tsx` = caption stack + `OverlayOrb.tsx` = small `JarvisOrb` variant |

**Open for polish (your call later):** exact colors, glass vs solid pill, French/English UI strings.

---

## 7. Checklist before “done”

- [ ] 50-phrase multi-task golden suite green
- [ ] p50 deterministic 2-tool &lt;2s (local dev machine baseline)
- [ ] Zero success claims without tool `ok`
- [ ] Overlay summon &lt;200ms; voice E2E acceptable
- [ ] Wake word opt-in documented
- [ ] Diagnostics lists tools + last task trace
- [ ] User can run without editing `.env` for common apps (Settings picker)
