export {};

declare global {
  interface Window {
    api: {
      chat: {
        send: (body: {
          messages: { role: "system" | "user" | "assistant"; content: string }[];
          model?: string;
        }) => Promise<{ content: string }>;
      };
      voice: {
        ensureMicAccess: () => Promise<{ granted: boolean; status: string }>;
        retryMicAccess: () => Promise<{ granted: boolean; status: string }>;
        openSystemMicSettings: () => Promise<boolean>;
        sendBlob: (blob: Blob, name: string) => Promise<{ text: string; language?: string | null }>;
        speak: (text: string) => Promise<void>;
        cancelSpeak: () => void;
        onLeaderChange: (handler: (isLeader: boolean) => void) => () => void;
        onActivate: (handler: () => void) => () => void;
        delegateActivate: () => Promise<boolean>;
        isMainLeader: () => Promise<boolean>;
      };
      conversations: {
        list: () => Promise<Array<{ id: string; title: string }>>;
        create: (title?: string) => Promise<{ id: string; title: string }>;
        getActive: () => Promise<string | null>;
        setActive: (conversationId: string | null) => Promise<boolean>;
        onActiveChange: (handler: (conversationId: string | null) => void) => () => void;
      };
      settings: {
        get: (key: string) => Promise<{ key: string; value: string } | null>;
        set: (key: string, value: string) => Promise<boolean>;
      };
      window: {
        minimize: () => Promise<void>;
        close: () => Promise<void>;
        dragMove: () => Promise<boolean>;
        show: () => Promise<boolean>;
        hide: () => Promise<boolean>;
        toggle: () => Promise<boolean>;
      };
      overlay: {
        show: () => Promise<boolean>;
        hide: () => Promise<boolean>;
        toggle: () => Promise<boolean>;
        reportPhase: (phase: "idle" | "listening" | "working") => Promise<boolean>;
      };
      shell: {
        openExternal: (url: string) => Promise<boolean>;
      };
      diagnostics: {
        run: () => Promise<unknown>;
      };
      desktop: {
        restart: () => Promise<boolean>;
      };
      wake: {
        onResume: (handler: () => void) => () => void;
        onYield: (handler: () => void) => () => void;
        onOverlayDismiss: (handler: () => void) => () => void;
        onPorcupineWake?: (handler: () => void) => () => void;
        porcupineStatus?: () => Promise<{
          available: boolean;
          running: boolean;
          paused: boolean;
          engine: "porcupine" | "legacy";
          keyword: string;
          error?: string;
        }>;
        porcupinePause?: () => Promise<boolean>;
        porcupineResume?: () => Promise<boolean>;
      };
    };
  }
}
