import { useCallback, useEffect, useRef, useState } from "react";

import { API_URL } from "../config";
import { createMicAnalyser, rmsFromAnalyser } from "../lib/audioLevels";
import { isElectron } from "../lib/runtime";
import { isSpeechActive } from "../lib/speakReply";
import { emitVoiceDebug } from "../lib/voiceDebug";
import { createWebSpeechInput, webSpeechAvailable } from "../lib/webSpeech";

export type OrbVoicePhase = "idle" | "ready" | "orb_listen" | "processing" | "error";

const SILENCE_MS_DEFAULT = 1600;
const SILENCE_MS_SESSION = 2400;
const SPEECH_ON = 0.004;
const SPEECH_ON_SESSION = 0.0055;
const SPEECH_OFF = 0.0025;
const SPEECH_OFF_SESSION = 0.0035;
const RECORDER_SLICE_MS = 250;
const MIN_BLOB_BYTES = 400;
const MIN_SPEECH_MS = 300;
const MIN_SPEECH_MS_SESSION = 500;
const UI_LEVEL_INTERVAL_MS = 90;
const MAX_UTTERANCE_MS = 45_000;
const TRANSCRIBE_TIMEOUT_MS = 28_000;
const MIN_FINAL_CHARS = 2;
const MIN_FINAL_CHARS_SESSION = 4;
const TTS_LISTEN_GUARD_MS = 4200;

const NOISE_UTTERANCE_RE =
  /^(?:uh+|um+|hmm*|ah+|oh+|yeah|ok|okay|huh|mm+)[\s!.?]*$/i;

export type OrbVoiceOptions = {
  /** Hands-free conversation: longer silence gate, stricter speech threshold, ignore noise. */
  isConversationSession?: () => boolean;
  /** When false, do not open the microphone (another window owns voice). */
  micEnabled?: boolean;
};

function isLikelyNoiseUtterance(text: string): boolean {
  const t = text.trim();
  if (t.length < 4) return true;
  if (NOISE_UTTERANCE_RE.test(t)) return true;
  const words = t.split(/\s+/).filter(Boolean);
  if (words.length === 1 && t.length < 5) return true;
  return false;
}

/**
 * Voice loop (aligned with ethan Jarvis + OpenJarvis):
 * 1. Web Speech API → final transcript → chat (primary, no Whisper upload)
 * 2. If unavailable: MediaRecorder + VAD silence → POST /voice/transcribe (Whisper)
 */
export function useOrbVoice(
  onUtteranceComplete: (text: string) => void | Promise<void>,
  options?: OrbVoiceOptions,
) {
  const useWebSpeech = webSpeechAvailable();
  const sessionRef = options?.isConversationSession;
  const micEnabled = options?.micEnabled !== false;

  const [phase, setPhase] = useState<OrbVoicePhase>("ready");
  const phaseRef = useRef<OrbVoicePhase>("ready");
  phaseRef.current = phase;
  const [levels, setLevels] = useState<number[]>(() => Array(8).fill(0.06));
  const [liveText, setLiveText] = useState("");
  const [heardSpeech, setHeardSpeech] = useState(false);
  const [orbListening, setOrbListening] = useState(false);
  const [statusHint, setStatusHint] = useState("");
  const [micFault, setMicFault] = useState(false);
  const lastRmsAtRef = useRef(0);

  const kitRef = useRef<Awaited<ReturnType<typeof createMicAnalyser>> | null>(null);
  const webSpeechRef = useRef<ReturnType<typeof createWebSpeechInput> | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const recorderArmedRef = useRef(false);
  const mimeRef = useRef("audio/webm");
  const blobPartsRef = useRef<Blob[]>([]);
  const orbSessionRef = useRef(false);
  const finalizingRef = useRef(false);
  const silenceSinceRef = useRef<number | null>(null);
  const sessionStartedRef = useRef(0);
  const speechStartedAtRef = useRef(0);
  const speakingRef = useRef(false);
  const heardSpeechRef = useRef(false);
  const rafRef = useRef(0);
  const lastUiTickRef = useRef(0);
  const completeRef = useRef(onUtteranceComplete);
  const liveTextRef = useRef("");
  const lastFinalAtRef = useRef(0);

  completeRef.current = onUtteranceComplete;

  const debugVoice = (event: string, extra: Record<string, unknown> = {}) => {
    emitVoiceDebug("voice", event, {
      phase: phaseRef.current,
      orbSession: orbSessionRef.current,
      finalizing: finalizingRef.current,
      micFault,
      ...extra,
    });
  };

  const setLiveTextTracked = useCallback((t: string) => {
    liveTextRef.current = t;
    setLiveText(t);
  }, []);

  const stopAnalyserLoop = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = 0;
  }, []);

  const stopRecorder = useCallback((): Promise<void> => {
    return new Promise((resolve) => {
      const rec = mediaRef.current;
      if (!rec || rec.state === "inactive") {
        mediaRef.current = null;
        recorderArmedRef.current = false;
        resolve();
        return;
      }
      const onData = (ev: BlobEvent) => {
        if (ev.data.size) blobPartsRef.current.push(ev.data);
      };
      const done = () => {
        rec.removeEventListener("dataavailable", onData);
        mediaRef.current = null;
        recorderArmedRef.current = false;
        resolve();
      };
      const timer = window.setTimeout(done, 3000);
      const finish = () => {
        window.clearTimeout(timer);
        done();
      };
      rec.addEventListener("dataavailable", onData);
      rec.addEventListener("stop", finish, { once: true });
      try {
        if (rec.state === "recording") rec.requestData();
        rec.stop();
      } catch {
        finish();
      }
    });
  }, []);

  const mergedBlob = useCallback(() => {
    const parts = blobPartsRef.current;
    if (!parts.length) return null;
    return new Blob(parts, { type: mimeRef.current });
  }, []);

  const transcribeOnce = useCallback(async (): Promise<string> => {
    const fallback = liveTextRef.current.trim();
    const blob = mergedBlob();
    if (!blob || blob.size < MIN_BLOB_BYTES) return fallback;

    const form = new FormData();
    form.append("audio", blob, "utterance.webm");
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => ctrl.abort(), TRANSCRIBE_TIMEOUT_MS);
    try {
      let data: { text?: string };
      if (isElectron() && typeof window.api?.voice?.sendBlob === "function") {
        data = await window.api.voice.sendBlob(blob, "utterance.webm");
      } else {
        const res = await fetch(`${API_URL}/voice/transcribe`, {
          method: "POST",
          body: form,
          signal: ctrl.signal,
        });
        if (!res.ok) return fallback;
        data = (await res.json()) as { text?: string };
      }
      const text = (data.text || "").trim();
      if (text && !text.startsWith("[")) return text;
      return fallback;
    } catch (err) {
      console.warn("[omniboard:voice] transcribe failed", err);
      return fallback;
    } finally {
      window.clearTimeout(timer);
    }
  }, [mergedBlob]);

  const releaseMic = useCallback(() => {
    stopAnalyserLoop();
    webSpeechRef.current?.stop();
    webSpeechRef.current = null;
    void stopRecorder();
    kitRef.current?.stop();
    kitRef.current = null;
  }, [stopAnalyserLoop, stopRecorder]);

  const armRecorder = useCallback(() => {
    if (recorderArmedRef.current || mediaRef.current) return;
    const stream = kitRef.current?.stream;
    if (!stream) return;

    blobPartsRef.current = [];
    const mimeCandidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg"];
    const mime = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m)) || "audio/webm";
    mimeRef.current = mime;
    const recorder = new MediaRecorder(stream, { mimeType: mime });
    mediaRef.current = recorder;
    recorderArmedRef.current = true;
    recorder.addEventListener("dataavailable", (ev) => {
      if (ev.data.size) blobPartsRef.current.push(ev.data);
    });
    recorder.start(RECORDER_SLICE_MS);
  }, []);

  const inSession = useCallback(() => sessionRef?.() === true, [sessionRef]);
  const beginListenRef = useRef<() => void>(() => {});

  const waitForSpeechToFinish = useCallback(async () => {
    if (!inSession()) return;
    if (!isSpeechActive()) return;
    setStatusHint("Waiting for speech to finish…");
    const start = performance.now();
    while (isSpeechActive() && performance.now() - start < TTS_LISTEN_GUARD_MS) {
      await new Promise((r) => window.setTimeout(r, 80));
    }
  }, [inSession]);

  const deliverText = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      const minChars = inSession() ? MIN_FINAL_CHARS_SESSION : MIN_FINAL_CHARS;
      debugVoice("deliver:start", { textLen: trimmed.length, minChars });

      if (inSession() && trimmed && isLikelyNoiseUtterance(trimmed)) {
        debugVoice("deliver:noise-ignored", { text: trimmed.slice(0, 60) });
        setStatusHint("Still listening…");
        finalizingRef.current = false;
        orbSessionRef.current = true;
        setOrbListening(true);
        setPhase("orb_listen");
        beginListenRef.current();
        return;
      }

      if (!trimmed || trimmed.length < minChars) {
        debugVoice("deliver:too-short", { textLen: trimmed.length, minChars });
        if (inSession()) {
          setStatusHint("Still listening…");
          finalizingRef.current = false;
          orbSessionRef.current = true;
          setOrbListening(true);
          setPhase("orb_listen");
          beginListenRef.current();
          return;
        }
        setStatusHint("Didn't catch that — try again");
        setPhase("ready");
        orbSessionRef.current = false;
        setOrbListening(false);
        finalizingRef.current = false;
        return;
      }

      setLiveTextTracked(trimmed);
      const session = inSession();
      // Hands-free session: UI "Answering…" comes from chat streaming, not orb processing.
      if (!session) {
        setPhase("processing");
        setStatusHint("Sending…");
      }
      const SEND_TIMEOUT_MS = 130_000;
      try {
        await Promise.race([
          completeRef.current(trimmed),
          new Promise<never>((_, reject) => {
            window.setTimeout(
              () =>
                reject(
                  new Error(
                    "Reply timed out — check Ollama or tap Stop. You can try again.",
                  ),
                ),
              SEND_TIMEOUT_MS,
            );
          }),
        ]);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Request failed";
        debugVoice("deliver:error", { message: msg });
        setStatusHint(msg.slice(0, 120));
        console.error("[omniboard:voice] send failed", err);
      } finally {
        debugVoice("deliver:done", { session });
        finalizingRef.current = false;
        heardSpeechRef.current = false;
        setHeardSpeech(false);
        blobPartsRef.current = [];
        if (!session) {
          orbSessionRef.current = false;
          setOrbListening(false);
          setLiveTextTracked("");
          setPhase("ready");
          setStatusHint("");
        }
      }
    },
    [inSession, setLiveTextTracked, micFault],
  );

  const finalizeRef = useRef<() => Promise<void>>(async () => {});

  const finalizeOrbSession = useCallback(async () => {
    if (finalizingRef.current || !orbSessionRef.current) return;
    debugVoice("finalize:begin");

    finalizingRef.current = true;
    orbSessionRef.current = false;
    setOrbListening(false);
    webSpeechRef.current?.stop();
    webSpeechRef.current = null;
    silenceSinceRef.current = null;
    speakingRef.current = false;
    setPhase("processing");
    setStatusHint("Transcribing…");

    await stopRecorder();

    // Let Web Speech emit a last chunk after stop (Electron/Chromium).
    await new Promise((r) => window.setTimeout(r, 120));

    let text = liveTextRef.current.trim();
    if (!text) {
      text = await transcribeOnce();
    }

    if (text) {
      debugVoice("finalize:text-ready", { textLen: text.length });
      await deliverText(text);
    } else {
      const blob = mergedBlob();
      setStatusHint(
        blob && blob.size >= MIN_BLOB_BYTES
          ? "Couldn't understand — try again"
          : "No speech detected — tap orb, speak, tap again. Check microphone access.",
      );
      setPhase("ready");
      finalizingRef.current = false;
      debugVoice("finalize:no-text");
    }
  }, [deliverText, stopRecorder, transcribeOnce, mergedBlob]);

  finalizeRef.current = finalizeOrbSession;

  const onWebSpeechFinal = useCallback(
    async (text: string) => {
      if (!orbSessionRef.current || finalizingRef.current) return;
      const now = performance.now();
      if (now - lastFinalAtRef.current < 400) return;
      lastFinalAtRef.current = now;
      debugVoice("webspeech:final", { textLen: text.trim().length });

      finalizingRef.current = true;
      orbSessionRef.current = false;
      setOrbListening(false);
      webSpeechRef.current?.stop();
      webSpeechRef.current = null;
      await stopRecorder();
      setPhase("processing");
      setStatusHint("Thinking…");
      await deliverText(text);
    },
    [deliverText, stopRecorder, micFault],
  );

  const runAnalyserLoop = useCallback(() => {
    stopAnalyserLoop();

    const tick = (now: number) => {
      rafRef.current = requestAnimationFrame(tick);
      const kit = kitRef.current;
      if (!kit) return;

      const rms = rmsFromAnalyser(kit.analyser, kit.scratch);
      if (rms > SPEECH_OFF && orbSessionRef.current) {
        lastRmsAtRef.current = now;
        if (micFault) setMicFault(false);
      }

      if (orbSessionRef.current) {
        const session = inSession();
        const speechOn = session ? SPEECH_ON_SESSION : SPEECH_ON;
        const speechOff = session ? SPEECH_OFF_SESSION : SPEECH_OFF;
        const silenceMs = session ? SILENCE_MS_SESSION : SILENCE_MS_DEFAULT;
        const minSpeechMs = session ? MIN_SPEECH_MS_SESSION : MIN_SPEECH_MS;

        if (rms > speechOn) {
          if (!speakingRef.current) speechStartedAtRef.current = now;
          speakingRef.current = true;
          silenceSinceRef.current = null;
          if (!heardSpeechRef.current) {
            heardSpeechRef.current = true;
            setHeardSpeech(true);
          }
          if ((!useWebSpeech || session) && !recorderArmedRef.current) armRecorder();
        } else if (
          (!useWebSpeech || session) &&
          speakingRef.current &&
          heardSpeechRef.current &&
          rms < speechOff
        ) {
          const spokeMs =
            speechStartedAtRef.current > 0 ? now - speechStartedAtRef.current : minSpeechMs;
          if (spokeMs >= minSpeechMs) {
            if (silenceSinceRef.current == null) {
              silenceSinceRef.current = now;
            } else if (now - silenceSinceRef.current >= silenceMs) {
              void finalizeRef.current();
            }
          }
        }

        if (sessionStartedRef.current > 0 && now - sessionStartedRef.current >= MAX_UTTERANCE_MS) {
          void finalizeRef.current();
        }

        if (
          orbSessionRef.current &&
          !heardSpeechRef.current &&
          !isSpeechActive() &&
          sessionStartedRef.current > 0 &&
          now - sessionStartedRef.current > (inSession() ? 8000 : 4500) &&
          now - lastRmsAtRef.current > (inSession() ? 5000 : 3500)
        ) {
          setMicFault(true);
          setPhase("error");
          setStatusHint("Microphone not picking up sound — tap orb to retry");
          debugVoice("mic:fault-timeout", {
            inSession: inSession(),
            sinceStartMs: now - sessionStartedRef.current,
            sinceRmsMs: now - lastRmsAtRef.current,
          });
        }
      }

      if (now - lastUiTickRef.current >= UI_LEVEL_INTERVAL_MS) {
        lastUiTickRef.current = now;
        const active = rms > SPEECH_OFF;
        const next = Array.from({ length: 8 }, (_, i) =>
          Math.min(1, Math.max(0.06, active ? rms * (1.35 + i * 0.05) : 0.06)),
        );
        setLevels(next);
      }
    };

    rafRef.current = requestAnimationFrame(tick);
  }, [armRecorder, inSession, stopAnalyserLoop, useWebSpeech]);

  const ensureMic = useCallback(async (): Promise<boolean> => {
    if (!micEnabled) return false;
    if (kitRef.current) return true;
    setStatusHint("Opening microphone…");

    // Only hard-stop on explicit OS denial. Other statuses can disagree with Chromium;
    // still run getUserMedia so the real permission path runs.
    if (isElectron() && typeof window.api?.voice?.ensureMicAccess === "function") {
      const access = await window.api.voice.ensureMicAccess();
      const hardDeny = access.status === "denied" || access.status === "restricted";
      if (hardDeny) {
        const hint =
          access.status === "restricted"
            ? "Microphone restricted by policy — check Screen Time or device management."
            : "Microphone denied — enable Electron or Omniboard in System Settings → Privacy & Security → Microphone (Terminal access does not apply to this app).";
        setStatusHint(hint);
        setPhase("idle");
        return false;
      }
    }

    try {
      const kit = await createMicAnalyser();
      kitRef.current = kit;
      runAnalyserLoop();
      setPhase("ready");
      setStatusHint("");
      return true;
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      if (
        name === "NotAllowedError" &&
        isElectron() &&
        typeof window.api?.voice?.retryMicAccess === "function"
      ) {
        await window.api.voice.retryMicAccess();
        try {
          const kit2 = await createMicAnalyser();
          kitRef.current = kit2;
          runAnalyserLoop();
          setPhase("ready");
          setStatusHint("");
          return true;
        } catch {
          /* fall through */
        }
      }
      const hint =
        name === "NotAllowedError"
          ? "Microphone blocked — in Privacy → Microphone enable Electron (dev) or Omniboard, then try again."
          : name === "NotFoundError"
            ? "No microphone found"
            : "Microphone error — check Privacy settings";
      setStatusHint(hint);
      setPhase("idle");
      return false;
    }
  }, [micEnabled, runAnalyserLoop]);

  const refreshMicStream = useCallback(async () => {
    if (!micEnabled) return false;
    stopAnalyserLoop();
    try {
      kitRef.current?.stop();
    } catch {
      /* ignore */
    }
    kitRef.current = null;
    try {
      const kit = await createMicAnalyser();
      kitRef.current = kit;
      if (kit.ctx.state === "suspended") {
        await kit.ctx.resume();
      }
      lastRmsAtRef.current = performance.now();
      setMicFault(false);
      runAnalyserLoop();
      return true;
    } catch {
      setMicFault(true);
      setPhase("error");
      setStatusHint("Could not open microphone — check Privacy settings");
      return false;
    }
  }, [runAnalyserLoop, stopAnalyserLoop]);

  const beginListenSession = useCallback(async (): Promise<boolean> => {
    if (!micEnabled) return false;
    debugVoice("listen:begin");
    if (inSession()) {
      const ok = await refreshMicStream();
      if (!ok) return false;
    } else if (!kitRef.current) {
      const micOk = await ensureMic();
      if (!micOk) return false;
    }
    await waitForSpeechToFinish();

    orbSessionRef.current = true;
    finalizingRef.current = false;
    sessionStartedRef.current = performance.now();
    lastRmsAtRef.current = performance.now();
    speechStartedAtRef.current = 0;
    speakingRef.current = false;
    silenceSinceRef.current = null;
    heardSpeechRef.current = false;
    lastFinalAtRef.current = 0;
    blobPartsRef.current = [];
    recorderArmedRef.current = false;
    void stopRecorder();

    setOrbListening(true);
    setPhase("orb_listen");
    setLiveTextTracked("");
    setHeardSpeech(false);

    if (useWebSpeech) {
      webSpeechRef.current?.stop();
      const ws = createWebSpeechInput({
        onInterim: (t) => {
          if (orbSessionRef.current) setLiveTextTracked(t);
        },
        onFinal: onWebSpeechFinal,
        onError: (msg) => setStatusHint(msg),
      });
      webSpeechRef.current = ws;
      if (ws) {
        await new Promise((r) => window.setTimeout(r, 180));
        ws.start();
        debugVoice("listen:webspeech-started");
        setStatusHint(
          inSession()
            ? "Listening — pause when you finish speaking"
            : "Listening — tap orb to stop",
        );
        if (!inSession()) armRecorder();
      } else {
        debugVoice("listen:webspeech-unavailable-fallback");
        setStatusHint(
          inSession()
            ? "Listening — pause when you finish speaking"
            : "Listening — tap orb to stop",
        );
        armRecorder();
      }
    } else {
      debugVoice("listen:whisper-path");
      setStatusHint(
        inSession() ? "Listening — speak, then pause ~2.5s" : "Listening — speak, then pause ~1.5s",
      );
      armRecorder();
    }
    return orbSessionRef.current;
  }, [
    armRecorder,
    ensureMic,
    inSession,
    onWebSpeechFinal,
    refreshMicStream,
    setLiveTextTracked,
    stopRecorder,
    useWebSpeech,
    waitForSpeechToFinish,
    micEnabled,
  ]);

  const waitForIdle = useCallback(async (maxMs = 6000) => {
    const deadline = Date.now() + maxMs;
    while (finalizingRef.current && Date.now() < deadline) {
      await new Promise((r) => window.setTimeout(r, 40));
    }
    return !finalizingRef.current;
  }, []);

  const releaseProcessing = useCallback(() => {
    finalizingRef.current = false;
    orbSessionRef.current = false;
    setMicFault(false);
    setOrbListening(false);
    setPhase("ready");
    setStatusHint("");
    debugVoice("state:release-processing");
  }, [micFault]);

  const resetForListen = useCallback(async () => {
    webSpeechRef.current?.stop();
    webSpeechRef.current = null;
    await stopRecorder();
    finalizingRef.current = false;
    orbSessionRef.current = false;
    silenceSinceRef.current = null;
    speakingRef.current = false;
    heardSpeechRef.current = false;
    setHeardSpeech(false);
    setMicFault(false);
    blobPartsRef.current = [];
    setOrbListening(false);
    setPhase("ready");
    setStatusHint("");
    debugVoice("state:reset-for-listen");
  }, [stopRecorder, micFault]);

  const toggleOrbSession = useCallback(async () => {
    if (orbSessionRef.current) {
      await finalizeOrbSession();
      return;
    }
    await waitForIdle();
    await resetForListen();
    const micOk = await ensureMic();
    if (!micOk) return;
    void beginListenSession();
  }, [beginListenSession, ensureMic, finalizeOrbSession, resetForListen, waitForIdle]);

  const startListeningFromWake = useCallback(async () => {
    if (orbSessionRef.current && phaseRef.current === "orb_listen") return true;
    debugVoice("wake:start-listen-request");
    releaseProcessing();
    const idle = await waitForIdle();
    if (!idle) {
      releaseProcessing();
      return false;
    }
    await resetForListen();
    const micOk = await ensureMic();
    if (!micOk) return false;
    const ok = await beginListenSession();
    debugVoice("wake:start-listen-result", { ok, phase: phaseRef.current });
    return ok && (phaseRef.current === "orb_listen" || phaseRef.current === "ready");
  }, [beginListenSession, ensureMic, releaseProcessing, resetForListen, waitForIdle, micFault]);

  beginListenRef.current = () => {
    void beginListenSession();
  };

  const openSystemMicSettings = useCallback(async () => {
    if (isElectron() && typeof window.api?.voice?.openSystemMicSettings === "function") {
      await window.api.voice.openSystemMicSettings();
    }
  }, []);

  useEffect(() => {
    if (micEnabled) return;
    releaseMic();
    releaseProcessing();
  }, [micEnabled, releaseMic, releaseProcessing]);

  useEffect(() => {
    return () => {
      releaseMic();
    };
  }, [releaseMic]);

  return {
    phase,
    levels,
    liveText,
    setLiveText: setLiveTextTracked,
    heardSpeech,
    statusHint,
    toggleOrbSession,
    startListeningFromWake,
    resetForListen,
    releaseProcessing,
    waitForIdle,
    openSystemMicSettings,
    orbListening,
    micFault,
    stopAmbient: releaseMic,
    previewAvailable: useWebSpeech,
    voiceEngine: useWebSpeech ? ("webspeech" as const) : ("whisper" as const),
  };
}
