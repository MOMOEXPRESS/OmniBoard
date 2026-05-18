/**
 * Optional hook demonstrating the `window.api.window.dragMove` IPC seam.
 *
 * WHY: some Linux window managers behave oddly with `-webkit-app-region`; this
 * gives you a documented extension point without enabling unsafe node APIs.
 */
import { useCallback } from "react";

export function useDragMove() {
  return useCallback(() => {
    void window.api.window.dragMove();
  }, []);
}
