import type { ActionCard } from "../hooks/useActionCards";

type Props = {
  cards: ActionCard[];
  className?: string;
  /** Sidebar stack under CPU (full width). Default is horizontal row under orb. */
  layout?: "row" | "sidebar";
};

function cardTone(card: ActionCard): string {
  if (card.kind === "planned") return "border-amber-500/35 bg-amber-500/12 text-amber-50";
  if (card.kind === "failed" || card.ok === false) return "border-rose-500/35 bg-rose-500/12 text-rose-50";
  if (card.kind === "done" || card.ok === true) return "border-emerald-500/35 bg-emerald-500/12 text-emerald-50";
  return "border-zinc-600/50 bg-zinc-800/50 text-zinc-200";
}

function toolIcon(tool: string): string {
  if (tool.includes("safari") || tool.includes("web") || tool.includes("browser")) return "⌁";
  if (tool.includes("launch") || tool.includes("app")) return "◆";
  if (tool.includes("reminder")) return "◷";
  if (tool.includes("note")) return "✎";
  if (tool.includes("calendar")) return "▦";
  if (tool.includes("mail") || tool.includes("gmail")) return "✉";
  if (tool.includes("map")) return "⌖";
  if (tool.includes("contact")) return "◎";
  return "•";
}

function ActionCardBody({ card, wide }: { card: ActionCard; wide?: boolean }) {
  return (
    <div
      className={`rounded-xl border px-3 py-2.5 ${cardTone(card)} ${
        wide ? "w-full min-w-0 max-w-none" : "min-w-[140px] max-w-[220px] shrink-0"
      }`}
    >
      <div className="flex items-start gap-2">
        <span className="mt-0.5 text-base leading-none opacity-80" aria-hidden>
          {toolIcon(card.tool)}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[10px] font-semibold uppercase tracking-wider opacity-70">
            {card.tool.replace(/_/g, " ")}
            {card.kind === "planned" ? " · planned" : card.kind === "done" ? " · done" : ""}
          </p>
          <p className={`font-medium leading-snug ${wide ? "text-sm line-clamp-3" : "truncate text-sm"}`}>
            {card.title}
          </p>
          {card.detail ? (
            <p className={`mt-1 text-[11px] leading-relaxed opacity-85 ${wide ? "line-clamp-6" : "line-clamp-2"}`}>
              {card.detail}
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function ActionCardStrip({ cards, className = "", layout = "row" }: Props) {
  if (!cards.length) return null;

  if (layout === "sidebar") {
    return (
      <div className={`no-drag w-full ${className}`}>
        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Activity</p>
        <div className="flex max-h-[min(36vh,280px)] flex-col gap-2 overflow-y-auto pr-0.5">
          {cards.map((card) => (
            <ActionCardBody key={card.id} card={card} wide />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className={`no-drag w-full ${className}`}>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {cards.map((card) => (
          <ActionCardBody key={card.id} card={card} />
        ))}
      </div>
    </div>
  );
}
