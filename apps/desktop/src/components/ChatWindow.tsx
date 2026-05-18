import { useEffect, useRef, useState } from "react";
import { GlassCard } from "./GlassCard";

type ChatMessage = { role: "user" | "assistant"; content: string };

/**
 * Minimal chat surface wired to `window.api.chat` (IPC → FastAPI → Ollama).
 */
export function ChatWindow() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: "assistant", content: "Ask anything — replies are generated locally via Ollama through the FastAPI proxy." },
  ]);
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    const trimmed = input.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setInput("");
    setMessages((m) => [...m, { role: "user", content: trimmed }]);
    try {
      const payload = {
        messages: [
          { role: "system" as const, content: "You are Omniboard, a concise local assistant." },
          ...messages.map((x) => ({ role: x.role, content: x.content })),
          { role: "user" as const, content: trimmed },
        ],
      };
      const res = await window.api.chat.send(payload);
      setMessages((m) => [...m, { role: "assistant", content: res.content || "(empty response)" }]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unknown error";
      setMessages((m) => [...m, { role: "assistant", content: `Error: ${msg}` }]);
      window.dispatchEvent(new CustomEvent("omniboard-toast", { detail: { message: msg } }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <GlassCard title="Composer" className="flex max-h-[min(360px,42vh)] min-h-[200px] flex-col gap-3">
      <div className="flex-1 space-y-2 overflow-y-auto pr-1 text-sm leading-relaxed">
        {messages.map((m, idx) => (
          <div
            key={`${idx}-${m.role}`}
            className={`rounded-lg border px-3 py-2 ${
              m.role === "user"
                ? "border-neon-cyan/30 bg-cyan-500/5 text-slate-100"
                : "border-white/10 bg-white/5 text-slate-200"
            }`}
          >
            <div className="text-[10px] uppercase tracking-wide text-slate-400">{m.role}</div>
            <div className="whitespace-pre-wrap">{m.content}</div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
      <div className="no-drag flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void send()}
          placeholder="Message your model..."
          className="flex-1 rounded-lg border border-white/10 bg-black/30 px-3 py-2 text-sm text-white outline-none ring-neon-cyan/40 transition focus:ring"
        />
        <button
          type="button"
          disabled={busy}
          onClick={() => void send()}
          className="rounded-lg bg-gradient-to-r from-neon-cyan/80 to-neon-violet/80 px-4 py-2 text-sm font-semibold text-slate-950 shadow-glow transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "..." : "Send"}
        </button>
      </div>
    </GlassCard>
  );
}
