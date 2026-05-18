import { DEBUG_OMNIBOARD } from "../config";

export type VoiceDebugEntry = {
  ts: number;
  scope: string;
  event: string;
  data: Record<string, unknown>;
};

export function emitVoiceDebug(scope: string, event: string, data: Record<string, unknown> = {}) {
  if (!DEBUG_OMNIBOARD) return;
  const entry: VoiceDebugEntry = {
    ts: Date.now(),
    scope,
    event,
    data,
  };
  console.debug(`[omniboard:${scope}]`, event, data);
  window.dispatchEvent(new CustomEvent("omniboard-voice-debug", { detail: entry }));
}
