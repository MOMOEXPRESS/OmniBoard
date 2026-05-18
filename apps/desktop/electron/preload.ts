/**
 * Preload script — the only bridge between the isolated renderer and Node.
 *
 * WHY contextBridge: exposes a narrow `window.api` instead of `nodeIntegration`,
 * which would let any XSS execute arbitrary system commands.
 */

import { contextBridge, ipcRenderer } from "electron";

declare const __OMNIBOARD_API_URL__: string;
declare const __DEBUG_OMNIBOARD__: boolean | undefined;

const API_URL = typeof __OMNIBOARD_API_URL__ !== "undefined" ? __OMNIBOARD_API_URL__ : "http://127.0.0.1:8765";

const DEBUG = typeof __DEBUG_OMNIBOARD__ !== "undefined" ? Boolean(__DEBUG_OMNIBOARD__) : false;

function dbg(...args: unknown[]) {
  if (!DEBUG) return;
  void console.log("[omniboard:preload]", new Date().toISOString(), ...args);
}

let activeAudio: HTMLAudioElement | null = null;
let activeUrl: string | null = null;
let speakGen = 0;

function cancelSpeak() {
  speakGen += 1;
  if (activeAudio) {
    try {
      activeAudio.pause();
      activeAudio.src = "";
    } catch {
      /* ignore */
    }
    activeAudio = null;
  }
  if (activeUrl) {
    URL.revokeObjectURL(activeUrl);
    activeUrl = null;
  }
}

async function speakText(text: string) {
  const gen = ++speakGen;
  cancelSpeak();
  const res = await fetch(`${API_URL}/voice/speak`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: text.slice(0, 4000) }),
  });
  if (!res.ok) {
    const t = await res.text();
    dbg("tts failed", res.status, t.slice(0, 200));
    throw new Error(t || `HTTP ${res.status}`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  activeUrl = url;
  try {
    const audio = new Audio(url);
    activeAudio = audio;
    await audio.play();
    await new Promise<void>((resolve, reject) => {
      audio.onended = () => resolve();
      audio.onerror = () => reject(new Error("playback failed"));
    });
  } finally {
    if (gen === speakGen) {
      cancelSpeak();
    }
  }
}

contextBridge.exposeInMainWorld("api", {
  chat: {
    send: (body: { messages: { role: string; content: string }[]; model?: string }) =>
      ipcRenderer.invoke("chat:send", { ...body, stream: false }),
  },
  voice: {
    /** macOS system mic prompt + status (call before getUserMedia in overlay). */
    ensureMicAccess: () =>
      ipcRenderer.invoke("voice:ensureMicAccess") as Promise<{ granted: boolean; status: string }>,
    retryMicAccess: () =>
      ipcRenderer.invoke("voice:retryMicAccess") as Promise<{ granted: boolean; status: string }>,
    openSystemMicSettings: () => ipcRenderer.invoke("voice:openSystemMicSettings") as Promise<boolean>,
    /**
     * Upload a recorded blob directly from the preload context.
     *
     * WHY fetch here: avoids marshalling large ArrayBuffers through ipcMain while
     * still keeping the renderer `nodeIntegration: false`.
     */
    async sendBlob(blob: Blob, name: string) {
      const form = new FormData();
      form.append("audio", blob, name || "clip.webm");
      dbg("voice upload", name || "clip.webm", blob.size);
      const res = await fetch(`${API_URL}/voice/transcribe`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        const text = await res.text();
        dbg("voice upload failed", res.status, text.slice(0, 500));
        throw new Error(text || `HTTP ${res.status}`);
      }
      return res.json() as Promise<{ text: string; language?: string | null }>;
    },
    /** Local TTS — plays returned WAV in renderer. */
    cancelSpeak,
    speak: speakText,

    onLeaderChange(handler: (isLeader: boolean) => void) {
      const listener = (_ev: Electron.IpcRendererEvent, isLeader: boolean) => handler(Boolean(isLeader));
      ipcRenderer.on("omniboard:voice-leader", listener);
      return () => ipcRenderer.removeListener("omniboard:voice-leader", listener);
    },

    onActivate(handler: () => void) {
      const listener = () => handler();
      ipcRenderer.on("omniboard:voice-activate", listener);
      return () => ipcRenderer.removeListener("omniboard:voice-activate", listener);
    },

    delegateActivate: () => ipcRenderer.invoke("voice:delegateActivate") as Promise<boolean>,

    isMainLeader: () => ipcRenderer.invoke("voice:isMainLeader") as Promise<boolean>,
  },
  conversations: {
    list: () =>
      fetch(`${API_URL}/conversations`).then((r) => {
        if (!r.ok) throw new Error(r.statusText);
        return r.json();
      }),
    create: (title = "New chat") =>
      fetch(`${API_URL}/conversations`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
      }).then(async (r) => {
        if (!r.ok) throw new Error(await r.text());
        return r.json();
      }),
    getActive: () => ipcRenderer.invoke("conversation:getActive") as Promise<string | null>,
    setActive: (conversationId: string | null) =>
      ipcRenderer.invoke("conversation:setActive", conversationId) as Promise<boolean>,
    onActiveChange: (handler: (conversationId: string | null) => void) => {
      const listener = (_ev: Electron.IpcRendererEvent, id: string | null) =>
        handler(typeof id === "string" ? id : null);
      ipcRenderer.on("omniboard:conversation-active", listener);
      return () => ipcRenderer.removeListener("omniboard:conversation-active", listener);
    },
  },
  settings: {
    get: (key: string) => ipcRenderer.invoke("settings:get", key),
    set: (key: string, value: string) => ipcRenderer.invoke("settings:set", { key, value }),
  },
  window: {
    minimize: () => ipcRenderer.invoke("window:minimize"),
    close: () => ipcRenderer.invoke("window:close"),
    dragMove: () => ipcRenderer.invoke("window:dragMove"),
    show: () => ipcRenderer.invoke("window:show"),
    hide: () => ipcRenderer.invoke("window:hide"),
    toggle: () => ipcRenderer.invoke("window:toggle"),
  },
  overlay: {
    show: () => ipcRenderer.invoke("overlay:show"),
    hide: () => ipcRenderer.invoke("overlay:hide"),
    toggle: () => ipcRenderer.invoke("overlay:toggle"),
    reportPhase: (phase: string) => ipcRenderer.invoke("overlay:reportPhase", phase),
  },
  shell: {
    openExternal: (url: string) => ipcRenderer.invoke("shell:openExternal", url),
  },
  diagnostics: {
    run: () => ipcRenderer.invoke("diagnostics:run"),
  },
  desktop: {
    restart: () => ipcRenderer.invoke("desktop:restart"),
  },
  wake: {
    /** Main window focused — resume always-on wake listener. */
    onResume: (handler: () => void) => {
      const listener = () => handler();
      ipcRenderer.on("omniboard:wake-resume", listener);
      return () => ipcRenderer.removeListener("omniboard:wake-resume", listener);
    },
    /** Overlay should not hold the wake mic while main app is active. */
    onYield: (handler: () => void) => {
      const listener = () => handler();
      ipcRenderer.on("omniboard:wake-yield", listener);
      return () => ipcRenderer.removeListener("omniboard:wake-yield", listener);
    },
    onOverlayDismiss: (handler: () => void) => {
      const listener = () => handler();
      ipcRenderer.on("omniboard:overlay-dismiss", listener);
      return () => ipcRenderer.removeListener("omniboard:overlay-dismiss", listener);
    },
    /** Picovoice Porcupine detected the wake keyword (main process). */
    onPorcupineWake: (handler: () => void) => {
      const listener = () => handler();
      ipcRenderer.on("omniboard:porcupine-wake", listener);
      return () => ipcRenderer.removeListener("omniboard:porcupine-wake", listener);
    },
    porcupineStatus: () =>
      ipcRenderer.invoke("porcupine:status") as Promise<{
        available: boolean;
        running: boolean;
        paused: boolean;
        engine: "porcupine" | "legacy";
        keyword: string;
        error?: string;
      }>,
    porcupinePause: () => ipcRenderer.invoke("porcupine:pause") as Promise<boolean>,
    porcupineResume: () => ipcRenderer.invoke("porcupine:resume") as Promise<boolean>,
  },
});
