# Omniboard reasoning — full architecture deep dive

This document explains **exactly** how the system reasons today, where it breaks on multi-task requests, how that compares to systems like **Cursor**, and what we will rework.

Companion plans: [`COMPREHENSION_AND_SIRI_UI_PLAN.md`](./COMPREHENSION_AND_SIRI_UI_PLAN.md), [`REASONING.md`](./REASONING.md).

---

## 1. End-to-end flow (one user message)

```text
Desktop: ConversationalPanel / voice orb
    → useConversationChat.sendMessage(text)
    → POST /conversations/{id}/send  (stream=true)

API: conversations router
    → load SQLite thread history (raw roles, no system prompt)
    → OrchestratorAgent.stream_chat(messages, model)

Orchestrator (decision tree — sequential, single exit)
    │
    ├─① EventBus.publish(CHAT_REQUESTED)
    │     └─ fan-out to specialists (async, fire-and-forget, mostly no-ops today)
    │
    ├─② Fast path?  try_fast_macos_reply(raw_user)
    │     └─ if match → yield one string → CHAT_COMPLETED → RETURN (stops everything)
    │
    ├─③ ReasoningTurnEngine.prepare(messages)   [only if fast path missed]
    │     └─ system prompt + intent hints + Chroma memory on last user turn
    │
    ├─④ Branch: _use_tool_loop(messages)?
    │     ├─ yes → AgentToolLoop.stream_with_tools(messages)   ← uses RAW messages, not augmented
    │     └─ no  → ChatAgent.stream(augmented) → Ollama only
    │
    └─⑤ EventBus.publish(CHAT_COMPLETED)
```

**Critical detail:** Step ④ tool loop receives **un-augmented** `messages`. Memory and intent hints from step ③ are **not** passed into Ollama tool rounds unless we fix that wiring.

---

## 2. Layer-by-layer logic

### 2.1 `ReasoningTurnEngine` (`app/agents/reasoning/turn_engine.py`)

| Step | Condition | Effect |
|------|-----------|--------|
| Disabled | `OMNIBOARD_REASONING_ENABLED=false` | Pass-through history unchanged |
| First turn | No `OMNIBOARD_REASONING_V1` system message | Insert `build_system_prompt()` = soul + identity + orchestrator markdown |
| Trivial user | `is_trivial_message()` and not action | Replace system with `FAST_SYSTEM` (short replies); **skip memory** |
| Action user | `is_action_request()` | **Skip memory injection** (avoid polluting tool turns) |
| Normal user | else | `inject_into_last_user` (Chroma) + `format_intent_block` on last user message |

**Intent hints** (`intent_router.py`): rule-based tags only — `direct`, `memory`, `automation`, `research`. Multiple hints can attach, but there is **no execution plan** and **no per-segment routing**.

**Memory** (`memory_context.py`): top-k Chroma snippets prefixed on the user message as `[Retrieved memory …]`. Optional TokenJuice compaction.

### 2.2 Fast path (`app/agents/tools/fast_actions.py`)

| Function | Match rule | Action |
|----------|------------|--------|
| `try_fast_launch_reply` | Entire string matches `^open <App>$` | `execute_tool(launch_app)` |
| `try_calendar_query_reply` | Calendar regex on full string | `calendar_list_events` |
| `try_fast_macos_reply` | First matching sub-handler | **Returns after first hit** |

**Multi-task gap:** No segmentation. `"open Safari and add reminder …"` matches neither full-string pattern → falls through to slow path.

### 2.3 Trivial vs action (`fast_path.py`)

```python
is_action_request  → regex: open/launch/calendar/reminder/contact/…
is_trivial_message → short greetings OR len≤12 — BUT false if action regex hits
```

Compound messages are **always action** → tool loop enabled → **never trivial fast chat**.

### 2.4 `AgentToolLoop` (`app/agents/tools/agent_loop.py`)

| Phase | Behavior |
|-------|----------|
| Pre-check | `try_fast_macos_reply` again (duplicate of orchestrator) |
| Regex launch | Full-string `^open App$` only → one `launch_app` |
| Ollama rounds | Up to `MAX_TOOL_ITERATIONS=3`; each round may call multiple tools in one assistant message |
| Canned reply | If **all** steps are `launch_app` only → deterministic text, skip final LLM stream |
| Final stream | Extra system line: “Reply using ONLY tool results…” |

**Multi-task gaps:**
- Max 3 iterations is arbitrary; compound tasks often need N tools.
- No DAG / ordering contract (“do A on Safari, then B on Reminders”).
- LLM may stop after first tool or hallucinate cross-app context.
- Only launch-only turns get canned replies; mixed tool turns still need slow Ollama stream.

### 2.5 Tool executor (`app/agents/tools/executor.py`)

Single synchronous dispatcher → macOS services / automation. **No parallelism.** One tool call at a time per loop iteration.

### 2.6 “Specialists” / sub-agents (today)

Registered in `OrchestratorAgent.__init__`:

| Agent | Role today | Actually executes work? |
|-------|------------|-------------------------|
| `MemoryRoleAgent` | Wraps `MemoryAgent` | **No** on chat — recall happens in `ReasoningTurnEngine` |
| `AutomationRoleAgent` | Wraps `AutomationAgent` | **No** — `AutomationAgent.on_event` is empty |
| `WorkflowStubAgent` | Stub | No |
| `ResearchStubAgent` | Stub | No |
| `FileIntelligenceStubAgent` | Stub | No |
| `SystemContextStubAgent` | Stub | No |

They subscribe to `CHAT_REQUESTED`, `CHAT_COMPLETED`, etc., and **log only**. This is **not** Cursor-style subagent execution — it is a **placeholder roster** for future fan-out.

**Cursor (for comparison):** Parent agent spawns **child agents** with isolated prompts, tools, and context windows; children run **in parallel** for exploration and return summaries. Omniboard does not yet have a `TaskRouter` that assigns work to these roles.

### 2.7 Chat without tools

When `_use_tool_loop` is false (tools disabled or trivial without action — rare), `ChatAgent` streams **augmented** messages with full memory + system prompt. Pure conversation path.

### 2.8 Persistence

After stream completes, conversation service saves assistant text and mirrors to Chroma. Reasoning does not write a structured “task graph” or per-step audit trail yet.

---

## 3. Decision diagram (current)

```mermaid
flowchart TD
  U[User message] --> F{try_fast_macos_reply}
  F -->|hit| R1[Single reply + exit]
  F -->|miss| P[ReasoningTurnEngine.prepare]
  P --> T{_use_tool_loop?}
  T -->|no| C[ChatAgent + Ollama]
  T -->|yes| L[AgentToolLoop]
  L --> F2{fast again}
  F2 -->|hit| R1
  F2 -->|miss| RL{regex ^open App$?}
  RL -->|yes| LA[launch_app x1]
  RL -->|no| OL[Ollama tool rounds max 3]
  LA --> CR{canned launch only?}
  OL --> CR
  CR -->|yes| R2[Deterministic reply]
  CR -->|no| OS[Ollama stream final answer]
```

There is **no node** for “split into tasks” or “dispatch to specialists.”

---

## 4. Why multi-task fails (universal, not Safari-only)

Any utterance of the form **“do X on/in &lt;app A&gt; and do Y on/in &lt;app B&gt;”** hits the same walls:

| Pattern | Example | Failure mode |
|---------|---------|--------------|
| Compound launch | open Safari and Maps | Fast path misses; LLM may launch one |
| Cross-domain | open Mail and list calendar tomorrow | Memory skipped; one tool chosen |
| Sequential | open Notes then create reminder | “then” not a segment boundary today |
| Scoped action | in Safari search for X | No browser automation tool — model confabulates |
| Typo + compound | open safri and reminde milk at 350 | No fuzzy segmenter |
| Read + write | what's on calendar and remind me tonight | Two intents; one iteration budget |

The fix is **not** more Safari-specific regex — it is a **Task Graph + Router** above tools.

---

## 5. How other systems solve this (research summary)

| System | Planning | Execution | Multi-step | Local / speed |
|--------|----------|-----------|------------|---------------|
| **Cursor agents** | Parent decomposes; subagents get focused prompts | Parallel subagents; tool-restricted children | Strong for codebase | Cloud; latency hidden via UX |
| **OpenAI Agents SDK** | Handoffs between agents; shared session | Each agent has tools | Handoff chain | API latency |
| **LangGraph** | Explicit graph state machine | Nodes = functions/LLM; edges = conditions | First-class multi-node | You control parallelism |
| **AutoGPT / BabyAGI** | LLM planner loop | Tool queue | Fragile; many steps | Slow; abandoned patterns |
| **Semantic Kernel** | Planners (Handlebars / function calling) | Plugin pipeline | Sequential plans | Enterprise focus |
| **Apple Siri / Shortcuts** | On-device NL → intent + slots | OS dispatches to apps | Multi-intent limited | Fast; opaque |
| **Rabbit / Humane** | Cloud LLM → action API | Single action bias | Weak multi-task | Latency |
| **OpenHands / Devin** | Planner + executor roles | Sandboxed env | Strong for code | Heavy |
| **Ollama tool calling** | Model decides per turn | 1–N tools per message | Needs outer loop + discipline | Local; you have this |

**Takeaways for Omniboard:**
1. **Don't** rely on the LLM alone to decompose — add a **deterministic comprehension** stage for common patterns (Siri lesson).
2. **Do** adopt Cursor's **role isolation**: automation specialist only runs `launch_app` / macOS tools; memory specialist only recalls; research only when classified.
3. **Do** use LangGraph-style **explicit state**: `TaskGraph` with statuses `pending → running → done | failed`.
4. **Parallelize** independent tasks (`open Safari` + `calendar_list_events`) with `asyncio.gather`.
5. **Two-speed path**: rules for 80% actions (fast), small planner model only for ambiguous rest.

---

## 6. Target architecture (rework)

### 6.1 New components

```text
app/agents/reasoning/
  comprehension.py      # segment, normalize, classify, slot-fill
  task_graph.py         # Task, TaskGraph, dependencies
  task_router.py        # intent → specialist role
  task_executor.py      # run graph (parallel + sequential)
  aggregator.py         # merge results → user reply

app/agents/specialists/   # move from stubs
  automation_executor.py  # launch + macOS tools
  memory_executor.py      # recall-only queries
  research_executor.py    # Ollama long-form (future)
```

### 6.2 Task graph (universal)

```python
@dataclass
class Task:
    id: str
    segment_text: str
    intent: str           # launch_app | reminder_create | calendar_read | …
    tool: str
    arguments: dict
    role: str             # role_automation | role_memory | …
    depends_on: list[str] # empty → can run in parallel wave
    confidence: float
```

**Example:** “Open Safari and add a reminder to buy milk at 3:50”

```text
Task-1: launch_app(Safari)     role=automation  deps=[]
Task-2: reminders_add(milk…)   role=automation  deps=[]
→ Wave 1: run Task-1 and Task-2 in parallel (independent)
```

**Example:** “Open Notes then add a note called groceries”

```text
Task-1: launch_app(Notes)    deps=[]
Task-2: notes_create(…)        deps=[Task-1]   # sequential wave 2
```

### 6.3 Specialist execution (Cursor-like)

| Role | Intents | Tools | When invoked |
|------|---------|-------|--------------|
| `role_automation` | launch, maps, reminders, calendar R/W, contacts | macOS executor | Default for “do” verbs |
| `role_memory` | recall, remember, what did we | Chroma read / write | Memory phrasing only |
| `role_research` | analyze, compare, draft | Ollama stream | No macOS tools |
| `role_chat` | Q&A, greetings | Ollama only | No tools |

**Router** picks role per **task**, not per message. One message → many tasks → many roles → **one aggregated reply**.

Specialists are **executors**, not passive `on_event` stubs.

### 6.4 Orchestrator (new decision order)

```text
1. Comprehension → TaskGraph
2. If graph.confidence high and all tasks tool-backed → TaskExecutor (no Ollama) → Aggregator
3. Else if graph partially known → execute known tasks + ask one clarification for rest
4. Else → AgentToolLoop with graph injected as system plan (fallback)
5. Never return after first subtask
```

### 6.5 Speed optimizations

| Optimization | Impact |
|--------------|--------|
| Deterministic multi-tool executor | Removes 1–3 Ollama round-trips (~5–45s local) |
| `asyncio.gather` for independent tasks | Wall-clock = slowest tool, not sum |
| Skip Chroma on action graphs | Already partial; extend to full graph |
| Stream per-task status to UI | Feels faster (“Opening Safari…”, “Adding reminder…”) |
| Tool result aggregator without final LLM | Like canned launch, extended to all tools |
| Optional `tiny` model for ambiguous slot-fill only | Keep main model for chat |
| Fix: pass augmented context into tool loop when needed | Better first-shot tool choice |

### 6.6 Honesty contract (unchanged, enforced harder)

- Aggregator reads only `{"ok": true/false}` from each tool JSON.
- Never attribute action to wrong app (“in Safari” vs Reminders).
- Per-task failure lines in reply.

---

## 7. Phased rework roadmap

| Phase | Deliverable | User-visible win |
|-------|-------------|------------------|
| **R0** | Document + wire tool loop to optional memory | Fewer confused tool turns |
| **R1** | `comprehension` + `task_graph` + sequential/parallel executor | All compound macOS commands |
| **R2** | Specialist executors replace stubs | Cursor-like separation of concerns |
| **R3** | Fuzzy normalize + due times on all write tools | Typos, “350pm” |
| **R4** | UI task strip (orb overlay) showing subtasks | Feels fast and transparent |
| **R5** | LLM planner fallback + learning from corrections | Long messy speech |

---

## 8. Config flags (proposed)

```bash
OMNIBOARD_COMPREHENSION_ENABLED=true
OMNIBOARD_TASK_EXECUTOR_ENABLED=true      # deterministic multi-task
OMNIBOARD_TASK_PARALLEL=true              # gather independent tasks
OMNIBOARD_SKIP_LLM_AGGREGATOR=true        # template replies from tool JSON
OMNIBOARD_AGENT_TOOLS_ENABLED=true        # existing
OMNIBOARD_REASONING_ENABLED=true          # existing
```

---

## 9. Success metrics

- **Compound accuracy:** ≥95% on golden set of 50 multi-intent phrases (all domains).
- **Latency p50:** &lt;2s for 2-tool deterministic path (no Ollama).
- **Zero false success:** No “added reminder” without `reminders_add.ok`.
- **Specialist utilization:** Each task appears in debug trace with `role=` field.

---

## 10. Immediate code fixes (when implementation starts)

1. `orchestrator.stream_chat`: run comprehension before fast path; fast path operates per **task**, not whole string.
2. `try_fast_macos_reply`: deprecate in favor of `try_fast_task_graph`.
3. `agent_loop`: accept `TaskGraph` injection; increase iteration cap to `len(tasks)` bounded.
4. Implement `AutomationRoleExecutor.run(task) -> ToolResult`.
5. Add golden tests: `tests/test_comprehension_multitask.py`.
