import { useEffect, useState } from "react";

import { isElectron } from "../lib/runtime";
import { wakeSite } from "../lib/wakeLeader";

/**
 * Main window owns the conversation mic when visible; overlay owns it when main is hidden.
 */
export function useVoiceLeader(): { isLeader: boolean; site: "main" | "overlay" } {
  const site = wakeSite();
  const [isLeader, setIsLeader] = useState(site === "overlay");

  useEffect(() => {
    if (!isElectron() || typeof window.api?.voice?.onLeaderChange !== "function") {
      setIsLeader(true);
      return;
    }
    const off = window.api.voice.onLeaderChange((leader) => setIsLeader(leader));
    void window.api.voice.isMainLeader?.().then((mainVisible) => {
      setIsLeader(site === "main" ? mainVisible : !mainVisible);
    });
    return off;
  }, [site]);

  return { isLeader, site };
}
