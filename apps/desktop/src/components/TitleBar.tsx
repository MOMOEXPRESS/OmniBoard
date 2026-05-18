/**
 * Frameless window controls with a draggable title strip.
 *
 * WHY split component: keeps accessibility tweaks (focus rings, labels) local.
 */
export function TitleBar(props: { activityLine?: string; systemStatus?: string }) {
  const line = props.activityLine?.trim();
  const sys = props.systemStatus?.trim();
  return (
    <div className="drag-region flex items-center justify-between rounded-xl border border-white/[0.08] bg-white/[0.03] px-3 py-2">
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <div className="font-mono text-[11px] font-medium uppercase tracking-[0.22em] text-slate-200">Omniboard</div>
        {line ? <div className="truncate font-mono text-[10px] text-slate-500">{line}</div> : null}
        {sys ? <div className="truncate font-mono text-[10px] text-emerald-300/85">{sys}</div> : null}
      </div>
      <div className="no-drag flex gap-2">
        <button
          type="button"
          className="no-drag rounded-md border border-white/[0.08] px-2 py-1 font-mono text-xs text-slate-300 transition hover:border-white/20 hover:text-white"
          onClick={() => void window.api.window.minimize()}
        >
          —
        </button>
        <button
          type="button"
          className="no-drag rounded-md border border-white/[0.08] px-2 py-1 font-mono text-xs text-slate-400 transition hover:border-rose-400/45 hover:text-rose-100"
          onClick={() => void window.api.window.close()}
        >
          ✕
        </button>
      </div>
    </div>
  );
}
