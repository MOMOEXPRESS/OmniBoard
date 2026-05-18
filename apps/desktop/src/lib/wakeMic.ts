import { isElectron } from "./runtime";

/** Request macOS mic permission before always-on wake capture. */
export async function ensureWakeMicAccess(): Promise<boolean> {
  if (!isElectron() || typeof window.api?.voice?.ensureMicAccess !== "function") {
    return true;
  }
  try {
    const access = await window.api.voice.ensureMicAccess();
    return access.granted;
  } catch {
    return false;
  }
}
