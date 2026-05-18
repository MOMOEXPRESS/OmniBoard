import { useEffect, useState } from "react";

type Props = {
  text: string;
  /** When true, caption fades out (orb stays visible). */
  fading?: boolean;
};

/**
 * Single Siri-style line: no box, slide + fade on enter/exit.
 */
export function FloatingCaption({ text, fading }: Props) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!text.trim()) {
      setVisible(false);
      return;
    }
    setVisible(false);
    const enter = requestAnimationFrame(() => {
      requestAnimationFrame(() => setVisible(true));
    });
    return () => cancelAnimationFrame(enter);
  }, [text]);

  if (!text.trim()) return null;

  return (
    <p
      className={`overlay-caption-line max-w-[300px] text-right text-[14px] font-medium leading-snug tracking-tight ${
        visible && !fading ? "overlay-caption-enter" : ""
      } ${fading ? "overlay-caption-exit" : ""}`}
      role="status"
    >
      {text}
    </p>
  );
}
