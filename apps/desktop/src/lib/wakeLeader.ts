/**
 * One renderer at a time may hold the always-on wake microphone.
 * Main app wins over the overlay when both windows are open.
 */

export type WakeSite = "main" | "overlay";

export function wakeSite(): WakeSite {
  return window.location.pathname.includes("overlay") ? "overlay" : "main";
}

export function wakePriority(site: WakeSite = wakeSite()): number {
  return site === "main" ? 100 : 40;
}

type ClaimMsg = {
  type: "claim";
  id: string;
  priority: number;
  site: WakeSite;
};

type YieldMsg = {
  type: "yield";
  id: string;
  priority: number;
  site: WakeSite;
};

type WakeMsg = ClaimMsg | YieldMsg;

class WakeLeaderCoordinator {
  private readonly id = Math.random().toString(36).slice(2);
  private readonly site = wakeSite();
  private readonly priority = wakePriority(this.site);
  private readonly bc =
    typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("omniboard-wake-leader") : null;

  private isLeader = false;
  private suppressed = false;
  private listeners = new Set<(leader: boolean) => void>();

  constructor() {
    if (!this.bc) {
      this.setLeader(true);
      return;
    }
    this.bc.onmessage = (ev: MessageEvent<WakeMsg>) => this.onMessage(ev.data);
    if (this.site === "main") {
      window.addEventListener("focus", () => this.claim(true));
      document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "visible") this.claim(true);
      });
    }
    this.claim(false);
  }

  private onMessage(msg: WakeMsg) {
    if (!msg || msg.id === this.id) return;
    if (msg.type === "claim" && msg.priority > this.priority) {
      this.suppressed = true;
      this.setLeader(false);
    }
    if (msg.type === "yield" && msg.priority < this.priority && this.suppressed) {
      this.suppressed = false;
      this.claim(true);
    }
  }

  claim(force = false) {
    if (!this.bc) {
      this.setLeader(true);
      return;
    }
    this.suppressed = false;
    this.bc.postMessage({
      type: "claim",
      id: this.id,
      priority: this.priority,
      site: this.site,
    } satisfies ClaimMsg);
    window.setTimeout(() => {
      if (!this.suppressed) this.setLeader(true);
    }, force ? 40 : 220);
  }

  yield() {
    this.suppressed = true;
    this.setLeader(false);
    this.bc?.postMessage({
      type: "yield",
      id: this.id,
      priority: this.priority,
      site: this.site,
    } satisfies YieldMsg);
  }

  private setLeader(next: boolean) {
    if (this.isLeader === next) return;
    this.isLeader = next;
    for (const fn of this.listeners) fn(next);
  }

  subscribe(fn: (isLeader: boolean) => void): () => void {
    this.listeners.add(fn);
    fn(this.isLeader);
    return () => this.listeners.delete(fn);
  }
}

let coordinator: WakeLeaderCoordinator | null = null;

export function getWakeLeader(): WakeLeaderCoordinator {
  if (!coordinator) coordinator = new WakeLeaderCoordinator();
  return coordinator;
}
