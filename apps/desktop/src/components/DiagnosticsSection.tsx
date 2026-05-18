import { useCallback, useState } from "react";
import { GlassCard } from "./GlassCard";
import { API_URL } from "../config";

type DiagnosticsPayload = {
  health: { status: string; version: string };
  diagnostics: Record<string, unknown>;
};

/**
 * Lightweight connectivity checks for beginners (API + Ollama reachability).
 *
 * WHY IPC: keeps privileged fetches centralized in the main process while the
 * renderer stays sandboxed.
 */
export function DiagnosticsSection() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DiagnosticsPayload | null>(null);

  const run = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const payload = (await window.api.diagnostics.run()) as DiagnosticsPayload;
      setResult(payload);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unknown error";
      setError(msg);
      setResult(null);
    } finally {
      setBusy(false);
    }
  }, []);

  return (
    <GlassCard title="Diagnostics" className="space-y-3 text-sm">
      <div className="text-xs text-slate-400">
        <div>
          <span className="uppercase tracking-wide text-slate-500">Renderer API URL</span>
          <div className="mt-1 break-all font-mono text-[11px] text-slate-200">{API_URL}</div>
        </div>
      </div>
      <button
        type="button"
        disabled={busy}
        onClick={() => void run()}
        className="w-full rounded-lg bg-white/10 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:bg-white/20 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {busy ? "Running checks…" : "Run connectivity checks"}
      </button>
      {error ? <div className="text-xs text-rose-300">Error: {error}</div> : null}
      {result ? (
        <pre className="max-h-56 overflow-auto rounded-lg border border-white/10 bg-black/40 p-2 text-[11px] leading-snug text-slate-200">
          {JSON.stringify(result, null, 2)}
        </pre>
      ) : (
        <p className="text-[11px] leading-snug text-slate-500">
          Calls <span className="font-mono text-slate-300">/health</span> and{" "}
          <span className="font-mono text-slate-300">/diagnostics</span> via the Electron main process. No secrets are
          returned — only reachability flags and safe metadata.
        </p>
      )}
    </GlassCard>
  );
}
