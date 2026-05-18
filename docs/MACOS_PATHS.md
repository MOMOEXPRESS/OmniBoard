# macOS — where Omniboard files live

Project root (canonical): **`/Users/j.pebalemaurice/Omniboard`**

## Layout

| What | Path |
|------|------|
| Repo root / `package.json` | `/Users/j.pebalemaurice/Omniboard/package.json` |
| Electron + React UI | `/Users/j.pebalemaurice/Omniboard/apps/desktop/` |
| FastAPI backend | `/Users/j.pebalemaurice/Omniboard/services/api/` |
| Env config | `/Users/j.pebalemaurice/Omniboard/.env` (from `.env.example`) |
| Bootstrap script | `/Users/j.pebalemaurice/Omniboard/scripts/bootstrap.sh` |

## Runtime data (created on first API start)

Relative to **`/Users/j.pebalemaurice/Omniboard/services/api/`** unless `.env` uses absolute paths:

| Data | Typical path |
|------|----------------|
| SQLite (settings + **conversations**) | `/Users/j.pebalemaurice/Omniboard/services/api/data/omniboard.db` |
| Chroma vectors | `/Users/j.pebalemaurice/Omniboard/services/api/data/chroma/` |
| Voice uploads (temp) | `/Users/j.pebalemaurice/Omniboard/services/api/data/uploads/` |
| Files sandbox | `/Users/j.pebalemaurice/Omniboard/services/api/data/files_workspace/` |

## Electron build artifacts

| Artifact | Path |
|----------|------|
| Bundled main/preload | `/Users/j.pebalemaurice/Omniboard/apps/desktop/dist-electron/` |
| Vite production build | `/Users/j.pebalemaurice/Omniboard/apps/desktop/dist/` |
| `node_modules` | `/Users/j.pebalemaurice/Omniboard/node_modules`, `/Users/j.pebalemaurice/Omniboard/apps/desktop/node_modules` |

## Electron user data (runtime state, not in repo)

Menu bar / login-item state JSON:

```text
~/Library/Application Support/omniboard-desktop/data/runtime-state.json
```

(Exact folder name follows the Electron `productName` in `apps/desktop/package.json`.)

## macOS terminal commands (beginner-friendly)

**Show project tree (top levels):**

```bash
ls -la /Users/j.pebalemaurice/Omniboard
ls -la /Users/j.pebalemaurice/Omniboard/apps/desktop
ls -la /Users/j.pebalemaurice/Omniboard/services/api
```

**Find key files:**

```bash
find /Users/j.pebalemaurice/Omniboard -maxdepth 4 -name 'package.json' 2>/dev/null
find /Users/j.pebalemaurice/Omniboard/services/api/data -type f 2>/dev/null | head -20
```

**Check services on default ports:**

```bash
lsof -nP -iTCP:8765 -sTCP:LISTEN    # FastAPI
lsof -nP -iTCP:5173 -sTCP:LISTEN    # Vite (dev)
lsof -nP -iTCP:11434 -sTCP:LISTEN   # Ollama
```

**API health:**

```bash
curl -s http://127.0.0.1:8765/health
curl -s http://127.0.0.1:8765/diagnostics | head -c 500
```

**List conversation threads (after new API routes):**

```bash
curl -s http://127.0.0.1:8765/conversations
```

**Python venv (API):**

```bash
ls -la /Users/j.pebalemaurice/Omniboard/services/api/venv/bin/python
```

**Run dev stack from repo root:**

```bash
cd /Users/j.pebalemaurice/Omniboard
export VITE_API_URL=http://127.0.0.1:8765
npm run dev
```
