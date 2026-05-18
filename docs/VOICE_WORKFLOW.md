# Voice workflow map

Single reference for orb states, status copy, and known transitions.

## Sessions

| Mode | Start | End | Mic between turns |
|------|--------|-----|-------------------|
| Idle | Tap orb or wake word | — | Off |
| Conversation | First tap / wake | Second tap / goodbye phrase | Auto re-listen after each turn |

## UI phases (`resolveVoiceStatus`)

| Phase | When | Status line (never contradicts) |
|-------|------|----------------------------------|
| `idle` | No session | Tap orb to start… / wake phrase |
| `listening` | `orbListening` | Hearing you… / Listening — speak… |
| `transcribing` | `voice.phase === processing` + transcribe hint | Transcribing… |
| `answering` | Chat streaming | Answering… — tap orb to interrupt |
| `ready_next` | Session on, not listening, not streaming | Ready for your next question — just speak |
| `error` | `micFault` or `voice.phase === error` | Mic issue — tap orb to retry |

**Never show** “tap orb to speak” while `conversationSession` is true and the mic is listening or the session is waiting for speech (`ready_next`).

## Orb visual phases

| Visual | Maps from |
|--------|-----------|
| `idle` | Not in session |
| `live` | Session active, waiting for next utterance |
| `listening` | Mic open; brief green ack via `voiceAck` on first RMS |
| `transcribing` | Whisper / finalize |
| `processing` | LLM streaming / TTS |
| `error` | Mic fault, timeout, send failure |

## Turn pipeline

1. VAD / Web Speech → finalize utterance  
2. `runVoiceTurn` → stream answer + speak  
3. Archive to memory → clear transcript UI  
4. `autoListenAgain` → `refreshMicStream` (session) → `beginListenSession`

## Overlay vs full app

- Overlay window hides when the main window is summoned (`dismissOverlayForMainApp`).
- Each window runs its own React tree; only one should be visible for mic use at a time.
- Both use `useVoiceSession` for the same behavior when active.

## Piper TTS

Set in `.env`:

```bash
OMNIBOARD_TTS_BACKEND=piper
OMNIBOARD_PIPER_BIN=/path/to/piper
OMNIBOARD_PIPER_MODEL=/path/to/en_US-lessac-medium.onnx
```

`auto` prefers Piper when binary + model exist; otherwise macOS `say`.
