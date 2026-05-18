import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";

import { ORB_GLOW_PAD_PX, ORB_SIZE_COMPACT, ORB_SIZE_DEFAULT } from "../lib/orbSizing";
import { GoldenOrbCore } from "./GoldenOrbCore";
import { ParticleOrbCanvas, type ParticleOrbHandle } from "./ParticleOrbCanvas";

type OrbPhase = "idle" | "listening" | "processing" | "live" | "error" | "transcribing";

type Props = {
  phase: OrbPhase;
  levels?: number[];
  heardSpeech?: boolean;
  voiceAck?: number;
  onActivate?: () => void;
  disabled?: boolean;
  statusLine?: string;
  compact?: boolean;
  displayOnly?: boolean;
  particleOrb?: boolean;
  /** Override orb diameter in px (e.g. hero layout). */
  sizePx?: number;
};

/**
 * Golden particle orb — tap to speak; pointer ripples locally on the surface (no follow).
 */
export function JarvisOrb({
  phase,
  levels = [],
  heardSpeech,
  voiceAck = 0,
  onActivate,
  disabled,
  statusLine,
  compact = false,
  displayOnly = false,
  particleOrb = false,
  sizePx: sizePxProp,
}: Props) {
  const [hovered, setHovered] = useState(false);
  const active = phase === "listening" || phase === "live";
  const think = phase === "processing" || phase === "transcribing";
  const err = phase === "error";
  const legacyPhase: "idle" | "listening" | "processing" | "live" =
    phase === "error" || phase === "transcribing"
      ? "processing"
      : phase === "listening" || phase === "live" || phase === "processing" || phase === "idle"
        ? phase
        : "idle";
  const peak = levels.length ? Math.max(...levels) : 0;
  const energy = hovered ? Math.max(peak, 0.42) : peak;
  const sizePx = sizePxProp ?? (compact ? ORB_SIZE_COMPACT : ORB_SIZE_DEFAULT);
  const glowPad = ORB_GLOW_PAD_PX;
  const frameSize = sizePx + glowPad * 2;

  const particleRef = useRef<ParticleOrbHandle | null>(null);
  const orbRef = useRef<HTMLElement | null>(null);
  const lastMouseRef = useRef({ x: 0, y: 0 });

  const updatePointer = useCallback((clientX: number, clientY: number) => {
    const el = orbRef.current;
    if (!el || !particleRef.current) return;
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const nx = (clientX - cx) / (rect.width / 2);
    const ny = (clientY - cy) / (rect.height / 2);
    const dist = Math.hypot(nx, ny);
    const vx = clientX - lastMouseRef.current.x;
    const vy = clientY - lastMouseRef.current.y;
    lastMouseRef.current = { x: clientX, y: clientY };

    if (dist > 1) {
      particleRef.current.setPointer(0, 0, false, 0, 0);
      setHovered(false);
      return;
    }

    setHovered(true);
    particleRef.current.setPointer(nx, ny, true, vx, vy);
  }, []);

  const onOrbMouseMove = useCallback(
    (e: MouseEvent) => {
      if (particleOrb) updatePointer(e.clientX, e.clientY);
      else setHovered(true);
    },
    [particleOrb, updatePointer],
  );

  const onOrbMouseLeave = useCallback(() => {
    setHovered(false);
    particleRef.current?.setPointer(0, 0, false, 0, 0);
  }, []);

  useEffect(() => {
    if (!particleOrb) return;
    particleRef.current?.setMicEnergy(Math.max(0, Math.min(1, energy * 1.15)));
  }, [energy, particleOrb]);

  const shellClass = `golden-orb-shell relative flex shrink-0 items-center justify-center overflow-visible rounded-full border-0 bg-transparent golden-orb-smooth-hover ${
    hovered ? "golden-orb-hovered" : ""
  } ${active ? "golden-orb-active" : ""} ${think ? "golden-orb-think" : ""}`;

  const glowStyle = {
    background: `radial-gradient(circle, rgba(251,191,36,${0.26 + energy * 0.45}) 0%, rgba(180,83,9,${0.08 + energy * 0.12}) 45%, transparent 70%)`,
    filter: `blur(${12 + energy * 6}px)`,
    transition: "filter 0.55s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.55s ease",
  };

  const orbVisual = particleOrb ? (
    <>
      <span className="pointer-events-none absolute inset-0 rounded-full" style={glowStyle} aria-hidden />
      <ParticleOrbCanvas
        ref={particleRef}
        phase={phase}
        voiceAck={voiceAck}
        micEnergy={energy}
        size={sizePx}
        className="relative z-10"
      />
    </>
  ) : (
    <>
      <span className="pointer-events-none absolute inset-0 rounded-full" style={glowStyle} aria-hidden />
      <GoldenOrbCore phase={legacyPhase} energy={energy} hovered={hovered} size={sizePx} />
      {active && heardSpeech ? (
        <span className="pointer-events-none absolute inset-0 rounded-full ring-2 ring-amber-200/40" aria-hidden />
      ) : null}
    </>
  );

  const interactiveOrb = displayOnly ? (
    <div
      ref={(el) => {
        orbRef.current = el;
      }}
      role="img"
      aria-label="Omniboard voice assistant"
      className={shellClass}
      style={{ width: sizePx, height: sizePx }}
      onMouseMove={onOrbMouseMove}
      onMouseLeave={onOrbMouseLeave}
    >
      {orbVisual}
    </div>
  ) : (
    <button
      type="button"
      ref={(el) => {
        orbRef.current = el;
      }}
      disabled={disabled}
      onClick={() => onActivate?.()}
      onMouseMove={onOrbMouseMove}
      onMouseLeave={onOrbMouseLeave}
      className={`${shellClass} focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400/40 disabled:cursor-not-allowed disabled:opacity-50`}
      style={{ width: sizePx, height: sizePx }}
      aria-label={
        err
          ? "Voice error — tap to retry"
          : active
            ? "Listening — tap again when done"
            : "Tap to speak"
      }
    >
      {orbVisual}
    </button>
  );

  return (
    <div className={`flex flex-col items-center overflow-visible ${compact ? "" : "gap-2"}`}>
      <div
        className="relative flex items-center justify-center overflow-visible"
        style={{ width: frameSize, height: frameSize, padding: glowPad }}
      >
        {interactiveOrb}
      </div>
      {statusLine && !displayOnly ? (
        <p
          className={`max-w-[min(420px,90vw)] text-center text-[11px] text-amber-200/70 ${compact ? "mt-1" : ""}`}
        >
          {statusLine}
        </p>
      ) : null}
    </div>
  );
}
