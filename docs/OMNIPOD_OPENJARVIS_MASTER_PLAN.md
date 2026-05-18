# Omniboard → Omnipod / OpenJarvis-class system

**Master plan (revised)** — constraints, paywall policy, full workflow, and what we add.

**Last updated:** 2026-05-15 (v2 — MLX-first, Safari de-emphasized)  
**Sources studied:** [jarvis-mlx](https://github.com/huwprosser/jarvis-mlx), [ethanplusai/jarvis](https://github.com/ethanplusai/jarvis), [OpenJarvis](https://github.com/open-jarvis/OpenJarvis)

**Status:** **APPROVED 2026-05-15** — implementation in progress.

| Decision | Your choice |
|----------|-------------|
| Orb color | **Omniboard gold** (Three.js particles) |
| MLX model | **Larger / smarter** — `Meta-Llama-3.1-8B-Instruct-4bit` |
| Safari | **Leave dormant** (no new Safari work) |
| Inference | **`auto`** — MLX-LM when possible; Ollama otherwise (Intel Mac today) |

**Your rules (authoritative):**

1. **No paid services required** — nothing that needs a subscription, API key with billing, or per-use cloud fees for core operation.
2. **Full rewrite is allowed** — architecture can change if the result is better or more efficient.
3. **OpenJarvis-level fluency and capabilities** — skills, connectors, voice loop, orb, agents, memory.
4. **13k OpenClaw skills** — yes, with sandboxing (free to import; individual skills may *mention* paid tools).
5. **Ethan-style particle orb** — replicate Three.js orb behavior on overlay.
6. **MLX-first inference** — fastest local stack for voice/chat; Ollama is fallback only where MLX cannot run.
7. **Safari is not a product pillar** — web = search + skills + agents; any legacy Safari code is optional macOS glue, not the vision.

---

## 0. Why Safari kept appearing (and what we do now)

Safari showed up in older Omniboard docs because **early prototypes** added macOS AppleScript tools (`open URL`, `search`, `read tab`) as a quick demo path. That is **not** what you are building toward.

**Your mental model is correct:** for you, “search the web” is **web search** (DuckDuckGo / skills / agent tools), not “control Safari.”

| Priority | Capability |
|----------|------------|
| **Core** | Voice orb, MLX brain, skills (OpenClaw), ReAct agent, memory, connectors, Playwright when a real browser is needed |
| **Optional** | Existing Safari AppleScript tools — kept only if useful on Mac; **not** in marketing, phases, or exit criteria |
| **Not a focus** | Safari-specific comprehension patterns — will be generalized (“search for X”, “open this URL”) without naming a browser |

The rest of this document **does not treat Safari as a flagship feature.**

---

## 1. Paywall policy (the only hard “no”)

### 1.1 Free by default (core Omniboard / Omnipod)

| Component | Free option | Notes |
|-----------|-------------|--------|
| **LLM inference (primary)** | **MLX-LM** (`mlx-lm`) | **Default** on Apple Silicon (your Mac, Omnipod). Fastest path for low-latency voice/chat. **Free.** |
| **LLM inference (fallback)** | **Ollama** | Only when MLX is unavailable (Intel Mac, Linux dev box, CI). Not the shipped Omnipod default. |
| **STT (primary on Mac)** | **MLX Whisper** | Lower latency on Apple Silicon when wired. |
| **STT (fallback)** | **faster-whisper** | Cross-platform / CPU fallback. |
| **TTS** | **macOS `say`**, **Kokoro** (if bundled) | No API key. |
| **Web search** | **DuckDuckGo** (`ddgs`) | Default; no key. This is “search the web,” not Safari. |
| **Browser automation** | **Playwright** (local Chromium) | When a skill/agent needs a real browser. |
| **Safari (legacy)** | AppleScript | **Optional** macOS extra only; not in core workflow. |
| **Skills import** | **Hermes**, **OpenClaw** (Git clone) | Free repos; [openclaw/skills](https://github.com/openclaw/skills). |
| **Memory / RAG** | SQLite FTS + local embeddings (e.g. `sentence-transformers` + FAISS CPU) | Free; runs offline after model download. |
| **Desktop** | **Electron** (or later Tauri) | Free. |
| **Three.js orb** | **three** npm package | Free. |

### 1.2 Paid or optionally-paid (off by default, never required)

These appear in reference repos but **must not be required** for Omniboard to work:

| Service | Used in | Omniboard stance |
|---------|---------|------------------|
| Anthropic API | ethan Jarvis | **Off** — use Ollama/MLX only unless user adds key |
| Fish Audio TTS | ethan Jarvis | **Off** — use `say` / Kokoro |
| Cartesia TTS | OpenJarvis presets | **Off** — optional plugin if user supplies key |
| OpenAI API | OpenJarvis cloud extras | **Off** for core |
| Deepgram STT | OpenJarvis extra | **Off** |
| Tavily search | OpenJarvis (primary search) | **Off** — use DuckDuckGo only unless user adds key |
| WandB / cloud eval | OpenJarvis research | **Off** for product |

### 1.3 “Free but needs your own account” (connectors)

OAuth to **your** Gmail/Google Calendar is free at API level (Google Cloud project, no fee for personal use within quotas). Omniboard will treat these as **optional connectors**, not core.

### 1.4 OpenClaw skills and payment

- **Importing ~13k skills:** **free** (clone GitHub repo).
- **Running a skill:** may *instruct* the agent to use a paid API — **sandbox + capability policy** blocks or asks confirmation before network/paid calls.
- **Community skills:** **in** — with trust tiers (OpenJarvis model): `bundled` → `workspace` → `indexed` → `unreviewed`.

---

## 2. MLX-LM as default (your speed goal)

You asked: **can everything default to MLX-LM?** Ollama feels slow; you want the fastest stack for voice and UI.

### 2.1 Short answer

| Target | Default engine |
|--------|----------------|
| **Omniboard on your Apple Silicon Mac** | **MLX-LM only** (preset + doctor enforce it) |
| **Omnipod hardware (Apple Silicon)** | **MLX-LM only** |
| **Intel Mac / Linux / Windows** | MLX **cannot run** (Apple’s MLX framework is Apple Silicon–only). Fallback: **Ollama** or **llama.cpp** — not used for Omnipod ship target |

So: **yes, “everything MLX” for the product you care about** (Mac + Omnipod). We are not splitting “Omnipod = MLX, dev = Ollama” as equal choices — **MLX is the real default**; Ollama is a compatibility escape hatch.

### 2.2 Why MLX is faster than Ollama (on your hardware)

- **MLX** runs models directly on Apple GPU/ANE with Metal-optimized kernels.
- **Ollama** is a separate server process + HTTP; fine for convenience, often **higher latency** for interactive voice (round-trips, scheduling).

For **fluency** (listen → think → speak), we optimize the hot path for **in-process MLX** streaming, not Ollama HTTP.

### 2.3 What we will change in code (after you approve)

1. Add **`MLXInferenceEngine`** as **primary** (load model, stream tokens, tool-calling loop).
2. **Rewire** orchestrator, ReAct agent, and voice “thinking” step to call MLX first.
3. Keep **Ollama adapter** behind `engine = ollama` for non–Apple Silicon only.
4. **Installer / doctor:** on Apple Silicon, download MLX weights (Hugging Face), **do not require Ollama** for first run.
5. **STT:** prefer MLX Whisper on Mac; faster-whisper as fallback.
6. Deprecate Ollama as default in `.env` / presets (e.g. `OMNIBOARD_INFERENCE_ENGINE=mlx`).

### 2.4 Platform reality (Intel Mac vs Apple Silicon)

| Your Mac | Engine | Install |
|----------|--------|---------|
| **Intel** (x86_64) | **Ollama only** — MLX cannot run | [ollama.com](https://ollama.com) + `ollama pull llama3.1:8b` |
| **Apple Silicon** (M1/M2/M3) | **MLX-LM** (fastest) or Ollama | `pip install mlx-lm` in API venv |

**Do not run `pip install mlx-lm` on Intel** — pip fails with `ResolutionImpossible` because the `mlx` wheel does not exist for x86_64.

Set `OMNIBOARD_INFERENCE_ENGINE=auto` (recommended): Omniboard picks **MLX-LM** on M-series Macs when `mlx-lm` is installed, and **Ollama** on Intel Mac / when MLX is unavailable. On your Intel Mac today, `auto` → Ollama. Omnipod (Apple Silicon) → MLX without changing config.

**MLX-LM on Linux/Windows:** also not supported; use Ollama there too.

| | MLX-LM | Ollama |
|--|--------|--------|
| **Cost** | Free | Free |
| **Apple Silicon** | **Primary** | Fallback only |
| **Other platforms** | N/A | Fallback for dev/CI |
| **Models** | HF MLX quants | `ollama pull` |

**You do not pay for MLX.** One-time model download, same idea as Ollama pulls.

---

## 3. What we are willing to rewrite

Nothing is sacred except **your goals** (local-first, no paywall, Omnipod hardware).

| Keep conceptually | May replace implementation |
|-------------------|----------------------------|
| Comprehension → plan → execute | Yes — merge with OpenJarvis orchestrator + skills |
| Browser / web | Yes — **search (ddgs) + Playwright + skills**; Safari tools optional legacy |
| Electron overlay + tray | Yes — or Tauri later if better for Omnipod |
| Ollama-centric brain | Yes — **replace with MLX-first** on Apple Silicon |
| FastAPI backend | Yes — expand to OpenJarvis-scale server surface |
| Chroma memory | Yes — unify with SQLite FTS + RAG index |

**Target:** Omniboard codebase becomes **OpenJarvis-shaped** with Omniboard/Omnipod branding and your orb UX.

---

## 4. Revised “will NOT add” (paywall only)

Only list items that **require payment** for normal operation:

1. **Required** Anthropic / OpenAI / Fish / Cartesia / Deepgram / Tavily for core chat or voice.
2. **Required** cloud-hosted brain (everything must run on device or self-hosted Ollama/MLX).
3. Skills that **only** work with a paid API and no free fallback — mark **disabled** in catalog, not banned from import.

**Removed from old “will not add” (now IN scope):**

- Full architecture rewrite  
- MLX as default on Apple Silicon  
- 13k OpenClaw skills (with sandbox)  
- Community / unreviewed skills (with trust tiers + capability gates)  
- ReAct agent alongside comprehension  
- Workflow DAGs  
- Connector OAuth (optional, free with user Google account)  
- Playwright, screen vision (local models only for vision if needed)

---

## 5. What we have today (baseline)

See also `docs/STATUS_CROSS_REFERENCE.md`, `docs/MASTER_PLAN.md`.

| Area | Status |
|------|--------|
| FastAPI: chat, voice, conversations, memory, automation, agents, diagnostics | Done |
| Ollama orchestrator + specialists | Done |
| Comprehension + TaskGraph (incl. legacy Safari patterns) | Done — Safari patterns **not** product focus |
| faster-whisper + macOS TTS | Done |
| Electron: tray, shortcut, overlay, main panel | Done |
| EventBus | Done, underused in UI |
| Tool registry (basic) | Partial |
| Connector plugins | Scaffold only |
| Skills | **Not yet** |
| Three.js orb | **Not yet** (SVG golden orb) |
| OpenClaw sync | **Not yet** |
| Trace store / doctor / presets | **Not yet** |
| Main UI streaming | Partial (API yes, UI incomplete) |

---

## 6. What we will add (full list)

### 6.1 Voice & fluency (ethan + OpenJarvis + mlx)

- Voice state machine: `idle → listening → transcribing → thinking → speaking`
- Pause mic during TTS; barge-in stops playback
- Server Whisper as truth; live captions optional
- WebRTC VAD or robust end-of-utterance (mlx pattern)
- Pipeline always visible on overlay (no hidden errors)
- Optional listen beeps
- STT/TTS **registries** (free backends only by default)

### 6.2 Orb (ethan — visual parity)

- Port `frontend/src/orb.ts` → Omniboard `JarvisParticleOrb` (Three.js)
- ~2000 particles, proximity lines, electrons in `thinking`, state-driven radius/speed
- **Audio-reactive on TTS output** (AnalyserNode), not only microphone
- Transparent overlay background; large orb bottom-right
- Color: **configurable** (ethan blue `#4ca8e8` or Omniboard gold)

### 6.3 Skills platform (OpenJarvis — required)

- `SkillManager`: discover, install, enable, execute
- `skill_*` tools exposed to agents
- Importers: **bundled**, **Hermes**, **OpenClaw** (`git clone` + sync)
- **OpenClaw ~13k skills** — `omniboard skill sync openclaw` (free)
- Trust tiers: bundled / workspace / indexed / unreviewed
- Capability sandbox: `shell:execute`, `network`, `filesystem:write` gated
- CLI: `omniboard skill list|install|sync|info`
- Desktop: Skills library page
- Bundled starters: daily-digest, web-research, inbox-triage, code-lint, etc.

### 6.4 Inference & agents (OpenJarvis + Omniboard)

- **InferenceEngine registry:** **MLX-LM primary**; Ollama fallback flag only
- **Agents:** comprehension path (fast), `native_react` loop (open-ended), optional orchestrator
- **Workflow engine:** DAG for voice macros
- **Fast intent lane** (short phrases) before full LLM

### 6.5 Memory & knowledge

- SQLite FTS: memories, tasks, notes
- Integrate with or migrate Chroma
- Local RAG: index folders, hybrid BM25 + embeddings (free models)
- Rust/fast indexer (OpenJarvis) — Phase 3 for Omnipod perf

### 6.6 System automation (not browser-centric)

- **Web search** tool (DuckDuckGo) — default for “look up / search for …”
- **Playwright** — when agent needs browser control
- Screen: window list + optional local vision (MLX or Ollama vision model, free weights)
- Calendar/mail/notes: connectors + AppleScript where useful
- Legacy Safari AppleScript: **no new investment**; may remove from comprehension later

### 6.7 Platform ops

- `omniboard init --preset <name>`
- `omniboard doctor`
- Trace store (every voice turn + agent run)
- EventBus → SSE/WebSocket → overlay + main UI
- Installer script (uv, **MLX model pull on Apple Silicon**; Ollama optional)

### 6.8 Main UI (control plane)

- Streaming chat
- Tool/skill call cards
- Connectors wizard
- Trace debugger
- Skills browser
- System status (model, engine, latency)

### 6.9 Omnipod hardware (later)

- Same stack, locked presets
- MLX + smaller models by RAM tier
- Orb-first boot UI
- LED ↔ voice state (firmware)
- Factory skill set + community opt-in

---

## 7. End-to-end workflows

### 7.1 Voice interaction (target — match OpenJarvis fluency)

```text
YOU speak
    │
    ▼
[Overlay] Mic open (always-listen or wake "Omniboard")
    │
    ▼
[VAD] End of utterance detected (WebRTC or aligned RMS)
    │
    ▼
[STT] faster-whisper (or MLX Whisper on Omnipod) → transcript
    │     Caption: "Transcribing…" → shows your words
    ▼
[API] POST /voice/turn or /conversations/.../send with transcript
    │
    ├─► [L0] Normalize text (fillers, ASR fixes)
    │
    ├─► [L1] Comprehension → TaskGraph (deterministic, fast)
    │         OR match skill shortcut / fast intent
    │
    ├─► [L2] Execute: tools + skill_* (sandbox checks)
    │         EventBus streams: "Searching the web…", "Running skill X…"
    │         Overlay captions update live
    │
    ├─► [L3] If needed: ReAct agent (**MLX**) with full tool+skill catalog
    │
    └─► [Reply] Stream text to UI + overlay caption
              │
              ▼
         [TTS] macOS say or Kokoro (free) → audio
              Orb state: speaking (particles follow TTS analyser)
              Mic paused
              │
              ▼
         [Trace] Saved to SQLite (debug + optimize later)
              │
              ▼
         [Memory] Optional REMEMBER / task updates
              │
              ▼
         Resume listening (always-listen mode)
```

### 7.2 Text chat (main window)

```text
YOU type in main app
    │
    ▼
POST /v1/chat/completions (streaming SSE)
    │
    ├─► Memory retrieval (FTS + Chroma/RAG) injected
    ├─► Agent selected: simple | react | orchestrator
    ├─► Tools + skills available per policy
    └─► Tokens stream to MessageBubble + ToolCallCards
```

### 7.3 Install & first run

```text
curl -fsSL …/install-omniboard.sh | bash   (to be written)
    │
    ├─► uv venv, pip install
    ├─► Apple Silicon: MLX-LM + download default MLX model (no Ollama required)
    ├─► faster-whisper model download
    └─► omniboard init --preset omnipod-voice-mac

omniboard doctor
    │
    └─► Reports: API, engine, STT, mic, disk, overlay

npm run dev   (dev)  OR  open Omniboard.app (ship)
```

### 7.4 OpenClaw skills sync (free)

```text
omniboard skill sync openclaw
    │
    ├─► git clone/pull https://github.com/openclaw/skills.git
    │       → ~/.omniboard/skill-cache/openclaw/
    ├─► Parse SKILL.md per skill (~13k entries)
    ├─► Index by name, category, trust=unreviewed
    └─► User enables subset in UI (don't load all into prompt at once)

On agent turn:
    │
    ├─► Catalog lists enabled skills (names + descriptions)
    ├─► LLM invokes skill_<name> if needed
    ├─► SkillExecutor checks capabilities vs user policy
    │       deny shell/network → return "not permitted" OR ask once
    └─► Result fed back to agent / user
```

### 7.5 Morning digest (scheduled, free)

```text
Cron / background job (7 AM preset)
    │
    ├─► digest_collect: calendar, mail (if connected), tasks, HN/RSS
    ├─► LLM (MLX) + jarvis persona → spoken script
    ├─► TTS (say/Kokoro) → play on device
    └─► Optional: push summary to overlay notification
```

---

## 8. Implementation phases (workflow for the team)

### Phase A — Voice works + ethan orb (P0)

| Step | Work | Outcome |
|------|------|---------|
| A1 | Voice FSM + mic/TTS gating in overlay | Reliable speak → reply |
| A2 | EventBus → overlay SSE captions | Visible progress |
| A3 | Port Three.js `orb.ts` | Ethan-style orb |
| A4 | TTS analyser → orb `speaking` | Lip-sync feel |
| A5 | Voice persona prompts | Short spoken replies |

**Exit criteria:** Speak any command on overlay (e.g. “what’s the weather” or “search for …”); see transcript, live status, hear MLX-backed reply; orb animates correctly.

### Phase B — MLX-first brain (P0 platform, before heavy skills)

| Step | Work | Outcome |
|------|------|---------|
| B1 | `InferenceEngine` interface | Pluggable LLM |
| B2 | **MLX-LM adapter + streaming** (Apple Silicon) | Primary fast inference |
| B3 | Rewire orchestrator + agents to MLX | Voice/chat use MLX by default |
| B4 | Ollama adapter as `engine=ollama` fallback only | Intel/Linux dev only |
| B5 | Preset + `.env`: `OMNIBOARD_INFERENCE_ENGINE=mlx` | No accidental Ollama default |
| B6 | `omniboard doctor` (MLX model present, GPU, latency smoke test) | Health checks |

### Phase C — Skills core + OpenClaw (P1)

| Step | Work | Outcome |
|------|------|---------|
| C1 | `app/skills/` module (manager, loader, adapter) | Skills exist |
| C2 | 10 bundled skills | Out-of-box value |
| C3 | OpenClaw resolver + `skill sync openclaw` | ~13k skills available |
| C4 | Security: trust tiers + capability policy | Safe community skills |
| C5 | Wire `skill_*` into ReAct + orchestrator | Agent can call skills |
| C6 | Comprehension routes obvious intents to skills/tools | Speed |
| C7 | CLI + desktop Skills page | User manages skills |

**Exit criteria:** `omniboard skill sync openclaw`; enable 5 skills; voice or chat invokes one successfully.

### Phase D — OpenJarvis parity (P1–P2)

| Step | Work | Outcome |
|------|------|---------|
| D1 | Trace store + UI debugger | Trust + debug |
| D2 | Main UI streaming chat | Chat parity |
| D3 | FTS memory + tasks | Remember / list |
| D4 | ReAct agent mode | Open-ended tasks |
| D5 | Workflow macros (3–5) | Repeatable flows |
| D6 | Web search tool (ddgs only default) | Free research |
| D7 | Playwright tool | Fallback browser |
| D8 | Connectors v1 (Gmail/calendar optional) | Life assistant |

### Phase E — Omnipod image (P3)

| Step | Work | Outcome |
|------|------|---------|
| E1 | Installer + bundled services | Appliance |
| E2 | RAM-tier model presets | Hardware SKUs |
| E3 | MLX Whisper + optional Kokoro TTS | On-device audio |
| E4 | RAG index at scale | Full computer memory |
| E5 | Hardware LED API | Physical states |

---

## 9. Architecture target (after rewrite)

```text
┌─────────────────────────────────────────────────────────────┐
│  Electron: Overlay (Three.js orb) + Main UI (chat/skills/…)   │
└────────────────────────────┬────────────────────────────────┘
                             │ REST + SSE
┌────────────────────────────▼────────────────────────────────┐
│  omniboard-api (FastAPI)                                     │
│  ┌──────────────┐ ┌─────────────┐ ┌────────────────────────┐ │
│  │ Voice STT/TTS│ │ Comprehend  │ │ SkillManager           │ │
│  │ registry     │ │ TaskGraph   │ │ OpenClaw/Hermes/bundled│ │
│  └──────────────┘ └─────────────┘ └────────────────────────┘ │
│  ┌──────────────┐ ┌─────────────┐ ┌────────────────────────┐ │
│  │ Inference    │ │ Agents:     │ │ Tools: search, playwright,│ │
│  │ MLX (primary)│ │ react, etc. │ │ skills, shell*…          │ │
│  │ Ollama (fb)  │ │             │ │                          │ │
│  └──────────────┘ └─────────────┘ └────────────────────────┘ │
│  EventBus → Traces → SSE                                       │
│  Memory: SQLite FTS + optional Chroma/RAG                      │
└─────────────────────────────────────────────────────────────┘
         * shell gated by skill capability policy
```

---

## 10. Effects & decisions (summary table)

| Decision | Effect | Payment |
|----------|--------|---------|
| **MLX default on Apple Silicon (product)** | Lowest latency voice/chat | Free |
| Ollama fallback only | Intel/Linux/CI when MLX unavailable | Free |
| Full skill platform + OpenClaw sync | Huge capability surface | Free import; sandbox runtime |
| Rewrite agents around registries | More code short-term; cleaner long-term | — |
| Ethan orb | User sees familiar Jarvis motion | Free (three.js) |
| No Tavily/Fish/Anthropic required | Slightly weaker search/voice than demos unless user adds keys | **No paywall** |
| DuckDuckGo + MLX + skills | Core flows stay free and local | Free |

---

## 11. Approval checklist (sign off before coding)

Reply **approved** (or edit this list). Implementation starts only after that.

| # | Decision | Proposed default |
|---|----------|------------------|
| 1 | **Inference** | MLX-LM primary on Apple Silicon; Ollama fallback only elsewhere |
| 2 | **Safari** | Not a pillar; no new Safari work; generalize “search/open URL” |
| 3 | **Orb color** | Your choice: ethan blue `#4ca8e8` vs Omniboard gold |
| 4 | **Build order** | **B (MLX)** can run parallel with **A (voice+orb)**; then **C (skills)** |
| 5 | **OpenClaw** | Sync all ~13k; **enable curated subset** by default |
| 6 | **Desktop shell** | Electron for v1 |
| 7 | **Paywall** | Unchanged — no required paid APIs |

**Suggested first coding tranche after approval:** Phase A (voice + Three.js orb) + Phase B (MLX engine wired as default).

---

## 12. What to decide next (optional tweaks)

1. **Default MLX model size** (e.g. 3B vs 8B) — trade speed vs quality on your RAM.  
2. **Remove Safari tools entirely** vs leave dormant (recommend: leave dormant, stop documenting).  
3. **Phase order:** MLX before skills vs skills before MLX (recommend: **MLX + voice in parallel**).

---

## 13. Related docs in this repo

| Doc | Purpose |
|-----|---------|
| `docs/MASTER_PLAN.md` | L0–L6 routing, performance detours |
| `docs/COMPREHENSION_AND_SIRI_UI_PLAN.md` | Overlay + comprehension detail |
| `docs/VOICE_WORKFLOW.md` | Current voice pipeline |
| `docs/NEXT_STEPS_ROADMAP.md` | Playwright sidecar, etc. |
| `docs/STATUS_CROSS_REFERENCE.md` | What exists vs gaps |

---

## 14. References

- OpenJarvis skills: https://open-jarvis.github.io/OpenJarvis/user-guide/skills/
- OpenClaw skills repo: https://github.com/openclaw/skills
- agentskills.io specification (used by OpenJarvis)
- mlx-lm: https://github.com/ml-explore/mlx-examples (Apple MLX)

---

*This document supersedes the earlier “will not add MLX / will not add OpenClaw skills” recommendations. Only **paid required services** are excluded.*
