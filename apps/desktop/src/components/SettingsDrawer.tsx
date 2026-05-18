import { SettingsPanel } from "./SettingsPanel";

type Props = {
  open: boolean;
  onClose: () => void;
};

export function SettingsDrawer({ open, onClose }: Props) {
  if (!open) return null;

  return (
    <div className="no-drag fixed inset-0 z-50 flex items-stretch justify-end bg-black/50 p-3 backdrop-blur-sm">
      <div
        className="flex h-full w-full max-w-md flex-col overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950 shadow-2xl"
        role="dialog"
        aria-label="Settings"
      >
        <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-3">
          <h2 className="text-sm font-medium text-zinc-100">Settings</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md px-2 py-1 text-xs text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
          >
            Done
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          <SettingsPanel />
        </div>
      </div>
    </div>
  );
}
