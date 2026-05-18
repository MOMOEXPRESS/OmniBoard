import { useCallback, useEffect, useRef, useState } from "react";

import { API_URL } from "../config";

export type ForecastDay = {
  date: string;
  summary: string;
  min: string;
  max: string;
};

export type MarketDetail = {
  symbol: string;
  name: string;
  price: number | null;
  change_pct: number | null;
  label: string;
};

export type HomeGlance = {
  date: string;
  time: string;
  weekday: string;
  weather: string;
  forecast?: ForecastDay[];
  headline: string;
  headlines?: string[];
  market: string;
  market_detail?: MarketDetail;
  battery?: string;
  cpu?: string;
};

const EMPTY: HomeGlance = {
  date: "",
  time: "",
  weekday: "",
  weather: "",
  forecast: [],
  headline: "",
  headlines: [],
  market: "",
  market_detail: { symbol: "^GSPC", name: "S&P 500", price: null, change_pct: null, label: "" },
  battery: "",
  cpu: "",
};

export function useHomeGlance(refreshMs = 90_000) {
  const [glance, setGlance] = useState<HomeGlance>(EMPTY);
  const [loading, setLoading] = useState(true);
  const hadSuccess = useRef(false);

  const load = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/home/glance`, { signal: AbortSignal.timeout(12000) });
      if (!res.ok) throw new Error("glance failed");
      const data = (await res.json()) as HomeGlance;
      setGlance(data);
      hadSuccess.current = true;
    } catch {
      if (!hadSuccess.current) {
        const now = new Date();
        setGlance({
          date: now.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }),
          time: now.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }),
          weekday: now.toLocaleDateString(undefined, { weekday: "long" }),
          weather: "Weather unavailable",
          forecast: [],
          headline: "",
          headlines: [],
          market: "",
          market_detail: EMPTY.market_detail,
          battery: "",
          cpu: "",
        });
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void load();
    const id = window.setInterval(() => {
      if (!document.hidden) void load();
    }, refreshMs);
    const onVisible = () => {
      if (!cancelled && !document.hidden) void load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load, refreshMs]);

  return { glance, loading, refresh: load };
}
