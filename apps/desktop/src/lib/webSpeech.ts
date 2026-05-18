/**
 * Web Speech API input — same pattern as ethanplusai/jarvis frontend/src/voice.ts
 */

export type WebSpeechInput = {
  start: () => void;
  stop: () => void;
  pause: () => void;
  resume: () => void;
};

type Handlers = {
  onInterim: (text: string) => void;
  onFinal: (text: string) => void;
  onError: (message: string) => void;
};

export function webSpeechAvailable(): boolean {
  const W = window as Window & {
    SpeechRecognition?: typeof SpeechRecognition;
    webkitSpeechRecognition?: typeof SpeechRecognition;
  };
  return Boolean(W.SpeechRecognition ?? W.webkitSpeechRecognition);
}

export function createWebSpeechInput(handlers: Handlers): WebSpeechInput | null {
  const W = window as Window & {
    SpeechRecognition?: typeof SpeechRecognition;
    webkitSpeechRecognition?: typeof SpeechRecognition;
  };
  const SR = W.SpeechRecognition ?? W.webkitSpeechRecognition;
  if (!SR) return null;

  const recognition = new SR();
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.lang = "en-US";

  let shouldListen = false;
  let paused = false;

  recognition.onresult = (event: SpeechRecognitionEvent) => {
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      const result = event.results[i];
      const text = (result[0]?.transcript ?? "").trim();
      if (!text) continue;
      if (result.isFinal) {
        handlers.onFinal(text);
      } else {
        interim += text;
      }
    }
    if (interim.trim()) handlers.onInterim(interim.trim());
  };

  recognition.onend = () => {
    if (shouldListen && !paused) {
      try {
        recognition.start();
      } catch {
        /* already started */
      }
    }
  };

  recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
    if (event.error === "not-allowed" || event.error === "service-not-allowed") {
      handlers.onError("Speech recognition blocked — allow microphone in System Settings");
      shouldListen = false;
    } else if (event.error === "no-speech" || event.error === "aborted") {
      return;
    } else {
      console.warn("[omniboard:webspeech]", event.error);
    }
  };

  const start = () => {
    shouldListen = true;
    paused = false;
    try {
      recognition.start();
    } catch {
      /* already started */
    }
  };

  const stop = () => {
    shouldListen = false;
    paused = false;
    try {
      recognition.stop();
    } catch {
      /* ignore */
    }
  };

  const pause = () => {
    paused = true;
    try {
      recognition.stop();
    } catch {
      /* ignore */
    }
  };

  const resume = () => {
    paused = false;
    if (shouldListen) start();
  };

  return { start, stop, pause, resume };
}
