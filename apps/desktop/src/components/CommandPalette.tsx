import { useEffect, useMemo, useState } from "react";

type Command = { id: string; label: string; shortcut?: string; run: () => void };

type Props = {
  open: boolean;
  onClose: () => void;
  commands: Command[];
};

/**
 * Minimal command palette — CSS + keyboard only (no extra UI kit).
 */
export function CommandPalette({ open, onClose, commands }: Props) {
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter((c) => c.label.toLowerCase().includes(q) || c.id.toLowerCase().includes(q));
  }, [commands, query]);

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-24" role="dialog" aria-modal="true">
      <div className="no-drag w-full max-w-md rounded-2xl border border-white/10 bg-slate-950/95 p-3 shadow-glow backdrop-blur-xl">
        <input
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Type a command…"
          className="mb-2 w-full rounded-lg border border-white/10 bg-black/40 px-3 py-2 text-sm text-white outline-none focus:ring focus:ring-neon-cyan/30"
        />
        <ul className="max-h-64 space-y-1 overflow-y-auto text-sm">
          {filtered.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                className="flex w-full items-center justify-between rounded-lg px-2 py-2 text-left text-slate-100 hover:bg-white/10"
                onClick={() => {
                  c.run();
                  onClose();
                }}
              >
                <span>{c.label}</span>
                {c.shortcut ? <span className="text-[10px] text-slate-500">{c.shortcut}</span> : null}
              </button>
            </li>
          ))}
        </ul>
        <div className="mt-2 text-[10px] text-slate-500">⌘K to toggle · Esc to close</div>
      </div>
    </div>
  );
}
