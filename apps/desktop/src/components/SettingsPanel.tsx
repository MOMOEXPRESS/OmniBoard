import { useEffect, useState } from "react";
import { DiagnosticsSection } from "./DiagnosticsSection";
import { GlassCard } from "./GlassCard";
import { API_URL } from "../config";

type MemorySnippet = { id: string; document: string; metadata?: Record<string, unknown> };

function triState(initial: boolean) {
  return initial ? "true" : "false";
}

async function exportLocal() {
  const res = await fetch(`${API_URL}/settings/local-data/export`);
  if (!res.ok) {
    window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: `Export failed (${res.status})` } }));
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "omniboard-local-export.zip";
  a.click();
  URL.revokeObjectURL(url);
  window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: "Export downloaded" } }));
}

async function deleteLocal() {
  const ok = window.confirm(
    "Delete local Chroma memories, observation rows, workflow suggestions, context rows, and connector permissions on this machine?",
  );
  if (!ok) return;
  const res = await fetch(`${API_URL}/settings/local-data/delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: "DELETE_LOCAL_DATA" }),
  });
  if (!res.ok) {
    window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: `Delete failed (${res.status})` } }));
    return;
  }
  window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: "Local data cleared" } }));
}

function MemoryPreview() {
  const [items, setItems] = useState<MemorySnippet[]>([]);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    void (async () => {
      try {
        const res = await fetch(`${API_URL}/memory/recent?limit=10`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        setItems((await res.json()) as MemorySnippet[]);
        setErr(null);
      } catch (e) {
        setErr(e instanceof Error ? e.message : "failed");
      }
    })();
  }, []);
  return (
    <div className="rounded-lg border border-white/10 bg-black/20 p-3 text-xs text-slate-200">
      <div className="text-[11px] uppercase tracking-wide text-slate-400">Recent memory snippets (Chroma)</div>
      {err ? <div className="mt-2 text-[11px] text-rose-300">Could not load: {err}</div> : null}
      <ul className="mt-2 max-h-40 space-y-2 overflow-auto text-[11px] leading-snug text-slate-300">
        {items.length === 0 && !err ? <li className="text-slate-500">No snippets stored yet.</li> : null}
        {items.map((m) => (
          <li key={m.id} className="border-b border-white/5 pb-2 last:border-0">
            <div className="font-mono text-[10px] text-slate-500">{m.id.slice(0, 8)}…</div>
            <div className="whitespace-pre-wrap text-slate-200">{m.document}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Persists keys in SQLite via the FastAPI settings router and mirrors a few Electron hints.
 */
export function SettingsPanel() {
  const [model, setModel] = useState("llama3.2");
  const [allowed, setAllowed] = useState("echo,python3,xdg-open");
  const [liveVoice, setLiveVoice] = useState(false);
  const [observation, setObservation] = useState(false);
  const [frontmostApp, setFrontmostApp] = useState(false);
  const [connectorsMaster, setConnectorsMaster] = useState(false);
  const [startMin, setStartMin] = useState(false);
  const [openAtLogin, setOpenAtLogin] = useState(false);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      const m = await window.api.settings.get("ui.model");
      if (m?.value) setModel(m.value);
      const a = await window.api.settings.get("automation.allowed_actions");
      if (a?.value) setAllowed(a.value);
      const lv = await window.api.settings.get("feature.live_voice");
      setLiveVoice(lv?.value === "true");
      const ob = await window.api.settings.get("feature.observation");
      setObservation(ob?.value === "true");
      const fo = await window.api.settings.get("observation.frontmost_app");
      setFrontmostApp(fo?.value === "true");
      const cm = await window.api.settings.get("feature.connectors_master");
      setConnectorsMaster(cm?.value === "true");
      const sm = await window.api.settings.get("ui.start_minimized");
      setStartMin(sm?.value === "true");
      const oal = await window.api.settings.get("ui.open_at_login");
      setOpenAtLogin(oal?.value === "true");
    })();
  }, []);

  async function save() {
    setStatus("Saving...");
    try {
      await window.api.settings.set("ui.model", model);
      await window.api.settings.set("automation.allowed_actions", allowed);
      await window.api.settings.set("feature.live_voice", triState(liveVoice));
      await window.api.settings.set("feature.observation", triState(observation));
      await window.api.settings.set("observation.frontmost_app", triState(frontmostApp));
      await window.api.settings.set("feature.connectors_master", triState(connectorsMaster));
      await window.api.settings.set("ui.start_minimized", triState(startMin));
      await window.api.settings.set("ui.open_at_login", triState(openAtLogin));
      setStatus("Saved");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unknown error";
      setStatus(`Error: ${msg}`);
      window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: msg } }));
    }
  }

  return (
    <GlassCard title="Settings" className="space-y-3 text-sm">
      <label className="block space-y-1">
        <span className="text-xs uppercase tracking-wide text-slate-400">Default model hint (UI only)</span>
        <input
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="w-full rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-sm text-white outline-none focus:ring focus:ring-neon-cyan/40"
        />
      </label>
      <label className="block space-y-1">
        <span className="text-xs uppercase tracking-wide text-slate-400">Automation allow-list (UI mirror)</span>
        <textarea
          value={allowed}
          onChange={(e) => setAllowed(e.target.value)}
          rows={3}
          className="w-full rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-xs text-white outline-none focus:ring focus:ring-neon-cyan/40"
        />
      </label>

      <div className="space-y-2 rounded-lg border border-white/10 bg-black/20 p-3 text-xs text-slate-300">
        <div className="text-[11px] uppercase tracking-wide text-slate-400">Privacy &amp; integrations</div>
        <ToggleRow
          label="Live voice slices (shows controls in Voice panel)"
          checked={liveVoice}
          onChange={setLiveVoice}
        />
        <ToggleRow
          label="Observation log (requires OMNIBOARD_OBSERVATION_ENABLED on API)"
          checked={observation}
          onChange={setObservation}
        />
        <ToggleRow
          label="Frontmost app name (macOS-only; polls System Events via short osascript)"
          checked={frontmostApp}
          onChange={setFrontmostApp}
        />
        <ToggleRow
          label="Connectors master (must be on before /connectors/execute; per-connector permission still required)"
          checked={connectorsMaster}
          onChange={setConnectorsMaster}
        />
        <ToggleRow label="Start minimized / hidden" checked={startMin} onChange={setStartMin} />
        <ToggleRow label="Open at login (Electron reads this key on startup)" checked={openAtLogin} onChange={setOpenAtLogin} />
      </div>

      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => void save()}
          className="rounded-lg bg-white/10 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:bg-white/20"
        >
          Save locally
        </button>
        <button
          type="button"
          className="no-drag text-xs text-neon-cyan underline-offset-4 hover:underline"
          onClick={() => void window.api.shell.openExternal(`${API_URL}/docs`)}
        >
          Open API docs
        </button>
      </div>
      {status ? <div className="text-xs text-slate-300">{status}</div> : null}
      <MemoryPreview />
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-white transition hover:border-neon-cyan/40"
          onClick={() => void exportLocal()}
        >
          Export local data
        </button>
        <button
          type="button"
          className="rounded-lg border border-rose-500/30 bg-black/30 px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-rose-100 transition hover:border-rose-400"
          onClick={() => void deleteLocal()}
        >
          Delete local data
        </button>
        <button
          type="button"
          className="rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-white transition hover:border-neon-cyan/40"
          onClick={() => void window.api.desktop.restart()}
        >
          Restart app
        </button>
      </div>
      <p className="text-[11px] leading-snug text-slate-500">
        Server-side automation still reads `OMNIBOARD_AUTOMATION_ALLOWED_COMMANDS` from the backend `.env`. This panel stores
        UI preferences in SQLite; Electron reads `ui.start_minimized` / `ui.open_at_login` on launch.
      </p>
      <DiagnosticsSection />
    </GlassCard>
  );
}

function ToggleRow(props: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-2">
      <span>{props.label}</span>
      <input type="checkbox" checked={props.checked} onChange={(e) => props.onChange(e.target.checked)} className="h-4 w-4 accent-neon-cyan" />
    </label>
  );
}
