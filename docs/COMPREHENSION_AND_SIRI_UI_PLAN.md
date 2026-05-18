# Comprehension + multi-task + Siri-style UI — master plan

**Status:** Planning only. Overlay UI still blocked on user reference image.

This doc ties together:
1. **Universal multi-task** — any compound request (“do this on Safari, then that in Reminders”, maps + calendar + mail, etc.)
2. **Cursor-style specialist dispatch** — task graph → role executors → aggregated reply
3. **Comprehension layer** — segment, fuzzy match, slot-fill, execute all tasks **faster**
4. **Siri-like summon UI** (wake word → small orb, bottom-right)

**Deep dive on current reasoning:** [`REASONING_ARCHITECTURE.md`](./REASONING_ARCHITECTURE.md)

Related: [`PHASE3_PLAN.md`](./PHASE3_PLAN.md), [`PHASE3_MACOS_SERVICES_PLAN.md`](./PHASE3_MACOS_SERVICES_PLAN.md), [`VOICE_WORKFLOW.md`](./VOICE_WORKFLOW.md).

---

## 1. What went wrong (your Safari + milk example)

### Observed behavior
- Safari opened.
- Reminder at 3:50 PM did **not** run (or felt “attached” to Safari).

### Root causes in the current stack

| Layer | Behavior today | Why it breaks compound requests |
|-------|----------------|--------------------------------|
| **Fast path** (`try_fast_macos_reply`) | Only matches **entire** utterance (`^open Safari$`) or calendar-only phrases | “Open Safari **and** add a reminder…” matches **nothing** → falls through |
| **Orchestrator** | First fast hit **returns immediately** (one reply, one action) | Even if we added launch fast path on a substring, we’d still stop after Safari |
| **Tool loop** | Ollama picks **one** tool per iteration (max 3); weak segmentation prompt | Model may call `launch_app` only, or narrate “open Reminders in Safari” |
| **Intent router** | Single-label hints (`automation` vs `memory`) | No **multi-intent** plan; `remind` wording not mapped to `reminders_add` |
| **`reminders_add` tool** | Title + list + body only | **No due date/time** — “at 3:50 PM” is ignored even if tool runs |
| **Voice ASR** | One blob → one string | Typos (“milk”, “3:50” → “350”) not normalized before intent |

So the failure is **not** “Reminders vs Calendar” alone — it’s **no utterance decomposition + no multi-step execution contract + incomplete reminder slots**.

### Universal rule (all domains)

Every compound utterance should become a **TaskGraph**:

```text
"Do A on/in <context₁> and do B on/in <context₂>"
  → Task₁(A, context₁)
  → Task₂(B, context₂)
  → execute all (parallel if independent, sequential if "then"/depends)
  → one combined honest reply
```

Applies equally to: multiple apps, app + reminder, calendar read + launch, maps + contact lookup, mail + notes, etc. Safari+milk was one instance, not a special case.

---

## 2. Reminders vs Calendar — product rule

Use this when comprehension routes an action:

| User means | Route to | Examples |
|------------|----------|----------|
| Task / todo / “remind me” / “don’t forget” | **Reminders** (`reminders_add`) | “remind me to buy milk”, “add a reminder for milk at 3:50” |
| Meeting / appointment / blocked time / “schedule” | **Calendar** (`calendar_create_event` — later, with confirm) | “schedule dentist Friday 2pm”, “put lunch on my calendar” |
| “What’s on my calendar” | **Calendar read** (`calendar_list_events`) | Already shipped |
| Ambiguous (“milk at 3:50” only) | **Default Reminders** if verb is remind/add/task; **Calendar** if verb is schedule/meeting/book | Ask one clarifying question only if still ambiguous |

**Your phrase** (“add a reminder to buy milk at 3:50 PM”) → **Reminders**, not Safari, not Calendar.

Safari should only run when the segment is explicitly **open/launch Safari** (or browser), not because the whole sentence mentions an app once.

---

## 3. Comprehension + specialist dispatch (Cursor-style)

### 3.0 How this connects to “sub-agents”

Today’s `specialist_*` modules only **listen** to the event bus — they do not run tasks. The rework promotes them to **executors**:

```text
User message
    → Comprehension (segment + classify + slots)
    → TaskGraph (N tasks, optional dependencies)
    → TaskRouter (task.intent → role_automation | role_memory | role_research)
    → TaskExecutor
          • parallel wave: asyncio.gather for independent tasks
          • sequential wave: "then", depends_on edges
    → Aggregator (template or tiny LLM polish)
    → stream to UI (+ per-task status lines)
```

This mirrors **Cursor multi-agent**: parent plans, children with narrow tools execute in parallel, parent synthesizes. Omniboard’s children are **role executors** backed by macOS tools / Chroma / Ollama — not codebase explorers.

| Cursor concept | Omniboard equivalent |
|----------------|----------------------|
| Parent agent plan | `comprehension.py` → `TaskGraph` |
| Subagent with tool subset | `AutomationRoleExecutor` (launch, reminders, calendar, maps, contacts) |
| Parallel explore | `asyncio.gather` on independent tasks |
| Subagent summary | Per-task `ToolResult` JSON |
| Final answer | `aggregator.py` |

### 3.1 Design goals

1. **Segment** compound speech/text into independent intents (order preserved) — **any** verbs/apps, not a fixed list.
2. **Normalize** typos, ASR errors, and informal time (“350pm”, “at 3 50”).
3. **Slot-fill** per intent: app, reminder title, due datetime, contact name, place, query strings.
4. **Route** each task to the correct **specialist executor** (automation vs memory vs research).
5. **Execute** all tasks (parallel when safe) and **report per step** — never imply success without tool JSON.
6. **Stay local-first** — deterministic path for high-confidence graphs (no Ollama); LLM only for ambiguous residue.
7. **Be faster** than today: skip full tool-loop + final Ollama stream when aggregator can template the reply.

### 3.2 Pipeline (insert before fast path / tool loop)

```text
Raw user text (chat or voice transcript)
        │
        ▼
┌───────────────────┐
│  Normalizer       │  lowercase hints, fix common ASR, strip fillers (“uh”, “like”)
└─────────┬─────────┘
          ▼
┌───────────────────┐
│  Segmenter        │  split on coordinators: and, also, then, plus, “,” when two verbs
└─────────┬─────────┘
          ▼
┌───────────────────┐
│  Intent classifier│  per segment: launch_app | reminder_write | calendar_read | …
└─────────┬─────────┘
          ▼
┌───────────────────┐
│  Slot extractor   │  regex + dateparser / time rules + fuzzy app names
└─────────┬─────────┘
          ▼
┌───────────────────┐
│  Execution plan   │  ordered list of {tool, args, requires_confirm?}
└─────────┬─────────┘
          ▼
   Fast executor OR Ollama tool loop (plan-aware)
```

**Integration point:** new module `app/agents/reasoning/comprehension.py` called from:
- `OrchestratorAgent.stream_chat` (before `try_fast_macos_reply`)
- `AgentToolLoop.stream_with_tools` (inject plan into system context)
- `ReasoningTurnEngine.prepare` (optional `[Comprehension]` block for the model)

### 3.3 Segmenter rules (MVP)

Split when:
- `\band\b`, `\balso\b`, `\bthen\b`, `\bplus\b` join two **action verbs**
- Comma between clauses with different verbs: “open Safari, add a reminder…”

Do **not** split:
- “open Safari **and** Maps” → two launches (still two segments)
- Single app name with “and” inside: “Simon and Garfunkel” (guard with noun phrase heuristics)

Output: `list[Segment{text, start, end}]`

### 3.4 Intent taxonomy (per segment)

| Intent | Triggers (examples) | Tool(s) |
|--------|---------------------|---------|
| `launch_app` | open, launch, start + app name | `launch_app` |
| `reminder_create` | remind, reminder, don’t forget, todo | `reminders_add` (+ due date when implemented) |
| `reminder_list` | list reminders, what’s on my reminders | `reminders_list` |
| `calendar_read` | calendar, schedule today/tomorrow | `calendar_list_events` |
| `calendar_create` | schedule, book, appointment | `calendar_create_event` (phase 3.2b + confirm) |
| `contacts_search` | find contact, phone for | `contacts_search` |
| `maps_directions` | directions to, navigate to | `maps_directions` |
| `maps_search` | show X on map | `maps_open` |
| `chat_only` | questions, greetings | no tool |

### 3.5 Typo and fuzzy matching

| Technique | Use |
|-----------|-----|
| **Normalized edit distance** | App names: “safri” → Safari if in allow-list |
| **Phonetic / token sort** | Optional for contact names |
| **Time parser** | `dateparser` or `parsedatetime` for “3:50pm”, “at 350”, “half four” |
| **Confidence score** | If best match &lt; threshold, ask: “Did you mean Safari?” |
| **LLM fallback** | Only when rules return `unknown` or conflicting intents (small prompt, JSON schema) |

Store allowed apps from `OMNIBOARD_AUTOMATION_ALLOWED_APPS` as the fuzzy dictionary for launches.

### 3.6 Execution plan contract

```python
@dataclass
class PlannedAction:
    intent: str
    tool: str
    arguments: dict
    segment_text: str
    confidence: float  # 0–1

@dataclass
class ComprehensionResult:
    segments: list[Segment]
    actions: list[PlannedAction]
    clarifications: list[str]  # questions before run
```

**Orchestrator behavior:**
1. If `actions` non-empty and all `confidence >= 0.85` → run **deterministic executor** (no Ollama).
2. If mixed confidence → run high-confidence actions, ask one question for the rest.
3. If empty → existing tool loop / chat.

**Reply format for multi-action:**
```text
Opened Safari.
Added reminder “buy milk” for 3:50 PM in Reminders.
```
(or partial failure per step)

### 3.7 Tool loop changes

- Pass `ComprehensionResult` as structured system appendix: “Execute this plan in order; do not skip steps.”
- Raise `MAX_TOOL_ITERATIONS` to `max(3, len(actions))` capped at 6.
- Ban attaching unrelated tools: prompt rule “never open a browser to complete a reminder.”

### 3.8 Voice-specific

- Run **same comprehension** on Whisper output before `sendMessage`.
- Optional: show **parsed plan** in orb subtitle (“Opening Safari · Reminder 3:50 PM”) before execute — builds trust.

### 3.9 Reminder due time (required for your case)

Extend `reminders_add` AppleScript:
- `due_iso` or `due_time` + `due_date` (default today)
- Map to Reminders `due date` property

Add tests: “buy milk at 3:50 PM” → `due` set correctly.

### 3.10 Full intent catalog (universal routing)

| Intent | Example segment | Tool / role |
|--------|-----------------|-------------|
| `launch_app` | open Safari | `launch_app` → automation |
| `reminder_create` | remind me to buy milk at 3:50 | `reminders_add` → automation |
| `reminder_list` | show my reminders | `reminders_list` → automation |
| `calendar_read` | what's on calendar tomorrow | `calendar_list_events` → automation |
| `calendar_create` | schedule lunch Friday | `calendar_create_event` → automation |
| `contacts_search` | find Alex phone | `contacts_search` → automation |
| `maps_open` | show Apple Park on map | `maps_open` → automation |
| `maps_directions` | directions to airport | `maps_directions` → automation |
| `mail_read` | unread email (future) | `mail_*` → automation |
| `notes_write` | note: buy milk (future) | `notes_*` → automation |
| `memory_recall` | what did we decide last week | Chroma → memory |
| `research` | compare two approaches | Ollama → research |
| `chat` | explain quantum computing | Ollama → chat only |

**Scoping rule:** “on Safari” / “in Mail” sets **target app** for launch or clarifies read path — it does **not** move unrelated actions (reminders) into that app.

### 3.11 Phased delivery (comprehension + specialists)

| Phase | Scope | Outcome |
|-------|--------|---------|
| **C0** | Segmenter + parallel executor + due times | Any 2+ macOS actions in one turn |
| **C1** | `TaskGraph` + `TaskRouter` + `AutomationRoleExecutor` | Specialists actually run work |
| **C2** | Fuzzy + time parsing + confidence | Typos, “350pm”, “safri” |
| **C3** | `asyncio.gather` + stream per-task status to orb | Feels much faster |
| **C4** | LLM planner fallback for messy speech | Long utterances |
| **C5** | Memory / research executors + correction learning | Full Cursor-like roster |

**Env flags:** `OMNIBOARD_COMPREHENSION_ENABLED=true`, `OMNIBOARD_COMPREHENSION_DETERMINISTIC=true`

### 3.11 Tests (acceptance)

| Input | Expected |
|-------|----------|
| Open Safari and add a reminder to buy milk at 3:50 PM | `launch_app(Safari)` + `reminders_add(title=buy milk, due=15:50)` |
| open safri and reminde me buy milk at 350pm | Same (fuzzy) |
| what's on my calendar tomorrow and open Notes | calendar read + launch Notes |
| schedule lunch with Alex Friday noon | calendar_create (or clarify) — not Reminders |

---

## 4. Siri-style UI — plan (pending your image)

### 4.1 Experience target

Like **“Hey Siri”** on iPhone:
- Say **“Omniboard”** (wake word) → compact UI appears (not full app window first).
- **Small orb** anchored **bottom-right** of the screen (above dock).
- Stays visible while listening / thinking; dismisses after idle timeout or tap outside.
- Menu bar app remains the **resident** anchor (Track A).

### 4.2 States

| State | UI | Tray icon |
|-------|-----|-----------|
| Idle (listening for wake word) | No overlay (or subtle dot) | idle |
| Summoned | Orb + live caption strip | listening |
| Processing | Orb pulse + “…” | busy |
| Reply | Short text bubble + optional TTS | idle |
| Dismissed | Hidden | idle |

**Persistence:** Overlay is **not** forever — default **auto-dismiss 8–12s** after last activity; user setting “keep open until I dismiss.”

### 4.3 Technical approach (Electron)

| Piece | Approach |
|-------|----------|
| **Overlay window** | New `BrowserWindow`: frameless, transparent, always-on-top, `visibleOnAllWorkspaces`, bottom-right bounds |
| **Wake word** | Track A6: Porcupine / openWakeWord “Omniboard” in main process → `showOverlay()` |
| **Orb component** | Reuse `JarvisOrb` styling at **~64–80px** (not 140px conversation orb) |
| **Main window** | Optional: full chat still opens from tray / “expand” on overlay |
| **Homepage** | After image: decide if orb **replaces** center orb on home or only overlay |

Files likely touched:
- `apps/desktop/electron/main.ts` — overlay window, wake word hook
- `apps/desktop/src/components/OverlayOrb.tsx` (new)
- `apps/desktop/src/hooks/useWakeWord.ts` (new)
- Global shortcut remains backup summon

### 4.4 Privacy / macOS

- Wake word **opt-in** toggle in Settings.
- Mic indicator when listening.
- Overlay does not capture screen content (only mic for STT after wake).

### 4.5 Phased delivery (UI)

| Phase | Deliverable |
|-------|-------------|
| **U0** | User provides reference image → lock layout tokens (size, margin, blur, animation) |
| **U1** | Overlay window + bottom-right orb; global shortcut / tray click opens it |
| **U2** | Wire overlay to existing `useOrbVoice` pipeline |
| **U3** | Wake word “Omniboard” → overlay (keyword spotting) |
| **U4** | Tray icon states + “meeting in 10 min” style nudges (later) |

**U0 locked:** Reference screenshot 2026-05-15 — captions **left**, orb **bottom-right**, **tap orb** to speak. See [`MASTER_PLAN.md`](./MASTER_PLAN.md) §3 and §8b. **Build order:** brains (P1) first, then overlay.

---

## 5. Recommended build order

```text
NOW (wait)
  └─ User shares Siri/orb UI image → finalize U0 spec

WAVE 1 — Universal multi-task (R1 + C0)
  ├─ comprehension.py → TaskGraph (all intents)
  ├─ TaskExecutor: parallel + sequential waves
  ├─ Aggregator without final Ollama when possible
  ├─ reminders_add due date/time; golden tests (50 phrases)
  └─ Read REASONING_ARCHITECTURE.md fixes (tool loop context)

WAVE 2 — Specialist executors (R2 + C1)
  ├─ AutomationRoleExecutor replaces stub
  ├─ Router: intent → role
  └─ Debug trace: task id, role, tool, ok

WAVE 3 — Speed + UX (C3 + R4)
  ├─ Per-task streaming status on orb
  ├─ SKIP_LLM_AGGREGATOR for tool-only graphs
  └─ Fuzzy + time (C2)

WAVE 4 — Siri overlay (U1–U2, after image)

WAVE 5 — Wake word + planner fallback (U3, C4–C5)
```

---

## 6. What we need from you next

1. **Reference image** for homepage / overlay orb (layout, size, colors).
2. Confirm default: **Reminders** for “remind me / buy milk at 3:50” (this plan assumes yes).
3. After image: prioritize **Wave 1** (compound actions) vs **Wave 3** (overlay shell) first.

---

## 7. Success criteria

- [ ] One utterance can open Safari **and** create a timed reminder without opening Reminders.app manually.
- [ ] Assistant never claims a reminder was added unless `reminders_add` returns `"ok": true`.
- [ ] Typos on app name and time still map to the closest valid action or one clear question.
- [ ] Saying “Omniboard” shows bottom-right orb; dismisses cleanly; tray reflects listening/busy.
