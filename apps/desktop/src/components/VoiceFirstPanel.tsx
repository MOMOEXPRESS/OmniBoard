import { useCallback, useEffect, useMemo, useRef } from "react";

import { ConversationTranscript } from "./ConversationTranscript";
import { useVoiceLeader } from "../hooks/useVoiceLeader";
import { useVoiceSession } from "../hooks/useVoiceSession";
import { useTypewriter } from "../hooks/useTypewriter";
import { useWakeWord } from "../hooks/useWakeWord";
import { useLiveClock } from "../hooks/useLiveClock";
import { useActionCards } from "../hooks/useActionCards";
import { useEventStream } from "../hooks/useEventStream";
import { HomeGlanceStrip } from "./HomeGlanceStrip";
import { JarvisOrb } from "./JarvisOrb";
import { WaveformBar } from "./WaveformBar";
import { VoiceDebugPanel } from "./VoiceDebugPanel";
import { ORB_SIZE_HERO } from "../lib/orbSizing";
import { wakePhraseFromEnv } from "../lib/wakePhrases";

export function VoiceFirstPanel() {
  const clock = useLiveClock();
  const { isLeader: voiceLeader } = useVoiceLeader();
  const session = useVoiceSession(voiceLeader);
  const { liveStatus } = useEventStream(voiceLeader);
  const { cards: actionCards, clearCards } = useActionCards(true);
  const wakePhrase = wakePhraseFromEnv();
  const wakeRef = useRef<ReturnType<typeof useWakeWord> | null>(null);

  const onWake = useCallback(
    async (opts?: { command?: string }) => {
      wakeRef.current?.pause();
      if (!session.conversationSession) {
        clearCards();
        await session.startConversation();
      }
      const command = opts?.command?.trim();
      if (command) {
        await session.runVoiceTurn(command);
        return;
      }
      await session.voice.startListeningFromWake();
    },
    [session],
  );

  const wake = useWakeWord(onWake);
  wakeRef.current = wake;

  useEffect(() => {
    if (session.conversationSession) {
      wakeRef.current?.pause();
      return;
    }
    wakeRef.current?.resume();
  }, [session.conversationSession]);

  useEffect(() => {
    if (typeof window.api?.voice?.onActivate !== "function") return;
    return window.api.voice.onActivate(() => {
      void session.handleOrbActivate();
    });
  }, [session.handleOrbActivate]);

  const assistantTyped = useTypewriter(
    session.displayAssistant,
    session.turnActive && (session.chat.streaming || Boolean(session.displayAssistant)),
  );

  const typewriterDone =
    session.turnActive &&
    !session.chat.streaming &&
    Boolean(assistantTyped) &&
    assistantTyped === session.displayAssistant;

  const userLine = session.voice.liveText.trim() || session.lastUserLine;

  const wakeListening = wake.status === "listening" || wake.status === "starting";
  const waveformActive =
    session.voice.orbListening && (session.voice.heardSpeech || session.voice.levels.some((l) => l > 0.12));

  const statusLine = useMemo(() => {
    if (wake.status === "error") return wake.statusDetail;
    if (liveStatus?.message) return liveStatus.message;
    if (wakeListening && !session.conversationSession) {
      return wake.statusDetail || `Say "${wakePhrase}"`;
    }
    return session.statusLine;
  }, [
    liveStatus?.message,
    session.conversationSession,
    session.statusLine,
    wake.status,
    wake.statusDetail,
    wakeListening,
    wakePhrase,
  ]);

  return (
    <div className="relative flex h-full min-h-0 flex-col bg-[#09090b]">
      <HomeGlanceStrip actionCards={actionCards} />

      <div className="no-drag absolute right-3 top-3 z-20 flex gap-1.5">
        <button
          type="button"
          className="rounded-md border border-zinc-800/80 px-2 py-1 text-xs text-zinc-500 hover:text-zinc-300"
          onClick={() => void window.api.window.minimize()}
          aria-label="Minimize"
        >
          —
        </button>
        <button
          type="button"
          className="rounded-md border border-zinc-800/80 px-2 py-1 text-xs text-zinc-500 hover:text-rose-300"
          onClick={() => void window.api.window.close()}
          aria-label="Close"
        >
          ✕
        </button>
      </div>

      <div className="flex min-h-0 flex-1 flex-col items-center justify-center px-6 pb-8 pt-14 sm:px-[min(220px,26vw)]">
        <p className="mb-1 text-[11px] uppercase tracking-[0.2em] text-zinc-500">{clock.date}</p>
        <p className="mb-8 font-light tabular-nums text-5xl text-zinc-100">{clock.time}</p>

        <JarvisOrb
          particleOrb
          sizePx={ORB_SIZE_HERO}
          phase={session.orbPhase}
          levels={session.voice.levels}
          heardSpeech={session.voice.heardSpeech}
          voiceAck={session.voiceAck}
          disabled={false}
          onActivate={session.handleOrbActivate}
          statusLine={statusLine}
        />

        <div className="mt-4 h-8 w-48">
          <WaveformBar levels={session.voice.levels} active={waveformActive} />
        </div>

        {session.conversationSession ? (
          <p className="mt-2 text-[10px] uppercase tracking-wider text-amber-500/80">Conversation active</p>
        ) : null}

        <ConversationTranscript
          userLine={userLine}
          assistantLine={assistantTyped}
          streaming={session.chat.streaming}
          typewriterDone={typewriterDone}
          quickDismiss={session.conversationSession}
          onCleared={session.clearTurnUi}
        />
      </div>

      {session.voice.micFault || session.voice.statusHint.includes("Microphone") ? (
        <div className="no-drag absolute bottom-4 left-0 right-0 flex justify-center px-4">
          <button
            type="button"
            className="text-[11px] text-amber-300/90 underline-offset-2 hover:underline"
            onClick={() => void session.voice.openSystemMicSettings()}
          >
            Open microphone settings
          </button>
        </div>
      ) : null}
      <VoiceDebugPanel />
    </div>
  );
}
