/**
 * Central debug logging for the Electron **main** process.
 *
 * WHY: keep logs behind an env flag so everyday users are not spammed, while
 * developers can flip `DEBUG_OMNIBOARD=true` during integration work.
 */

declare const __DEBUG_OMNIBOARD__: boolean | undefined;

export const DEBUG_OMNIBOARD: boolean =
  typeof __DEBUG_OMNIBOARD__ !== "undefined"
    ? Boolean(__DEBUG_OMNIBOARD__)
    : process.env.DEBUG_OMNIBOARD === "true";

export function debugLog(...args: unknown[]): void {
  if (!DEBUG_OMNIBOARD) return;
  void console.log("[omniboard:main]", new Date().toISOString(), ...args);
}
