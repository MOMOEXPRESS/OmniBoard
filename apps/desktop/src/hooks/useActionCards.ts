import { useCallback, useEffect, useState } from "react";

import { API_URL } from "../config";

export type ActionCard = {
  id: string;
  kind: "planned" | "running" | "done" | "failed";
  tool: string;
  title: string;
  detail?: string;
  ok?: boolean;
  phase?: string;
};

const MAX_CARDS = 8;

export function useActionCards(enabled = true) {
  const [cards, setCards] = useState<ActionCard[]>([]);

  const clearCards = useCallback(() => setCards([]), []);

  useEffect(() => {
    if (!enabled) return;

    const url = `${API_URL}/events/stream`;
    const es = new EventSource(url);

    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as {
          event?: string;
          id?: string;
          kind?: ActionCard["kind"];
          tool?: string;
          title?: string;
          detail?: string;
          ok?: boolean;
        };
        if (data.event !== "card" || !data.id) return;
        const card: ActionCard = {
          id: data.id,
          kind: data.kind || "planned",
          tool: data.tool || "",
          title: data.title || data.tool || "Action",
          detail: data.detail,
          ok: data.ok,
        };
        setCards((prev) => {
          const next = [...prev.filter((c) => c.id !== card.id), card];
          return next.slice(-MAX_CARDS);
        });
      } catch {
        /* ignore */
      }
    };

    return () => es.close();
  }, [enabled]);

  return { cards, clearCards };
}
