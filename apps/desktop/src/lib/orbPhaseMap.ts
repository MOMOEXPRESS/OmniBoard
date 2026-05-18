import type { VoiceUiPhase } from "./voiceStatus";

export type JarvisOrbVisualPhase =
  | "idle"
  | "listening"
  | "processing"
  | "live"
  | "error"
  | "transcribing";

export function mapVoiceToOrbPhase(input: {
  uiPhase: VoiceUiPhase;
  streaming: boolean;
  orbListening: boolean;
  micFault: boolean;
  voiceAck?: boolean;
}): JarvisOrbVisualPhase {
  if (input.micFault || input.uiPhase === "error") return "error";
  if (input.streaming || input.uiPhase === "answering") return "processing";
  if (input.uiPhase === "transcribing") return "transcribing";
  if (input.orbListening || input.uiPhase === "listening") {
    return input.voiceAck ? "listening" : "listening";
  }
  if (input.uiPhase === "ready_next") return "live";
  return "idle";
}
