import { useEffect, useState } from "react";

export type LiveClock = {
  weekday: string;
  date: string;
  time: string;
  seconds: string;
};

function formatClock(now: Date): LiveClock {
  return {
    weekday: now.toLocaleDateString(undefined, { weekday: "long" }),
    date: now.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }),
    time: now.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }),
    seconds: now.toLocaleTimeString(undefined, { second: "2-digit" }),
  };
}

/** Client-side clock — always matches the Mac's locale and timezone. */
export function useLiveClock() {
  const [clock, setClock] = useState<LiveClock>(() => formatClock(new Date()));

  useEffect(() => {
    const tick = () => setClock(formatClock(new Date()));
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, []);

  return clock;
}
