# OpenHuman integration (Omniboard)

Omniboard vendors the full [OpenHuman](https://github.com/tinyhumansai/openhuman) source tree and bridges to its Rust core where useful.

## License notice

OpenHuman is **GNU GPL-3.0**. The snapshot lives under `vendor/openhuman/` with upstream `LICENSE` intact. If you distribute a combined product that links or embeds GPL code, comply with GPL obligations (source offer, license notice). Omniboard’s Python/Electron layers remain separate; the bridge talks to `openhuman-core` over HTTP JSON-RPC.

## What was copied

| Layer | Location |
|-------|----------|
| **Full upstream source** | `vendor/openhuman/` (~Rust core, Tauri app, docs, scripts) |
| **Refresh script** | `scripts/vendor-openhuman.sh` |
| **Run core sidecar** | `scripts/openhuman-core-serve.sh` |
| **Omniboard bridge API** | `services/api/app/routers/openhuman_bridge.py` |
| **JSON-RPC client** | `services/api/app/integrations/openhuman/client.py` |
| **Token compaction (subset)** | `services/api/app/integrations/openhuman/tokenjuice.py` |
| **Memory chunking (subset)** | `services/api/app/integrations/openhuman/memory_chunk.py` |

## Architecture

```
Electron (Omniboard)  →  FastAPI :8765  →  optional JSON-RPC  →  openhuman-core :7788/rpc
                              │
                              ├─ Ollama (default LLM)
                              ├─ Chroma + SQLite (Omniboard memory)
                              └─ /integrations/openhuman/* (bridge)
```

OpenHuman’s **authoritative** logic (Memory Tree, 118+ integrations, model routing, native tools) stays in Rust. Omniboard can:

1. **Proxy** any RPC method via `POST /integrations/openhuman/rpc`.
2. **Use Python ports** of compaction/chunking without building Rust.
3. **Compact memory snippets** in the orchestrator when `OMNIBOARD_OPENHUMAN_COMPACT_CONTEXT=true`.

## Quick start

### 1. Refresh vendor tree (optional)

```bash
bash /Users/j.pebalemaurice/Omniboard/scripts/vendor-openhuman.sh
```

### 2. Enable bridge in `.env`

```bash
OMNIBOARD_OPENHUMAN_ENABLED=true
OMNIBOARD_OPENHUMAN_RPC_URL=http://127.0.0.1:7788
OMNIBOARD_OPENHUMAN_COMPACT_CONTEXT=true
```

### 3. Build and run OpenHuman core (separate terminal)

Requires Rust toolchain per `vendor/openhuman/CONTRIBUTING.md`:

```bash
bash /Users/j.pebalemaurice/Omniboard/scripts/openhuman-core-serve.sh
```

### 4. Check Omniboard API

```bash
curl -s http://127.0.0.1:8765/integrations/openhuman/status | python3 -m json.tool
```

### 5. Example RPC proxy

```bash
curl -s http://127.0.0.1:8765/integrations/openhuman/rpc \
  -H 'Content-Type: application/json' \
  -d '{"method":"core.ping","params":{}}'
```

## Omniboard-only endpoints (no Rust required)

| Endpoint | Purpose |
|----------|---------|
| `POST /integrations/openhuman/compact` | Shrink HTML/noisy text before LLM |
| `POST /integrations/openhuman/chunk` | Split markdown into Memory-Tree-sized chunks |

## What is not ported yet

These remain in `vendor/openhuman` only until explicitly bridged:

- OAuth integrations + 20-minute auto-fetch
- Full Memory Tree SQLite + Obsidian wiki sync
- Model routing / subscription backend
- Mascot, Meet agent, screen intelligence
- 118+ Composio tools

Roadmap: call `memory.*` / `agent_chat` RPC methods from conversation send when sidecar is up.

## Upstream references

- Repo: https://github.com/tinyhumansai/openhuman
- Architecture: `vendor/openhuman/gitbooks/developing/architecture/`
- Core RPC default: `http://127.0.0.1:7788/rpc` (`OPENHUMAN_CORE_PORT`)
