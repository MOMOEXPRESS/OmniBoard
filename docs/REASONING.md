# Omniboard reasoning (adapted from OpenHuman)

**Full architecture deep dive (current logic, gaps, Cursor comparison, rework plan):** [`REASONING_ARCHITECTURE.md`](./REASONING_ARCHITECTURE.md)

**Multi-task comprehension + specialist dispatch + Siri UI:** [`COMPREHENSION_AND_SIRI_UI_PLAN.md`](./COMPREHENSION_AND_SIRI_UI_PLAN.md)

**Master plan (goals, optimizations, UI vision, all workstreams):** [`MASTER_PLAN.md`](./MASTER_PLAN.md)

Omniboard does not run OpenHuman’s Rust agent loop in-process. Instead we ported **how it thinks and talks to humans** into the Python orchestrator.

## What we adapted

| OpenHuman concept | Omniboard implementation |
|-------------------|---------------------------|
| **SOUL / IDENTITY** personality | `services/api/app/agents/prompts/soul.md`, `identity.md` |
| **Orchestrator** direct-first decision tree | `prompts/orchestrator.md` + `reasoning/intent_router.py` |
| **System prompt once per thread** (KV-cache pattern) | `reasoning/turn_engine.py` + `prompt_builder.py` |
| **Memory on user message** (not rebuilding system) | `reasoning/memory_context.py` |
| **Token compaction** before LLM | `integrations/openhuman/tokenjuice.py` (optional) |
| **Tool loop** (launch apps, etc.) | `app/agents/tools/` — Ollama tools + `OMNIBOARD_AGENT_TOOLS_ENABLED` (default on) |

## Flow per message

```text
User sends in Conversation panel
  → SQLite history loaded
  → P1 Comprehension (if OMNIBOARD_COMPREHENSION_ENABLED): segment → TaskGraph → run all tools → template reply → DONE
  → Else fast path (single open / calendar phrase)
  → ReasoningTurnEngine.prepare()
  → Tool loop or chat stream
  → Assistant message saved + mirrored to Chroma
```

See [`REASONING_ARCHITECTURE.md`](./REASONING_ARCHITECTURE.md) and [`MASTER_PLAN.md`](./MASTER_PLAN.md).

## Configure

```bash
# .env
OMNIBOARD_REASONING_ENABLED=true          # default on
OMNIBOARD_AGENT_TOOLS_ENABLED=true       # tool loop for launch_app etc.
OMNIBOARD_COMPREHENSION_ENABLED=true     # P1 multi-task (default on)
OMNIBOARD_COMPREHENSION_MIN_CONFIDENCE=0.8
OMNIBOARD_AUTOMATION_ALLOWED_APPS=Safari,Calculator,Notes
OMNIBOARD_OPENHUMAN_COMPACT_CONTEXT=true   # shrink memory block
```

Set `OMNIBOARD_REASONING_ENABLED=false` to fall back to the legacy “memory in system message” behavior.

## Customize behavior

Edit the markdown under `services/api/app/agents/prompts/` — no Rust rebuild required. Restart the API after changes.

For full OpenHuman capabilities (integrations, memory tree, tool loop), build the vendored core: see `docs/OPENHUMAN_INTEGRATION.md`.

## Upstream references

- Orchestrator prompt: `vendor/openhuman/src/openhuman/agent/agents/orchestrator/prompt.md`
- Turn loop: `vendor/openhuman/src/openhuman/agent/harness/session/turn.rs`
- Memory loader: `vendor/openhuman/src/openhuman/agent/memory_loader.rs`
