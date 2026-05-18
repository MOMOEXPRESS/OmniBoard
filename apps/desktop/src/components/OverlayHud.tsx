import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ActionCardStrip } from "./ActionCardStrip";
import { useActionCards } from "../hooks/useActionCards";
import { useEventStream } from "../hooks/useEventStream";
import { useVoiceLeader } from "../hooks/useVoiceLeader";
import { useVoiceSession } from "../hooks/useVoiceSession";
import { FloatingCaption } from "./FloatingCaption";
import { JarvisOrb } from "./JarvisOrb";
import { WaveformBar } from "./WaveformBar";

const CAPTION_FADE_MS = 14_000;

/**
 * Overlay HUD — same Sesame session as full app; hidden while main window is open.
 */
export function OverlayHud() {
  const { isLeader: voiceLeader } = useVoiceLeader();
  const session = useVoiceSession(voiceLeader);
  const { liveStatus } = useEventStream(true);
  const { cards: actionCards } = useActionCards(true);
  const captionFadeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [captionFading, setCaptionFading] = useState(false);
  const [shownCaption, setShownCaption] = useState("");
  const [dismissing, setDismissing] = useState(false);
  const [pinned, setPinned] = useState(false);

  const dismissOverlay = useCallback(async () => {
    if (pinned || dismissing) return;
    if (session.conversationSession) {
      await session.endConversation();
    }
    await window.api.overlay.hide();
  }, [dismissing, pinned, session]);

  useEffect(() => {
    const off = window.api.wake.onOverlayDismiss(() => {
      setDismissing(true);
      setShownCaption("Opening full app…");
    });
    return off;
  }, []);

  const waveformActive =
    session.voice.orbListening &&
    (session.voice.heardSpeech || session.voice.levels.some((l) => l > 0.12));

  const statusHint =
    liveStatus?.message ||
    session.statusLine ||
    (!voiceLeader ? "Voice runs in full app — tap to open" : session.chat.streaming ? "Answering…" : "Tap orb to start");

  const lastAssistant = useMemo(
    () => [...session.chat.messages].reverse().find((m) => m.role === "assistant"),
    [session.chat.messages],
  );

  const streamingAssistant = useMemo(() => {
    if (!session.chat.streaming) return "";
    const last = session.chat.messages[session.chat.messages.length - 1];
    return last?.role === "assistant" ? (last.content || "").trim() : "";
  }, [session.chat.streaming, session.chat.messages]);

  const primaryCaption = useMemo(() => {
    if (session.voice.liveText.trim()) return session.voice.liveText.trim();
    if (session.statusUiPhase === "transcribing" && session.voice.statusHint) {
      return session.voice.statusHint;
    }
    if (streamingAssistant) {
      const lines = streamingAssistant.split("\n").filter((l) => l.trim());
      return lines[lines.length - 1] ?? "";
    }
    if (session.chat.streaming) return "Thinking…";
    if (!session.voice.orbListening && session.voice.statusHint && !/tap orb/i.test(session.voice.statusHint)) {
      return session.voice.statusHint;
    }
    if (!session.chat.streaming && !session.voice.orbListening && lastAssistant?.content?.trim()) {
      const lines = lastAssistant.content.trim().split("\n").filter((l) => l.trim());
      return lines[lines.length - 1] ?? "";
    }
    return "";
  }, [
    session.voice.liveText,
    session.voice.statusHint,
    session.voice.orbListening,
    session.statusUiPhase,
    streamingAssistant,
    session.chat.streaming,
    lastAssistant,
  ]);

  useEffect(() => {
    if (!primaryCaption) {
      if (!session.voice.orbListening) {
        setCaptionFading(false);
      }
      return;
    }
    setCaptionFading(false);
    setShownCaption(primaryCaption);
    if (captionFadeTimer.current) clearTimeout(captionFadeTimer.current);
    if (session.chat.streaming || session.voice.orbListening) return;

    captionFadeTimer.current = setTimeout(() => {
      setCaptionFading(true);
      setTimeout(() => {
        setCaptionFading(false);
        setShownCaption((c) => (c === primaryCaption ? "" : c));
      }, 700);
    }, CAPTION_FADE_MS);

    return () => {
      if (captionFadeTimer.current) clearTimeout(captionFadeTimer.current);
    };
  }, [primaryCaption, session.chat.streaming, session.voice.orbListening]);

  useEffect(() => {
    const phase =
      session.orbPhase === "processing" || session.orbPhase === "transcribing"
        ? "working"
        : session.voice.orbListening
          ? "listening"
          : "idle";
    void window.api.overlay.reportPhase(phase);
  }, [session.orbPhase, session.voice.orbListening]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        void dismissOverlay();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dismissOverlay]);

  if (dismissing) {
    return (
      <div className="overlay-hud flex h-full w-full items-end justify-end gap-3 p-2 pr-4 pb-3">
        <p className="overlay-dismiss-label mr-2 text-[11px] text-zinc-400">Closing…</p>
        <div className="overlay-orb-dismiss">
          <JarvisOrb compact particleOrb phase="idle" levels={session.voice.levels} disabled heardSpeech={false} />
        </div>
      </div>
    );
  }

  return (
    <div
      className="overlay-hud flex h-full w-full items-end justify-end gap-3 overflow-visible p-2 pr-4 pb-3 pt-2"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) {
          void dismissOverlay();
        }
      }}
    >
      <div className="flex min-w-0 flex-1 flex-col items-end justify-end gap-2 text-right">
        <ActionCardStrip cards={actionCards} layout="sidebar" className="max-w-[min(100%,220px)]" />
        <FloatingCaption text={shownCaption} fading={captionFading} />
        <p
          className={`overlay-hint max-w-[300px] text-[11px] ${
            shownCaption && !captionFading ? "opacity-70" : ""
          }`}
        >
          {statusHint}
        </p>
        <button
          type="button"
          className="overlay-hint max-w-[300px] bg-transparent text-[10px] underline-offset-2 hover:underline"
          onClick={() => void window.api.window.show()}
        >
          Open full app
        </button>
        <button
          type="button"
          className="overlay-hint max-w-[300px] bg-transparent text-[10px] underline-offset-2 hover:underline"
          onClick={() => setPinned((v) => !v)}
        >
          {pinned ? "Unpin overlay" : "Pin overlay"}
        </button>
      </div>

      <div className="relative flex shrink-0 flex-col items-center justify-end overflow-visible">
        <span
          className={`mb-1.5 h-2.5 w-2.5 rounded-full transition-colors duration-500 ${
            session.voice.orbListening
              ? "bg-amber-400 shadow-[0_0_10px_rgba(251,191,36,0.95)]"
              : session.chat.streaming
                ? "bg-amber-500/60 animate-pulse"
                : session.voice.micFault
                  ? "bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.8)]"
                  : "bg-zinc-600"
          }`}
          title={
            session.voice.micFault
              ? "Microphone issue"
              : session.voice.orbListening
                ? "Microphone active"
                : "Mic idle"
          }
          aria-hidden
        />
        <JarvisOrb
          compact
          particleOrb
          phase={session.orbPhase}
          levels={session.voice.levels}
          heardSpeech={session.voice.heardSpeech}
          voiceAck={session.voiceAck}
          disabled={false}
          onActivate={session.handleOrbActivate}
          statusLine={statusHint}
        />
        <div className="mt-1 h-5 w-24">
          <WaveformBar levels={session.voice.levels} active={waveformActive} />
        </div>
      </div>
    </div>
  );
}
