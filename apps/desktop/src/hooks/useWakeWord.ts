import { useCallback, useEffect, useRef, useState } from "react";

import { API_URL } from "../config";
import { createMicAnalyser, rmsFromAnalyser, type MicAnalyserKit } from "../lib/audioLevels";
import { getWakeLeader, wakeSite } from "../lib/wakeLeader";
import { ensureWakeMicAccess } from "../lib/wakeMic";
import { createWebSpeechInput, webSpeechAvailable } from "../lib/webSpeech";
import { isElectron } from "../lib/runtime";
import {
  extractCommandAfterWake,
  transcriptHasWakePhrase,
  wakeEnabledFromEnv,
  wakePhraseFromEnv,
} from "../lib/wakePhrases";

type WakeConfig = {
  enabled: boolean;
  phrase: string;
  continuous?: boolean;
  engine?: "porcupine" | "legacy" | "auto";
  porcupine_keyword?: string;
};

export type WakeWordControls = {
  pause: () => void;
  resume: () => void;
  micActive: boolean;
  status: "off" | "starting" | "listening" | "paused" | "error";
  statusDetail: string;
};

export type WakeCallback = (opts?: { command?: string }) => void;

const WAKE_SPEECH_ON = 0.005;
const WAKE_SPEECH_OFF = 0.003;
const WAKE_SILENCE_MS = 1100;
const WAKE_MIN_BYTES = 800;
const WAKE_MAX_MS = 12_000;
const WAKE_COOLDOWN_MS = 1800;

/**
 * Always-on wake listener: Web Speech API when available, else mic VAD + Whisper.
 */
export function useWakeWord(onWake: WakeCallback): WakeWordControls {
  const onWakeRef = useRef(onWake);
  onWakeRef.current = onWake;

  const kitRef = useRef<MicAnalyserKit | null>(null);
  const webSpeechRef = useRef<ReturnType<typeof createWebSpeechInput> | null>(null);
  const useWebSpeechRef = useRef(webSpeechAvailable());
  const pausedRef = useRef(false);
  const enabledRef = useRef(false);
  const phraseRef = useRef(wakePhraseFromEnv());
  const rafRef = useRef(0);
  const speakingRef = useRef(false);
  const silenceSinceRef = useRef<number | null>(null);
  const recordStartedRef = useRef(0);
  const cooldownUntilRef = useRef(0);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const blobPartsRef = useRef<Blob[]>([]);
  const transcribingRef = useRef(false);
  const porcupineModeRef = useRef(false);
  const porcupineKeywordRef = useRef("jarvis");

  const [micActive, setMicActive] = useState(false);
  const [status, setStatus] = useState<WakeWordControls["status"]>("off");
  const [statusDetail, setStatusDetail] = useState("");
  const [isLeader, setIsLeader] = useState(false);
  const configReadyRef = useRef(false);

  const stopRaf = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = 0;
  }, []);

  const stopWebSpeech = useCallback(() => {
    try {
      webSpeechRef.current?.stop();
    } catch {
      /* ignore */
    }
    webSpeechRef.current = null;
  }, []);

  const releaseMic = useCallback(() => {
    stopRaf();
    stopWebSpeech();
    try {
      if (mediaRef.current?.state === "recording") mediaRef.current.stop();
    } catch {
      /* ignore */
    }
    mediaRef.current = null;
    blobPartsRef.current = [];
    kitRef.current?.stop();
    kitRef.current = null;
    setMicActive(false);
  }, [stopRaf, stopWebSpeech]);

  const handleWakeTranscript = useCallback((text: string) => {
    if (pausedRef.current || transcribingRef.current) return;
    const trimmed = text.trim();
    if (!trimmed) return;
    if (performance.now() < cooldownUntilRef.current) return;

    if (transcriptHasWakePhrase(trimmed, phraseRef.current)) {
      cooldownUntilRef.current = performance.now() + WAKE_COOLDOWN_MS;
      const command = extractCommandAfterWake(trimmed, phraseRef.current);
      setStatusDetail(command ? `Command: ${command.slice(0, 60)}` : "Wake phrase heard");
      onWakeRef.current({ command: command || undefined });
      return;
    }

    setStatusDetail(`Heard: "${trimmed.slice(0, 42)}…" — say "${phraseRef.current}"`);
  }, []);

  const transcribeWakeBlob = useCallback(async (blob: Blob): Promise<string> => {
    const form = new FormData();
    form.append("audio", blob, "wake.webm");
    const res = await fetch(`${API_URL}/voice/transcribe`, { method: "POST", body: form });
    if (!res.ok) return "";
    const data = (await res.json()) as { text?: string };
    return (data.text || "").trim();
  }, []);

  const finishWakeCapture = useCallback(async () => {
    if (transcribingRef.current || pausedRef.current || useWebSpeechRef.current) return;
    const rec = mediaRef.current;
    if (!rec) return;

    transcribingRef.current = true;
    if (rec.state !== "inactive") {
      await new Promise<void>((resolve) => {
        const done = () => resolve();
        rec.addEventListener("stop", done, { once: true });
        try {
          if (rec.state === "recording") rec.requestData();
          rec.stop();
        } catch {
          resolve();
        }
      });
    }
    mediaRef.current = null;

    const blob = blobPartsRef.current.length
      ? new Blob(blobPartsRef.current, { type: blobPartsRef.current[0]?.type || "audio/webm" })
      : null;
    blobPartsRef.current = [];
    speakingRef.current = false;
    silenceSinceRef.current = null;

    if (!blob || blob.size < WAKE_MIN_BYTES) {
      transcribingRef.current = false;
      return;
    }

    setStatusDetail("Transcribing…");
    try {
      const text = await transcribeWakeBlob(blob);
      if (text) handleWakeTranscript(text);
    } finally {
      transcribingRef.current = false;
    }
  }, [handleWakeTranscript, transcribeWakeBlob]);

  const armRecorder = useCallback(() => {
    const stream = kitRef.current?.stream;
    if (!stream || mediaRef.current) return;
    blobPartsRef.current = [];
    recordStartedRef.current = performance.now();
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/webm";
    const rec = new MediaRecorder(stream, { mimeType: mime });
    mediaRef.current = rec;
    rec.ondataavailable = (ev) => {
      if (ev.data.size) blobPartsRef.current.push(ev.data);
    };
    rec.start(200);
  }, []);

  const runVadLoop = useCallback(() => {
    stopRaf();
    const tick = (now: number) => {
      const kit = kitRef.current;
      if (!kit || pausedRef.current || !enabledRef.current) return;

      const rms = rmsFromAnalyser(kit.analyser, kit.scratch);

      if (now < cooldownUntilRef.current) {
        rafRef.current = requestAnimationFrame(tick);
        return;
      }

      if (rms > WAKE_SPEECH_ON) {
        speakingRef.current = true;
        silenceSinceRef.current = null;
        if (!mediaRef.current) armRecorder();
      } else if (speakingRef.current && rms < WAKE_SPEECH_OFF) {
        if (silenceSinceRef.current == null) silenceSinceRef.current = now;
        else if (now - silenceSinceRef.current >= WAKE_SILENCE_MS) {
          void finishWakeCapture();
        }
      }

      if (
        mediaRef.current &&
        recordStartedRef.current > 0 &&
        now - recordStartedRef.current >= WAKE_MAX_MS
      ) {
        void finishWakeCapture();
      }

      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [armRecorder, finishWakeCapture, stopRaf]);

  const startWakeMic = useCallback(async () => {
    if (pausedRef.current || !enabledRef.current || !isLeader) return;
    releaseMic();
    setStatus("starting");
    setStatusDetail("Opening microphone…");

    const granted = await ensureWakeMicAccess();
    if (!granted) {
      setStatus("error");
      setStatusDetail("Allow Microphone for Electron/Omniboard in System Settings");
      setMicActive(false);
      return;
    }

    try {
      const kit = await createMicAnalyser();
      kitRef.current = kit;
      setMicActive(true);
      setStatus("listening");

      if (useWebSpeechRef.current) {
        const speech = createWebSpeechInput({
          onInterim: (t) => {
            if (t && !pausedRef.current) {
              setStatusDetail(`Hearing: ${t.slice(0, 48)}…`);
            }
          },
          onFinal: (t) => {
            if (t) handleWakeTranscript(t);
          },
          onError: (msg) => {
            setStatus("error");
            setStatusDetail(msg);
            useWebSpeechRef.current = false;
            runVadLoop();
          },
        });
        if (speech) {
          webSpeechRef.current = speech;
          speech.start();
          setStatusDetail(`Say "${phraseRef.current}" — voice recognition on`);
          return;
        }
        useWebSpeechRef.current = false;
      }

      setStatusDetail(`Say "${phraseRef.current}" — listening (Whisper fallback)`);
      runVadLoop();
    } catch {
      setStatus("error");
      setStatusDetail("Allow Microphone in System Settings → Privacy");
      setMicActive(false);
    }
  }, [releaseMic, runVadLoop, handleWakeTranscript, isLeader]);

  const pause = useCallback(() => {
    pausedRef.current = true;
    setStatus("paused");
    if (porcupineModeRef.current && typeof window.api?.wake?.porcupinePause === "function") {
      void window.api.wake.porcupinePause();
    }
    releaseMic();
  }, [releaseMic]);

  const resume = useCallback(() => {
    pausedRef.current = false;
    if (!enabledRef.current) return;
    if (porcupineModeRef.current) {
      if (typeof window.api?.wake?.porcupineResume === "function") {
        void window.api.wake.porcupineResume();
      }
      if (isLeader) {
        setStatus("listening");
        setStatusDetail(`Say "${porcupineKeywordRef.current}" — Porcupine on-device`);
      }
      return;
    }
    void startWakeMic();
  }, [startWakeMic, isLeader]);

  const loadConfig = useCallback(async (): Promise<WakeConfig> => {
    const envFallback = wakeEnabledFromEnv();
    try {
      const res = await fetch(`${API_URL}/voice/wake-config`, { signal: AbortSignal.timeout(2500) });
      if (!res.ok) {
        return { enabled: envFallback, phrase: wakePhraseFromEnv(), continuous: true };
      }
      const cfg = (await res.json()) as WakeConfig;
      return {
        enabled: cfg.enabled || envFallback,
        phrase: cfg.phrase || wakePhraseFromEnv(),
        continuous: true,
        engine: cfg.engine,
        porcupine_keyword: cfg.porcupine_keyword,
      };
    } catch {
      return { enabled: envFallback, phrase: wakePhraseFromEnv(), continuous: true };
    }
  }, []);

  useEffect(() => {
    const unsub = getWakeLeader().subscribe(setIsLeader);
    return unsub;
  }, []);

  useEffect(() => {
    if (!isElectron() || typeof window.api?.wake?.onResume !== "function") return;
    const offResume = window.api.wake.onResume(() => {
      if (wakeSite() === "main" && enabledRef.current && !pausedRef.current) {
        getWakeLeader().claim(true);
        void startWakeMic();
      }
    });
    const offYield =
      typeof window.api.wake.onYield === "function"
        ? window.api.wake.onYield(() => {
            if (wakeSite() === "overlay") getWakeLeader().yield();
          })
        : () => {};
    return () => {
      offResume();
      offYield();
    };
  }, [startWakeMic]);

  useEffect(() => {
    if (!isElectron() || typeof window.api?.wake?.onPorcupineWake !== "function") return;
    const off = window.api.wake.onPorcupineWake(() => {
      if (pausedRef.current || !enabledRef.current || !porcupineModeRef.current) return;
      if (performance.now() < cooldownUntilRef.current) return;
      cooldownUntilRef.current = performance.now() + WAKE_COOLDOWN_MS;
      setStatusDetail(`Wake word "${porcupineKeywordRef.current}" detected`);
      onWakeRef.current({});
    });
    return off;
  }, []);

  useEffect(() => {
    let stopped = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const boot = async (attempt = 0) => {
      if (stopped) return;
      pausedRef.current = false;

      const cfg = await loadConfig();
      if (stopped) return;

      enabledRef.current = cfg.enabled;
      phraseRef.current = (cfg.phrase || wakePhraseFromEnv()).toLowerCase();
      configReadyRef.current = true;

      if (!cfg.enabled) {
        porcupineModeRef.current = false;
        setStatus("off");
        setStatusDetail("Wake word off — set OMNIBOARD_WAKE_WORD_ENABLED=true");
        releaseMic();
        return;
      }

      let usePorcupine = false;
      if (isElectron() && typeof window.api?.wake?.porcupineStatus === "function") {
        try {
          const ps = await window.api.wake.porcupineStatus();
          const wantPorcupine =
            cfg.engine === "porcupine" || (cfg.engine !== "legacy" && ps.available);
          usePorcupine = wantPorcupine && ps.engine === "porcupine";
          if (usePorcupine) {
            porcupineKeywordRef.current = ps.keyword || cfg.porcupine_keyword || "jarvis";
            if (ps.error && !ps.running) {
              usePorcupine = false;
            }
          }
        } catch {
          usePorcupine = false;
        }
      }

      porcupineModeRef.current = usePorcupine;

      if (!isLeader) {
        setStatus("paused");
        setStatusDetail(
          wakeSite() === "overlay"
            ? "Wake word runs in the full app window"
            : "Waiting for microphone…",
        );
        if (usePorcupine && typeof window.api?.wake?.porcupinePause === "function") {
          void window.api.wake.porcupinePause();
        }
        return;
      }

      if (usePorcupine) {
        releaseMic();
        setMicActive(true);
        setStatus("listening");
        setStatusDetail(
          `Say "${porcupineKeywordRef.current}" — Porcupine (on-device). ` +
            `For "wake up", add a custom .ppn via OMNIBOARD_PORCUPINE_KEYWORD_PATH.`,
        );
        if (typeof window.api?.wake?.porcupineResume === "function") {
          void window.api.wake.porcupineResume();
        }
        return;
      }

      await startWakeMic();

      if (!kitRef.current && !webSpeechRef.current && attempt < 12 && !stopped && isLeader) {
        retryTimer = setTimeout(() => void boot(attempt + 1), 1500);
      }
    };

    void boot();

    return () => {
      stopped = true;
      if (retryTimer) clearTimeout(retryTimer);
      releaseMic();
    };
  }, [loadConfig, releaseMic, startWakeMic, isLeader]);

  useEffect(() => {
    if (!configReadyRef.current || !enabledRef.current) return;
    if (!isLeader) {
      releaseMic();
      if (porcupineModeRef.current && typeof window.api?.wake?.porcupinePause === "function") {
        void window.api.wake.porcupinePause();
      }
      setStatus("paused");
      setStatusDetail(
        wakeSite() === "overlay"
          ? "Wake word runs in the full app (focus it to listen)"
          : "Microphone held by overlay — focus this window",
      );
      return;
    }
    if (pausedRef.current) return;
    if (porcupineModeRef.current) {
      if (typeof window.api?.wake?.porcupineResume === "function") {
        void window.api.wake.porcupineResume();
      }
      setStatus("listening");
      setStatusDetail(`Say "${porcupineKeywordRef.current}" — Porcupine on-device`);
      return;
    }
    void startWakeMic();
  }, [isLeader, releaseMic, startWakeMic]);

  return { pause, resume, micActive, status, statusDetail };
}
