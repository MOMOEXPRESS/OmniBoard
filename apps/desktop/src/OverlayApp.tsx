import { OverlayHud } from "./components/OverlayHud";

/**
 * Minimal summon surface — bottom-right orb + live captions (separate Electron window).
 * Wake word runs in the full app only; overlay is tap-to-speak (no mic conflict).
 */
export function OverlayApp() {
  return (
    <div className="flex h-screen w-screen items-end justify-end p-0">
      <OverlayHud />
    </div>
  );
}
