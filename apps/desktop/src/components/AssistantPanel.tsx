import { useEffect, useRef, useState } from "react";
import { TitleBar } from "./TitleBar";
import { VoiceFirstPanel } from "./VoiceFirstPanel";
import { SettingsDrawer } from "./SettingsDrawer";
import { CommandPalette } from "./CommandPalette";
import { BoardTree } from "./BoardTree";
import { API_URL } from "../config";

export function AssistantPanel() {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [systemStatus, setSystemStatus] = useState<string>("");
  const [toast, setToast] = useState<string | null>(null);
  const [activeLeaf, setActiveLeaf] = useState<string>("composer");
  const [memoryPeek, setMemoryPeek] = useState<string[]>([]);
  const lastWorkflowRef = useRef<string | null>(null);

  useEffect(() => {
    if (activeLeaf !== "snippets") return;
    let cancelled = false;
    void (async () => {
      try {
        const res = await fetch(`${API_URL}/memory/recent?limit=6`);
        if (!res.ok) return;
        const rows = (await res.json()) as Array<{ document?: string }>;
        if (!cancelled) setMemoryPeek(rows.map((r) => (r.document || "").slice(0, 120)).filter(Boolean));
      } catch {
        if (!cancelled) setMemoryPeek([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [activeLeaf]);

  useEffect(() => {
    const onToast = (e: Event) => {
      const ce = e as CustomEvent<{ message?: string }>;
      setToast(ce.detail?.message ?? "Notice");
      window.setTimeout(() => setToast(null), 4500);
    };
    window.addEventListener("omniboard-toast", onToast as EventListener);
    return () => window.removeEventListener("omniboard-toast", onToast as EventListener);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function pollDiag() {
      try {
        const res = await fetch(`${API_URL}/diagnostics`);
        if (!res.ok) return;
        const body = (await res.json()) as { ollama?: { reachable?: boolean } };
        if (!cancelled) setSystemStatus(body.ollama?.reachable ? "Ollama connected" : "Ollama offline");
      } catch {
        /* ignore */
      }
    }
    void pollDiag();
    const id = window.setInterval(pollDiag, 20000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const commands = [
    { id: "composer", label: "Conversation", shortcut: "", run: () => setActiveLeaf("composer") },
    { id: "settings", label: "Settings", shortcut: "", run: () => setSettingsOpen(true) },
    { id: "summon", label: "Focus window", shortcut: "", run: () => void window.api.window.show() },
  ];

  const showConversation = activeLeaf === "composer";

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-[#09090b]">
      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} commands={commands} />
      {toast ? (
        <div className="pointer-events-none fixed bottom-4 left-1/2 z-40 max-w-sm -translate-x-1/2 rounded-lg border border-zinc-700 bg-zinc-900 px-4 py-2 text-center text-xs text-zinc-200">
          {toast}
        </div>
      ) : null}

      <div className="flex min-h-0 flex-1">
        {!showConversation ? (
          <BoardTree
            activeLeaf={activeLeaf}
            onSelectLeaf={setActiveLeaf}
            userLabel="You"
            onOpenSettings={() => setSettingsOpen(true)}
            settingsOpen={settingsOpen}
          />
        ) : null}

        <div className="flex min-w-0 flex-1 flex-col">
          {!showConversation ? <TitleBar systemStatus={systemStatus} /> : null}

          <div className="no-drag min-h-0 flex-1 overflow-hidden">
            {showConversation ? <VoiceFirstPanel /> : null}

            {activeLeaf === "snippets" ? (
              <div className="space-y-2 p-2 text-sm text-zinc-400">
                <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">Memory</p>
                {memoryPeek.length ? (
                  <ul className="space-y-2">
                    {memoryPeek.map((line, i) => (
                      <li key={i} className="rounded-md bg-zinc-900/80 px-2 py-1.5 text-xs leading-snug">
                        {line}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-zinc-500">No snippets yet.</p>
                )}
              </div>
            ) : null}

            {activeLeaf === "wake-roadmap" ? (
              <p className="p-2 text-sm text-zinc-400">
                Say <strong className="text-amber-300">wake up</strong> (mic stays on). Then speak your command — or tap the orb. Say{" "}
                <strong className="text-amber-300">goodbye</strong> to stop.
              </p>
            ) : null}

            {activeLeaf === "automation" || activeLeaf === "workflows" || activeLeaf === "diagnostics" ? (
              <p className="p-2 text-center text-sm text-zinc-500">
                {activeLeaf === "automation"
                  ? "Configure allow-listed apps in .env."
                  : activeLeaf === "workflows"
                    ? "Workflow hints appear as toasts."
                    : "Ollama status is in the title bar."}
              </p>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
