import { useEffect, useRef, useState } from "react";

type Props = {
  userLine: string;
  assistantLine: string;
  streaming: boolean;
  typewriterDone: boolean;
  onCleared: () => void;
  /** Hands-free session: shorter on-screen hold before slide-away */
  quickDismiss?: boolean;
};

/**
 * Shows user + assistant lines, then slides up and fades out when the turn is complete.
 */
export function ConversationTranscript({
  userLine,
  assistantLine,
  streaming,
  typewriterDone,
  onCleared,
  quickDismiss = false,
}: Props) {
  const [phase, setPhase] = useState<"hidden" | "visible" | "exiting">("hidden");
  const clearedRef = useRef(false);

  const hasContent = Boolean(userLine.trim() || assistantLine.trim());

  useEffect(() => {
    if (userLine.trim()) {
      clearedRef.current = false;
      setPhase("visible");
      return;
    }
    if (hasContent && phase === "hidden") setPhase("visible");
  }, [hasContent, phase, userLine]);

  useEffect(() => {
    if (!hasContent || streaming || !typewriterDone || !assistantLine.trim()) return;
    const holdMs = quickDismiss
      ? Math.min(900, 350 + assistantLine.length * 12)
      : Math.min(4500, 1200 + assistantLine.length * 28);
    const id = window.setTimeout(() => setPhase("exiting"), holdMs);
    return () => window.clearTimeout(id);
  }, [hasContent, streaming, typewriterDone, assistantLine]);

  const handleAnimationEnd = () => {
    if (phase !== "exiting" || clearedRef.current) return;
    clearedRef.current = true;
    setPhase("hidden");
    onCleared();
    window.setTimeout(() => {
      clearedRef.current = false;
    }, 50);
  };

  if (phase === "hidden" && !hasContent) return null;

  return (
    <div
      className={`mt-8 flex w-full max-w-2xl flex-col items-center gap-4 text-center ${
        phase === "exiting" ? "animate-slide-up-out" : phase === "visible" ? "animate-fade-in" : ""
      }`}
      onAnimationEnd={handleAnimationEnd}
    >
      {userLine.trim() ? (
        <p className="text-lg text-emerald-100/90">{userLine}</p>
      ) : null}
      {assistantLine.trim() ? (
        <p className="text-base leading-relaxed text-amber-50/90">
          {assistantLine}
          {streaming ? <span className="animate-pulse text-amber-400/80">▍</span> : null}
        </p>
      ) : null}
    </div>
  );
}
