/**
 * Sesame-style voice session — shared by full app and overlay orb.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { archiveVoiceTurn } from "../lib/archiveVoiceTurn";
import { mapVoiceToOrbPhase } from "../lib/orbPhaseMap";
import { awaitSpeakQueue, enqueueSpeak } from "../lib/speakReply";
import { resolveVoiceStatus } from "../lib/voiceStatus";
import { useConversationChat } from "./useConversationChat";
import { useOrbVoice } from "./useOrbVoice";

const GOODBYE_RE = /^\s*(?:goodbye|good bye|stop listening|that'?s all|thanks(?:,?\s*bye)?|end conversation)\s*[!?.]*\s*$/i;

export function useVoiceSession(micEnabled = true) {
  const chat = useConversationChat();
  const [conversationSession, setConversationSession] = useState(false);
  const [lastUserLine, setLastUserLine] = useState("");
  const [displayAssistant, setDisplayAssistant] = useState("");
  const [turnActive, setTurnActive] = useState(false);
  const [voiceAck, setVoiceAck] = useState(0);
  const sessionRef = useRef(false);
  const turnBusyRef = useRef(false);
  const streamingRef = useRef(false);
  const listenGenRef = useRef(0);
  const releaseProcessingRef = useRef<() => void>(() => {});
  const startListenRef = useRef<() => Promise<boolean>>(async () => false);

  sessionRef.current = conversationSession;
  streamingRef.current = chat.streaming;

  const autoListenAgain = useCallback(async () => {
    if (!sessionRef.current || turnBusyRef.current) return;
    if (streamingRef.current) {
      for (let i = 0; i < 80 && streamingRef.current; i += 1) {
        await new Promise((r) => window.setTimeout(r, 50));
      }
    }
    const gen = ++listenGenRef.current;
    releaseProcessingRef.current();
    await new Promise((r) => window.setTimeout(r, 280));
    if (gen !== listenGenRef.current || !sessionRef.current || turnBusyRef.current) return;
    await startListenRef.current();
  }, []);

  const finishTurnRef = useRef(async (_u: string, _a: string) => {});

  const runVoiceTurn = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) {
        await autoListenAgain();
        return;
      }
      if (chat.streaming) {
        chat.cancelStream();
        await new Promise((r) => window.setTimeout(r, 120));
      }
      turnBusyRef.current = true;
      listenGenRef.current += 1;
      setTurnActive(true);
      setLastUserLine(trimmed);
      setDisplayAssistant("");
      let assistantAcc = "";
      try {
        assistantAcc =
          (await chat.sendMessage(trimmed, {
            speak: true,
            voiceMode: true,
            onAssistantDelta: setDisplayAssistant,
          })) ?? "";
      } catch {
        assistantAcc =
          [...chat.messages].reverse().find((m) => m.role === "assistant")?.content?.trim() ?? "";
      } finally {
        turnBusyRef.current = false;
      }
      if (sessionRef.current) await finishTurnRef.current(trimmed, assistantAcc);
      else {
        setTurnActive(false);
        setLastUserLine("");
        setDisplayAssistant("");
      }
    },
    [autoListenAgain, chat],
  );

  const onVoiceComplete = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) {
        await autoListenAgain();
        return;
      }
      if (GOODBYE_RE.test(trimmed)) {
        setConversationSession(false);
        listenGenRef.current += 1;
        return;
      }
      await runVoiceTurn(trimmed);
    },
    [autoListenAgain, runVoiceTurn],
  );

  const voice = useOrbVoice(onVoiceComplete, {
    isConversationSession: () => sessionRef.current,
    micEnabled,
  });
  startListenRef.current = voice.startListeningFromWake;
  releaseProcessingRef.current = voice.releaseProcessing;

  finishTurnRef.current = async (userText: string, assistantText: string) => {
    await awaitSpeakQueue();
    const assistant = assistantText.trim();
    if (userText.trim() && assistant && !assistant.startsWith("Error:")) {
      await archiveVoiceTurn(userText, assistant, chat.activeId);
    } else if (userText.trim() && !assistant) {
      const hint =
        voice.statusHint ||
        "No reply from the assistant. Check the API on port 8765 and that Ollama is running.";
      voice.setLiveText("");
      void enqueueSpeak(hint.slice(0, 200));
    }
    setLastUserLine("");
    setDisplayAssistant("");
    setTurnActive(false);
    voice.setLiveText("");
    await new Promise((r) => window.setTimeout(r, 200));
    await autoListenAgain();
  };

  useEffect(() => {
    if (voice.heardSpeech) setVoiceAck(1);
  }, [voice.heardSpeech]);

  useEffect(() => {
    if (!voiceAck) return;
    const t = window.setTimeout(() => setVoiceAck((v) => Math.max(0, v * 0.85 - 0.05)), 80);
    return () => window.clearTimeout(t);
  }, [voiceAck]);

  const clearTurnUi = useCallback(() => {
    setLastUserLine("");
    setDisplayAssistant("");
    setTurnActive(false);
    voice.setLiveText("");
  }, [voice]);

  const startConversation = useCallback(async () => {
    setConversationSession(true);
    clearTurnUi();
    listenGenRef.current += 1;
    if (chat.streaming) chat.cancelStream();
    voice.releaseProcessing();
    turnBusyRef.current = false;
    await voice.waitForIdle();
    await voice.resetForListen();
    await voice.startListeningFromWake();
  }, [chat, clearTurnUi, voice]);

  const endConversation = useCallback(async () => {
    setConversationSession(false);
    listenGenRef.current += 1;
    turnBusyRef.current = false;
    if (chat.streaming) chat.cancelStream();
    clearTurnUi();
    voice.releaseProcessing();
    await voice.waitForIdle();
    await voice.resetForListen();
  }, [chat, clearTurnUi, voice]);

  const recoverStuck = useCallback(async () => {
    listenGenRef.current += 1;
    turnBusyRef.current = false;
    if (chat.streaming) chat.cancelStream();
    voice.releaseProcessing();
    await voice.resetForListen();
    if (sessionRef.current) await autoListenAgain();
  }, [autoListenAgain, chat, voice]);

  const handleOrbActivate = useCallback(() => {
    const stuck =
      conversationSession &&
      !chat.streaming &&
      !voice.orbListening &&
      (voice.phase === "processing" || voice.phase === "error" || turnBusyRef.current);
    if (stuck) {
      void recoverStuck();
      return;
    }
    if (chat.streaming) {
      chat.cancelStream();
      listenGenRef.current += 1;
      turnBusyRef.current = false;
      voice.releaseProcessing();
      if (conversationSession) void autoListenAgain();
      return;
    }
    if (!conversationSession) {
      void startConversation();
      return;
    }
    void endConversation();
  }, [
    autoListenAgain,
    chat,
    conversationSession,
    endConversation,
    recoverStuck,
    startConversation,
    micEnabled,
    voice,
  ]);

  const status = resolveVoiceStatus({
    conversationSession,
    streaming: chat.streaming,
    orbListening: voice.orbListening,
    voicePhase: voice.phase,
    voiceHint: voice.statusHint,
    micFault: voice.micFault,
    livePreview: voice.liveText,
  });

  const orbPhase = mapVoiceToOrbPhase({
    uiPhase: status.uiPhase,
    streaming: chat.streaming,
    orbListening: voice.orbListening,
    micFault: voice.micFault,
    voiceAck: voiceAck > 0.15,
  });

  const micLive = voice.orbListening;

  return {
    chat,
    voice,
    conversationSession,
    lastUserLine,
    displayAssistant,
    turnActive,
    voiceAck,
    statusLine: status.line,
    statusUiPhase: status.uiPhase,
    orbPhase,
    micLive: micEnabled && micLive,
    micEnabled,
    handleOrbActivate,
    startConversation,
    endConversation,
    runVoiceTurn,
    recoverStuck,
    clearTurnUi,
  };
}
