/** Single source of truth for voice UI status copy (avoids contradictory hints). */

export type VoiceUiPhase =
  | "idle"
  | "starting"
  | "listening"
  | "transcribing"
  | "answering"
  | "ready_next"
  | "error";

export function resolveVoiceStatus(input: {
  conversationSession: boolean;
  streaming: boolean;
  orbListening: boolean;
  voicePhase: string;
  voiceHint: string;
  micFault: boolean;
  livePreview: string;
  wakeListening?: boolean;
  wakePhrase?: string;
}): { line: string; uiPhase: VoiceUiPhase } {
  const {
    conversationSession,
    streaming,
    orbListening,
    voicePhase,
    voiceHint,
    micFault,
    livePreview,
    wakeListening,
    wakePhrase = "wake up",
  } = input;

  if (micFault || voicePhase === "error") {
    return { line: voiceHint || "Microphone issue — tap orb to retry", uiPhase: "error" };
  }

  if (streaming) {
    return {
      line: conversationSession ? "Answering… — tap orb to interrupt" : "Answering…",
      uiPhase: "answering",
    };
  }

  if (voicePhase === "processing") {
    const hint = voiceHint.toLowerCase();
    if (hint.includes("transcri")) {
      return { line: voiceHint || "Transcribing…", uiPhase: "transcribing" };
    }
    return { line: voiceHint || "Processing…", uiPhase: "transcribing" };
  }

  if (orbListening) {
    if (livePreview.trim()) {
      return { line: "Hearing you…", uiPhase: "listening" };
    }
    return {
      line: conversationSession
        ? "Listening — speak, then pause when done"
        : "Listening…",
      uiPhase: "listening",
    };
  }

  if (conversationSession) {
    return {
      line: "Ready for your next question — just speak",
      uiPhase: "ready_next",
    };
  }

  if (wakeListening) {
    return { line: `Say "${wakePhrase}"`, uiPhase: "idle" };
  }

  if (voiceHint && !/tap orb/i.test(voiceHint)) {
    return { line: voiceHint, uiPhase: "idle" };
  }

  return {
    line: `Tap orb to start a conversation · or say "${wakePhrase}"`,
    uiPhase: "idle",
  };
}
