/**
 * On-device wake word via Picovoice Porcupine (main process + PvRecorder).
 *
 * Requires `OMNIBOARD_PORCUPINE_ACCESS_KEY` from https://console.picovoice.ai/
 * Custom phrases (e.g. "wake up") need a `.ppn` from the console →
 * `OMNIBOARD_PORCUPINE_KEYWORD_PATH`.
 */

import fs from "node:fs";
import path from "node:path";

import { BuiltinKeyword, Porcupine } from "@picovoice/porcupine-node";
import { PvRecorder } from "@picovoice/pvrecorder-node";

import { debugLog } from "./logger";

export type PorcupineWakeStatus = {
  available: boolean;
  running: boolean;
  paused: boolean;
  engine: "porcupine" | "legacy";
  keyword: string;
  error?: string;
};

const COOLDOWN_MS = 1800;

function wakeEnabled(): boolean {
  const v = process.env.OMNIBOARD_WAKE_WORD_ENABLED;
  return v === undefined || v === "true" || v === "1";
}

function accessKey(): string {
  return (
    process.env.OMNIBOARD_PORCUPINE_ACCESS_KEY?.trim() ||
    process.env.PICOVOICE_ACCESS_KEY?.trim() ||
    ""
  );
}

function wakeEngineMode(): "auto" | "porcupine" | "legacy" {
  const raw = (process.env.OMNIBOARD_WAKE_ENGINE || "auto").trim().toLowerCase();
  if (raw === "porcupine" || raw === "legacy") return raw;
  return "auto";
}

function shouldUsePorcupine(): boolean {
  if (!wakeEnabled()) return false;
  const mode = wakeEngineMode();
  if (mode === "legacy") return false;
  if (mode === "porcupine") return Boolean(accessKey());
  return Boolean(accessKey());
}

function builtinFromName(name: string): BuiltinKeyword | null {
  const n = name.trim().toLowerCase().replace(/_/g, " ");
  for (const value of Object.values(BuiltinKeyword)) {
    if (value === n) return value as BuiltinKeyword;
  }
  const alias: Record<string, BuiltinKeyword> = {
    "hey jarvis": BuiltinKeyword.JARVIS,
    omniboard: BuiltinKeyword.JARVIS,
    "wake up": BuiltinKeyword.JARVIS,
    wakeup: BuiltinKeyword.JARVIS,
  };
  return alias[n] ?? null;
}

function resolveKeyword(): { label: string; paths: string[] } {
  const customPath = process.env.OMNIBOARD_PORCUPINE_KEYWORD_PATH?.trim();
  if (customPath) {
    const abs = path.isAbsolute(customPath) ? customPath : path.resolve(process.cwd(), customPath);
    if (!fs.existsSync(abs)) {
      throw new Error(`Porcupine keyword file not found: ${abs}`);
    }
    return { label: path.basename(abs), paths: [abs] };
  }

  const configured =
    process.env.OMNIBOARD_PORCUPINE_KEYWORD?.trim() ||
    process.env.OMNIBOARD_WAKE_WORD_PHRASE?.trim() ||
    "jarvis";

  const builtin = builtinFromName(configured);
  if (builtin) {
    return { label: builtin, paths: [builtin] };
  }

  throw new Error(
    `Unknown Porcupine keyword "${configured}". Set OMNIBOARD_PORCUPINE_KEYWORD to a built-in ` +
      `(jarvis, computer, porcupine, …) or OMNIBOARD_PORCUPINE_KEYWORD_PATH to a .ppn file.`,
  );
}

function sensitivity(): number {
  const raw = process.env.OMNIBOARD_PORCUPINE_SENSITIVITY?.trim();
  const n = raw ? Number.parseFloat(raw) : 0.55;
  if (!Number.isFinite(n)) return 0.55;
  return Math.min(1, Math.max(0, n));
}

export class PorcupineWakeService {
  private porcupine: Porcupine | null = null;
  private recorder: PvRecorder | null = null;
  private running = false;
  private paused = false;
  private loopActive = false;
  private keywordLabel = "";
  private lastError = "";
  private cooldownUntil = 0;
  private onWake: (() => void) | null = null;

  status(): PorcupineWakeStatus {
    const available = shouldUsePorcupine();
    return {
      available,
      running: this.running && !this.paused,
      paused: this.paused,
      engine: available ? "porcupine" : "legacy",
      keyword: this.keywordLabel || process.env.OMNIBOARD_PORCUPINE_KEYWORD || "jarvis",
      error: this.lastError || undefined,
    };
  }

  setOnWake(handler: () => void) {
    this.onWake = handler;
  }

  async start(): Promise<boolean> {
    if (!shouldUsePorcupine()) return false;
    if (this.running) return true;

    this.lastError = "";
    try {
      const key = accessKey();
      if (!key) {
        throw new Error("Set OMNIBOARD_PORCUPINE_ACCESS_KEY (free tier at console.picovoice.ai)");
      }

      const { label, paths } = resolveKeyword();
      this.keywordLabel = label;
      const sens = sensitivity();

      this.porcupine = new Porcupine(key, paths, [sens]);
      this.recorder = new PvRecorder(this.porcupine.frameLength);
      this.recorder.start();

      this.running = true;
      this.paused = false;
      void this.readLoop();
      debugLog("porcupine_wake_started", { keyword: label, sensitivity: sens });
      return true;
    } catch (err) {
      this.lastError = err instanceof Error ? err.message : String(err);
      debugLog("porcupine_wake_start_failed", this.lastError);
      await this.stop();
      return false;
    }
  }

  pause() {
    this.paused = true;
  }

  resume() {
    if (!this.running) {
      void this.start();
      return;
    }
    this.paused = false;
    if (!this.loopActive) void this.readLoop();
  }

  async stop(): Promise<void> {
    this.running = false;
    this.paused = false;
    this.loopActive = false;

    try {
      this.recorder?.stop();
    } catch {
      /* ignore */
    }
    try {
      this.recorder?.release();
    } catch {
      /* ignore */
    }
    try {
      this.porcupine?.release();
    } catch {
      /* ignore */
    }
    this.recorder = null;
    this.porcupine = null;
  }

  private async readLoop(): Promise<void> {
    if (this.loopActive) return;
    this.loopActive = true;

    while (this.running && this.porcupine && this.recorder) {
      if (this.paused) {
        await sleep(80);
        continue;
      }
      try {
        const frame = await this.recorder.read();
        const idx = this.porcupine.process(frame);
        if (idx >= 0 && Date.now() >= this.cooldownUntil) {
          this.cooldownUntil = Date.now() + COOLDOWN_MS;
          debugLog("porcupine_wake_detected", { keyword: this.keywordLabel, index: idx });
          this.onWake?.();
        }
      } catch (err) {
        if (!this.running) break;
        this.lastError = err instanceof Error ? err.message : String(err);
        debugLog("porcupine_read_error", this.lastError);
        await sleep(200);
      }
    }

    this.loopActive = false;
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((r) => setTimeout(r, ms));
}

let singleton: PorcupineWakeService | null = null;

export function getPorcupineWake(): PorcupineWakeService {
  if (!singleton) singleton = new PorcupineWakeService();
  return singleton;
}
