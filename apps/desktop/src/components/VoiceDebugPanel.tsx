import { useEffect, useMemo, useState } from "react";

import { DEBUG_OMNIBOARD } from "../config";
import type { VoiceDebugEntry } from "../lib/voiceDebug";

const MAX_ENTRIES = 80;

function formatClock(ts: number): string {
  return new Date(ts).toLocaleTimeString([], { hour12: false });
}

export function VoiceDebugPanel() {
  const [entries, setEntries] = useState<VoiceDebugEntry[]>([]);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    if (!DEBUG_OMNIBOARD) return;
    const onDebug = (e: Event) => {
      const ce = e as CustomEvent<VoiceDebugEntry>;
      const entry = ce.detail;
      if (!entry) return;
      setEntries((prev) => {
        const next = [...prev, entry];
        return next.slice(-MAX_ENTRIES);
      });
    };
    window.addEventListener("omniboard-voice-debug", onDebug as EventListener);
    return () => window.removeEventListener("omniboard-voice-debug", onDebug as EventListener);
  }, []);

  const latest = useMemo(() => entries.slice(-24).reverse(), [entries]);

  if (!DEBUG_OMNIBOARD) return null;

  return (
    <div className="no-drag absolute bottom-3 right-3 z-30 w-[360px] rounded-lg border border-zinc-700/80 bg-black/75 text-[10px] text-zinc-200 shadow-lg backdrop-blur-sm">
      <div className="flex items-center justify-between border-b border-zinc-700/70 px-2 py-1.5">
        <div className="font-medium uppercase tracking-wide text-zinc-300">Voice Debug</div>
        <div className="flex items-center gap-2">
          <span className="text-zinc-500">{entries.length} events</span>
          <button
            type="button"
            className="rounded border border-zinc-700 px-1.5 py-0.5 text-zinc-300 hover:text-white"
            onClick={() => setEntries([])}
          >
            Clear
          </button>
          <button
            type="button"
            className="rounded border border-zinc-700 px-1.5 py-0.5 text-zinc-300 hover:text-white"
            onClick={() => setOpen((v) => !v)}
          >
            {open ? "Hide" : "Show"}
          </button>
        </div>
      </div>
      {open ? (
        <div className="max-h-56 overflow-auto p-2 font-mono leading-snug">
          {latest.length ? (
            latest.map((entry, idx) => (
              <div key={`${entry.ts}-${entry.scope}-${entry.event}-${idx}`} className="mb-1.5">
                <div className="text-zinc-400">
                  {formatClock(entry.ts)} {entry.scope}::{entry.event}
                </div>
                <div className="break-words text-zinc-200">{JSON.stringify(entry.data)}</div>
              </div>
            ))
          ) : (
            <div className="text-zinc-500">Waiting for voice events…</div>
          )}
        </div>
      ) : null}
    </div>
  );
}
