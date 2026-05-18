# Porcupine wake word (Omniboard)

On-device wake word runs in the **Electron main process** using [Picovoice Porcupine](https://picovoice.ai/docs/porcupine/) and PvRecorder. The renderer falls back to Web Speech / Whisper when no access key is configured.

## Setup

1. Create a free account at [Picovoice Console](https://console.picovoice.ai/) and copy your **AccessKey**.
2. Add to repo `.env`:

```bash
OMNIBOARD_WAKE_WORD_ENABLED=true
OMNIBOARD_WAKE_ENGINE=auto
OMNIBOARD_PORCUPINE_ACCESS_KEY=your_access_key_here
```

3. Restart `npm run dev` (Electron main reloads `.env` via `electron/loadEnv.ts`).

## Keywords

### Built-in (no extra files)

Set one of Picovoice’s built-in names:

```bash
OMNIBOARD_PORCUPINE_KEYWORD=jarvis
```

Supported names include: `alexa`, `computer`, `jarvis`, `porcupine`, `hey siri`, `terminator`, etc. (see `/voice/wake-config` → `porcupine_builtin_keywords`).

**Note:** `"wake up"` is not a built-in keyword. With `OMNIBOARD_WAKE_WORD_PHRASE=wake up` and Porcupine enabled, Omniboard maps that phrase to **jarvis** until you add a custom model.

### Custom phrase (e.g. “wake up”)

1. In Picovoice Console, train or download a `.ppn` for your platform (`mac` / `linux` / `windows`).
2. Point Omniboard at the file:

```bash
OMNIBOARD_PORCUPINE_KEYWORD_PATH=/absolute/path/to/wake_up_mac.ppn
```

## Tuning

| Variable | Default | Purpose |
|----------|---------|---------|
| `OMNIBOARD_PORCUPINE_SENSITIVITY` | `0.55` | Higher = fewer misses, more false alarms |
| `OMNIBOARD_WAKE_ENGINE` | `auto` | `legacy` forces Web Speech / Whisper only |

## Behavior

- Detection → `omniboard:porcupine-wake` IPC → starts a **conversation session** (same as saying the legacy wake phrase).
- While a conversation is active or the orb is listening, the renderer calls `porcupine:pause` so the wake mic does not compete with the orb mic.
- Overlay HUD does not use Porcupine; wake runs in the full app only.

## Privacy

Audio for wake word is processed locally by Porcupine; no cloud STT is used for wake detection.
