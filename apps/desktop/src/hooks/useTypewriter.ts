import { useEffect, useState } from "react";

/**
 * Smoothly reveals `target` text (chars per second) while `active`.
 * When inactive, snaps to full target immediately.
 */
export function useTypewriter(target: string, active: boolean, charsPerSecond = 36): string {
  const [shown, setShown] = useState("");

  useEffect(() => {
    if (!active) {
      setShown(target);
      return;
    }
    if (!target) {
      setShown("");
      return;
    }
    if (shown.length > target.length) {
      setShown(target);
      return;
    }
    if (shown === target) return;

    const stepMs = Math.max(16, Math.floor(1000 / charsPerSecond));
    const id = window.setInterval(() => {
      setShown((prev) => {
        if (prev.length >= target.length) return target;
        return target.slice(0, prev.length + 1);
      });
    }, stepMs);
    return () => window.clearInterval(id);
  }, [target, active, charsPerSecond]);

  return active ? shown : target;
}
