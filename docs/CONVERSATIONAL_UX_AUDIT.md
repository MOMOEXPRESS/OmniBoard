# Conversational UX audit (Omniboard Core)

This audit maps **current gaps** → **what we built in this pass** → **what remains** for a ChatGPT / Siri-class experience.

## Before (prototype feel)

| Flow step | Previous behavior | Pain |
|-----------|-------------------|------|
| Speak | Push-to-talk in separate **Voice** card; transcript in a box below buttons | Disconnected from “conversation” |
| Edit | No shared composer; no edit-before-send | Fragmented |
| Send | **ChatWindow** only on “Text composer” leaf; **IPC forced `stream: false`** | Static, slow-feeling replies |
| Persist | No SQLite threads; Chroma only via separate memory routes | No thread continuity |
| Hear reply | None | Not conversational |
| Summon | Tray + shortcut exist (`apps/desktop/electron/main.ts`) | Good base |

## After this pass (incremental)

| Capability | Implementation |
|------------|----------------|
| **Threads** | `conversations` + `conversation_messages` tables — `services/api/app/models/conversation_models.py`, router `services/api/app/routers/conversations.py` |
| **Stream replies** | `POST /conversations/{id}/send` with `stream: true` → renderer `fetch` + `ReadableStream` in `apps/desktop/src/hooks/useConversationChat.ts` |
| **Unified panel** | `apps/desktop/src/components/ConversationalPanel.tsx` — thread list, messages, composer, voice |
| **Live transcript in input** | `apps/desktop/src/hooks/useComposerVoice.ts` — PTT + live slices update composer textarea |
| **TTS (macOS)** | `POST /voice/speak` — `services/api/app/voice/tts.py` (`say` + `afconvert`); playback via `apps/desktop/electron/preload.ts` `voice.speak` |
| **Memory on send** | `conversation_service.append_message` mirrors user/assistant text to Chroma |

## Still deferred (honest)

- **Always-on wake word** — needs licensed on-device KWS + consent UX (`docs/PHASE2_ROADMAP.md` Deferred).
- **Piper / Kokoro TTS** — modular slot exists; macOS uses `say` today.
- **Cursor-class tool use** — allow-listed automation only; no repo-wide agent loop.
- **Summon animation** — shortcut exists; overlay animation not yet added.
- **Cancel mid-stream on server** — client abort stops UI; Ollama request may still run until timeout.

## Desired flow (target)

```
User speaks → live text in composer → user edits → Send
  → user message in thread → streamed assistant tokens → optional TTS
  → SQLite + Chroma persistence
```

## Priority order (your roadmap)

1. **UI/UX shell** — board + orb (done earlier); conversational panel (this pass).
2. **Streaming** — wired (this pass).
3. **Memory/teaching** — Chroma mirror + threads; add explicit “teach” UI next.
4. **Computer access** — permission prompts + tool registry (future).
5. **Always listening** — wake SDK + policy (future).
