import { useEffect, useRef, useState } from "react";

import { API_URL } from "../config";

export type LiveStatus = {
  message: string;
  phase: string;
};

/**
 * Subscribe to GET /events/stream (SSE) for overlay live captions.
 */
export function useEventStream(enabled = true) {
  const [status, setStatus] = useState<LiveStatus | null>(null);
  const onStatusRef = useRef(setStatus);
  onStatusRef.current = setStatus;

  useEffect(() => {
    if (!enabled) return;

    const url = `${API_URL}/events/stream`;
    const es = new EventSource(url);

    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as { message?: string; phase?: string };
        if (data.message) {
          onStatusRef.current({
            message: data.message,
            phase: data.phase || "working",
          });
        }
      } catch {
        /* ignore malformed */
      }
    };

    es.onerror = () => {
      /* browser reconnects automatically */
    };

    return () => {
      es.close();
    };
  }, [enabled]);

  return { liveStatus: status, clearStatus: () => setStatus(null) };
}
