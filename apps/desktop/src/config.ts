/**
 * Central place for renderer-side API configuration.
 *
 * WHY: Vite injects `VITE_*` at build time; this helper keeps fallbacks obvious.
 */
export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8765";
export const DEBUG_OMNIBOARD = import.meta.env.VITE_DEBUG_OMNIBOARD === "true";
