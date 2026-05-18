import { useEffect, useState } from "react";

type Props = {
  headlines: string[];
  paused?: boolean;
  intervalMs?: number;
};

export function NewsTicker({ headlines, paused = false, intervalMs = 5000 }: Props) {
  const items = headlines.filter((h) => h.trim().length > 0);
  const [index, setIndex] = useState(0);
  const [anim, setAnim] = useState<"in" | "out">("in");

  useEffect(() => {
    setIndex(0);
    setAnim("in");
  }, [items.join("|")]);

  useEffect(() => {
    if (paused || items.length <= 1) return;
    const id = window.setInterval(() => {
      setAnim("out");
      window.setTimeout(() => {
        setIndex((i) => (i + 1) % items.length);
        setAnim("in");
      }, 280);
    }, intervalMs);
    return () => window.clearInterval(id);
  }, [items.length, intervalMs, paused, items]);

  if (!items.length) {
    return <p className="text-[12px] text-zinc-500">News updating…</p>;
  }

  const current = items[index] ?? items[0];
  const dotCount = Math.min(items.length, 6);

  return (
    <div className="relative min-h-[3.25rem] overflow-hidden">
      <p
        className={`glance-news-line text-[13px] leading-snug text-zinc-100 ${
          anim === "in" ? "glance-news-line-in" : "glance-news-line-out"
        }`}
      >
        <span className="mr-1.5 inline-block text-amber-400/90" aria-hidden>
          ▸
        </span>
        {current}
      </p>
      {items.length > 1 ? (
        <div className="mt-2 flex items-center gap-1" aria-hidden>
          {Array.from({ length: dotCount }, (_, i) => (
            <span
              key={i}
              className={`h-1 rounded-full transition-all duration-300 ${
                i === index % dotCount ? "w-3 bg-amber-400/80" : "w-1 bg-zinc-600"
              }`}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}
