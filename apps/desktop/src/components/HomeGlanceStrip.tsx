import { useEffect, useRef, useState } from "react";

import { useHomeGlance } from "../hooks/useHomeGlance";
import type { ActionCard } from "../hooks/useActionCards";
import { ActionCardStrip } from "./ActionCardStrip";
import { NewsTicker } from "./NewsTicker";

type Props = {
  actionCards?: ActionCard[];
};

function parseWeatherParts(raw: string) {
  const text = raw.trim();
  const tempMatch = text.match(/([+-]?\d+)\s*°?\s*([CF])?/i);
  const temp = tempMatch ? `${tempMatch[1]}°${(tempMatch[2] || "").toUpperCase()}` : "—";
  let condition = text
    .replace(/^[^:]+:\s*/, "")
    .replace(/[+-]?\d+\s*°?\s*[CF]?/gi, "")
    .replace(/,\s*$/, "")
    .trim();
  if (!condition || condition === temp) {
    condition = text.replace(tempMatch?.[0] || "", "").trim();
  }
  return { temp, condition: (condition || "—").slice(0, 56) };
}

export function HomeGlanceStrip({ actionCards = [] }: Props) {
  const { glance, loading, refresh } = useHomeGlance(90_000);
  const [weatherOpen, setWeatherOpen] = useState(false);
  const prevPrice = useRef<number | null>(null);
  const [pricePulse, setPricePulse] = useState(false);

  const headlines: string[] =
    glance.headlines && glance.headlines.length > 0
      ? glance.headlines
      : glance.headline
        ? [glance.headline]
        : loading
          ? ["Loading headlines…"]
          : ["News updating…"];

  const weather = parseWeatherParts(glance.weather || "");
  const md = glance.market_detail;
  const marketUp = (md?.change_pct ?? 0) >= 0;
  const marketPrice = md?.price != null ? md.price.toLocaleString(undefined, { maximumFractionDigits: 2 }) : null;
  const marketPct =
    md?.change_pct != null
      ? `${md.change_pct >= 0 ? "+" : ""}${md.change_pct.toFixed(2)}%`
      : null;

  useEffect(() => {
    if (md?.price == null) return;
    if (prevPrice.current != null && prevPrice.current !== md.price) {
      setPricePulse(true);
      const t = window.setTimeout(() => setPricePulse(false), 700);
      return () => window.clearTimeout(t);
    }
    prevPrice.current = md.price;
  }, [md?.price]);

  const newsMaxH = weatherOpen ? "max-h-[min(28vh,240px)]" : "max-h-[min(44vh,380px)]";

  return (
    <>
      {/* Left: weather + news */}
      <div className="no-drag pointer-events-none absolute left-4 top-4 z-10 flex w-[min(200px,28vw)] flex-col gap-2 sm:left-5">
        <button
          type="button"
          onClick={() => setWeatherOpen((o) => !o)}
          className="glance-widget glance-widget-weather pointer-events-auto w-full shrink-0 rounded-2xl px-3.5 py-3 text-left"
        >
          <p className="text-[10px] font-semibold uppercase tracking-wider text-blue-100/70">Weather</p>
          <p className="mt-1 text-2xl font-light tabular-nums text-white">{weather.temp}</p>
          <p className="mt-0.5 line-clamp-2 text-[11px] leading-snug text-blue-50/85">{weather.condition}</p>
          <p className="mt-2 text-[10px] text-blue-200/60">{weatherOpen ? "▴ Collapse" : "▾ Forecast"}</p>
        </button>

        {weatherOpen && (glance.forecast?.length ?? 0) > 0 ? (
          <div className="glance-widget glance-widget-weather pointer-events-auto w-full shrink-0 overflow-hidden rounded-2xl px-3 py-2.5">
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-blue-100/70">Forecast</p>
            <ul className="max-h-[min(22vh,200px)] space-y-2 overflow-y-auto pr-1">
              {glance.forecast!.map((day) => (
                <li key={day.date} className="border-t border-blue-400/20 pt-2 first:border-0 first:pt-0">
                  <p className="text-[10px] text-blue-200/70">{day.date}</p>
                  <p className="line-clamp-2 text-xs text-blue-50">{day.summary}</p>
                  <p className="text-[11px] tabular-nums text-white">
                    {day.min} – {day.max}
                  </p>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="mt-2 text-[10px] text-blue-200/80 underline"
              onClick={() => void refresh()}
            >
              Refresh
            </button>
          </div>
        ) : null}

        <div
          className={`glance-widget glance-widget-news pointer-events-auto flex w-full min-h-0 flex-col overflow-hidden rounded-2xl px-3 py-3 transition-[max-height] duration-300 ${newsMaxH}`}
        >
          <p className="mb-2 shrink-0 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">News</p>
          <div className="min-h-0 flex-1 overflow-hidden">
            <NewsTicker headlines={headlines} paused={weatherOpen} />
          </div>
        </div>
      </div>

      {/* Right: market, system, activity under CPU */}
      <div className="no-drag pointer-events-none absolute right-4 top-4 z-10 flex w-[min(200px,28vw)] max-h-[calc(100vh-2rem)] flex-col gap-2 overflow-y-auto sm:right-5">
        <div
          className={`glance-widget glance-widget-market pointer-events-auto w-full shrink-0 rounded-2xl px-3.5 py-3 ${
            pricePulse ? "glance-market-pulse" : ""
          }`}
        >
          <div className="flex items-start justify-between gap-1">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">Stocks</p>
            <span
              className={`text-sm leading-none ${marketUp ? "text-emerald-400" : "text-rose-400"}`}
              aria-hidden
            >
              {marketUp ? "▲" : "▼"}
            </span>
          </div>
          <p className="mt-1 text-xs font-medium text-zinc-300">{md?.name || "S&P 500"}</p>
          {marketPrice ? (
            <>
              <p className="mt-1 text-xl font-semibold tabular-nums text-white">{marketPrice}</p>
              {marketPct ? (
                <p
                  className={`mt-0.5 text-sm font-medium tabular-nums ${
                    marketUp ? "text-emerald-400" : "text-rose-400"
                  }`}
                >
                  {marketPct}
                </p>
              ) : null}
            </>
          ) : (
            <p className="mt-2 text-xs text-zinc-500">{loading ? "Loading…" : glance.market || "Market unavailable"}</p>
          )}
        </div>

        {glance.battery ? (
          <div className="glance-widget pointer-events-auto w-full shrink-0 rounded-2xl px-3 py-2.5">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">Battery</p>
            <p className="mt-1 flex items-center gap-1.5 text-lg tabular-nums text-zinc-100">
              <span aria-hidden>🔋</span>
              {glance.battery}
            </p>
          </div>
        ) : null}

        {glance.cpu ? (
          <div className="glance-widget pointer-events-auto w-full shrink-0 rounded-2xl px-3 py-2.5">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">CPU</p>
            <p className="mt-1 flex items-center gap-1.5 text-sm tabular-nums text-zinc-300">
              <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-amber-400/80" aria-hidden />
              {glance.cpu}
            </p>
          </div>
        ) : null}

        {actionCards.length > 0 ? (
          <div className="glance-widget pointer-events-auto w-full shrink-0 rounded-2xl px-3 py-3">
            <ActionCardStrip cards={actionCards} layout="sidebar" />
          </div>
        ) : null}
      </div>
    </>
  );
}
