import { useState } from "react";

type NodeDef = { id: string; label: string; children?: { id: string; label: string }[] };

const ROOTS: NodeDef[] = [
  {
    id: "presence",
    label: "Presence",
    children: [{ id: "composer", label: "Conversation" }],
  },
  {
    id: "memory",
    label: "Memory",
    children: [{ id: "snippets", label: "Recent snippets" }],
  },
  {
    id: "actions",
    label: "Actions",
    children: [
      { id: "workflows", label: "Workflow hints" },
      { id: "automation", label: "Automation" },
    ],
  },
  {
    id: "system",
    label: "System",
    children: [
      { id: "diagnostics", label: "Diagnostics" },
      { id: "wake-roadmap", label: "Voice help" },
    ],
  },
];

type Props = {
  activeLeaf: string;
  onSelectLeaf: (id: string) => void;
  userLabel?: string;
  onOpenSettings: () => void;
  settingsOpen?: boolean;
};

export function BoardTree({ activeLeaf, onSelectLeaf, userLabel = "You", onOpenSettings, settingsOpen }: Props) {
  const [open, setOpen] = useState<Record<string, boolean>>({
    presence: true,
    memory: false,
    actions: false,
    system: false,
  });

  return (
    <nav
      className="no-drag flex w-[152px] shrink-0 flex-col rounded-xl border border-zinc-800/90 bg-zinc-950/80 py-2 pl-2 pr-1 text-[11px] text-zinc-400"
      aria-label="Board"
    >
      <div className="mb-2 shrink-0 border-b border-zinc-800/80 pb-2 pl-0.5 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
        Board
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {ROOTS.map((root) => (
          <div key={root.id} className="select-none">
            <button
              type="button"
              className="flex w-full items-center gap-1 rounded-md py-1 pl-0.5 text-left text-zinc-300 hover:bg-zinc-800/60"
              onClick={() => setOpen((o) => ({ ...o, [root.id]: !o[root.id] }))}
            >
              <span className="text-zinc-600">{open[root.id] ? "▾" : "▸"}</span>
              <span>{root.label}</span>
            </button>
            {open[root.id] && root.children ? (
              <div className="ml-2 border-l border-zinc-800 pl-1.5">
                {root.children.map((ch) => (
                  <button
                    key={ch.id}
                    type="button"
                    onClick={() => onSelectLeaf(ch.id)}
                    className={`mt-0.5 block w-full rounded-md py-1 pl-1 text-left ${
                      activeLeaf === ch.id
                        ? "bg-zinc-800 text-zinc-100"
                        : "text-zinc-500 hover:bg-zinc-800/50 hover:text-zinc-200"
                    }`}
                  >
                    {ch.label}
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        ))}
      </div>

      <div className="mt-auto shrink-0 space-y-1 border-t border-zinc-800/80 pt-2">
        <div className="flex items-center gap-2 rounded-md px-1 py-1.5 text-zinc-300">
          <span
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-zinc-700 text-[10px] font-semibold text-zinc-100"
            aria-hidden
          >
            {userLabel.slice(0, 1).toUpperCase()}
          </span>
          <span className="truncate text-xs">{userLabel}</span>
        </div>
        <button
          type="button"
          onClick={onOpenSettings}
          className={`flex w-full items-center gap-2 rounded-md px-1 py-1.5 text-left transition ${
            settingsOpen ? "bg-zinc-800 text-zinc-100" : "text-zinc-500 hover:bg-zinc-800/60 hover:text-zinc-200"
          }`}
          aria-label="Settings"
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-md border border-zinc-700 text-sm">
            ⚙
          </span>
          <span className="text-xs">Settings</span>
        </button>
      </div>
    </nav>
  );
}
