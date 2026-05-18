/** Normalize text for wake phrase matching. */
export function normalizeWakeText(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const LEGACY_ALIASES = ["omniboard", "omni board", "on board", "onboard", "omni-board"];

const WAKE_UP_ALIASES = ["wake up", "wakeup", "wake-up", "hey wake up"];

export function wakePhraseVariants(configuredPhrase: string): string[] {
  const primary = normalizeWakeText(configuredPhrase);
  const extras =
    primary === "wake up" || primary.includes("wake")
      ? WAKE_UP_ALIASES.map(normalizeWakeText)
      : LEGACY_ALIASES.map(normalizeWakeText);
  return [...new Set([primary, ...extras].filter(Boolean))];
}

/**
 * True if transcript contains the configured phrase or a common mis-hearing.
 */
export function transcriptHasWakePhrase(transcript: string, configuredPhrase: string): boolean {
  const t = normalizeWakeText(transcript);
  if (!t) return false;
  return wakePhraseVariants(configuredPhrase).some((p) => t.includes(p));
}

/** Text after the wake phrase in the same utterance, e.g. "wake up open safari" → "open safari". */
export function extractCommandAfterWake(transcript: string, configuredPhrase: string): string {
  const raw = transcript.trim();
  const lower = raw.toLowerCase();
  for (const phrase of wakePhraseVariants(configuredPhrase)) {
    const idx = lower.indexOf(phrase);
    if (idx < 0) continue;
    const after = raw.slice(idx + phrase.length).replace(/^[\s,.-]+/, "").trim();
    if (after.length > 2) return after;
  }
  return "";
}

/** Read wake enabled from Vite env when API is not up yet. */
export function wakeEnabledFromEnv(): boolean {
  const v = import.meta.env.OMNIBOARD_WAKE_WORD_ENABLED;
  return v === true || v === "true";
}

/** Default phrase from Vite env (repo `.env`). */
export function wakePhraseFromEnv(): string {
  const raw = import.meta.env.OMNIBOARD_WAKE_WORD_PHRASE;
  return typeof raw === "string" && raw.trim() ? raw.trim() : "wake up";
}
