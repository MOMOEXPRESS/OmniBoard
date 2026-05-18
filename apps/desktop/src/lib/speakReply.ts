/** Speak assistant replies — API TTS (macOS `say` / Piper) with browser fallback. */

let speakQueue: Promise<void> = Promise.resolve();
let speechActiveCount = 0;

/** True while TTS is playing (hands-free should not treat silence as mic fault). */
export function isSpeechActive(): boolean {
  return speechActiveCount > 0;
}

function webSpeechSpeak(text: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const synth = window.speechSynthesis;
    if (!synth) {
      reject(new Error("speechSynthesis unavailable"));
      return;
    }
    const u = new SpeechSynthesisUtterance(text.slice(0, 4000));
    u.lang = "en-US";
    u.rate = 1;
    u.onend = () => resolve();
    u.onerror = () => reject(new Error("speechSynthesis error"));
    synth.cancel();
    synth.speak(u);
  });
}

const SPEAK_TIMEOUT_MS = 90_000;

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(`${label} timed out`)), ms);
    promise.then(
      (v) => {
        window.clearTimeout(timer);
        resolve(v);
      },
      (e) => {
        window.clearTimeout(timer);
        reject(e);
      },
    );
  });
}

export async function speakReply(text: string): Promise<void> {
  const clean = text.trim();
  if (!clean) return;
  speechActiveCount += 1;
  try {
    try {
      await withTimeout(
        window.api.voice.speak(clean.slice(0, 4000)),
        SPEAK_TIMEOUT_MS,
        "Speech",
      );
    } catch {
      await withTimeout(webSpeechSpeak(clean), SPEAK_TIMEOUT_MS, "Speech");
    }
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Voice playback failed";
    window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: msg } }));
  } finally {
    speechActiveCount = Math.max(0, speechActiveCount - 1);
  }
}

/** Queue utterances so sentence-by-sentence speech does not overlap. */
export function enqueueSpeak(text: string): Promise<void> {
  const clean = text.trim();
  if (!clean) return speakQueue;
  speakQueue = speakQueue.then(() => speakReply(clean));
  return speakQueue;
}

/** Feed streaming assistant text; speaks each completed sentence. */
export function createStreamingSpeaker() {
  let cursor = 0;
  let buffer = "";

  return {
    feed(fullText: string) {
      buffer = fullText;
      for (;;) {
        const tail = buffer.slice(cursor);
        const m = tail.match(/(.+?[.!?])(?:\s+|$)/);
        if (!m || m.index !== 0) break;
        const sentence = m[1].trim();
        cursor += m[0].length;
        if (sentence.length > 2) void enqueueSpeak(sentence);
      }
    },
    flush() {
      const rest = buffer.slice(cursor).trim();
      cursor = buffer.length;
      if (rest.length > 1) void enqueueSpeak(rest);
    },
    reset() {
      cursor = 0;
      buffer = "";
    },
  };
}

/** Stop in-flight TTS (Electron Audio + browser synth) and drain the speak queue. */
export function cancelSpeech() {
  window.speechSynthesis?.cancel();
  if (typeof window.api?.voice?.cancelSpeak === "function") {
    void window.api.voice.cancelSpeak();
  }
  speakQueue = Promise.resolve();
  speechActiveCount = 0;
}

/** Wait until queued speech finishes (for hands-free resume). */
export function awaitSpeakQueue(): Promise<void> {
  return speakQueue;
}
