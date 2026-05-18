/**
 * Small HTTP helpers shared by `ipcMain` handlers.
 *
 * WHY: one place to log failures, normalize errors, and keep fetch URLs consistent.
 */

import { debugLog } from "./logger";

declare const __OMNIBOARD_API_URL__: string | undefined;

export const API_URL =
  typeof __OMNIBOARD_API_URL__ !== "undefined" && __OMNIBOARD_API_URL__
    ? __OMNIBOARD_API_URL__
    : "http://127.0.0.1:8765";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_URL}${path}`;
  debugLog("fetch", init?.method ?? "GET", url);
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const text = await res.text();
  if (!res.ok) {
    debugLog("fetch failed", res.status, text.slice(0, 500));
    throw new ApiError(text || `HTTP ${res.status}`, res.status);
  }
  return JSON.parse(text) as T;
}

export async function fetchJsonOrNull<T>(path: string): Promise<T | null> {
  const url = `${API_URL}${path}`;
  debugLog("fetch", "GET", url);
  const res = await fetch(url);
  if (res.status === 404) return null;
  const text = await res.text();
  if (!res.ok) {
    debugLog("fetch failed", res.status, text.slice(0, 500));
    throw new ApiError(text || `HTTP ${res.status}`, res.status);
  }
  return JSON.parse(text) as T;
}

export async function withIpcLogging<T>(label: string, fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (err) {
    debugLog(`${label} failed`, err);
    throw err;
  }
}
