import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";

import { ORB_SIZE_DEFAULT } from "../lib/orbSizing";
import { createParticleOrb, type ParticleOrb, type ParticleOrbState } from "../lib/particleOrb";

type OrbPhase = "idle" | "listening" | "processing" | "live" | "error" | "transcribing";

export type ParticleOrbHandle = {
  setPointer: ParticleOrb["setPointer"];
  setVoiceAck: ParticleOrb["setVoiceAck"];
  setMicEnergy: ParticleOrb["setMicEnergy"];
};

type Props = {
  phase: OrbPhase;
  voiceAck?: number;
  micEnergy?: number;
  size?: number;
  className?: string;
};

function mapPhase(phase: OrbPhase): ParticleOrbState {
  if (phase === "error") return "error";
  if (phase === "transcribing") return "transcribing";
  if (phase === "processing") return "thinking";
  if (phase === "listening" || phase === "live") return "listening";
  return "idle";
}

/** Three.js gold particle orb — reacts to pointer via `setPointer`. */
export const ParticleOrbCanvas = forwardRef<ParticleOrbHandle, Props>(function ParticleOrbCanvas(
  { phase, voiceAck = 0, micEnergy = 0, size = ORB_SIZE_DEFAULT, className = "" },
  ref,
) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const orbRef = useRef<ParticleOrb | null>(null);

  useImperativeHandle(
    ref,
    () => ({
      setPointer: (nx, ny, active, vx, vy) => {
        orbRef.current?.setPointer(nx, ny, active, vx, vy);
      },
      setVoiceAck: (s) => {
        orbRef.current?.setVoiceAck(s);
      },
      setMicEnergy: (s) => {
        orbRef.current?.setMicEnergy(s);
      },
    }),
    [],
  );

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const orb = createParticleOrb(canvas, { width: size, height: size });
    orbRef.current = orb;
    return () => {
      orb.destroy();
      orbRef.current = null;
    };
  }, [size]);

  useEffect(() => {
    orbRef.current?.setState(mapPhase(phase));
  }, [phase]);

  useEffect(() => {
    if (voiceAck > 0) orbRef.current?.setVoiceAck(voiceAck);
  }, [voiceAck]);

  useEffect(() => {
    if (micEnergy > 0) orbRef.current?.setMicEnergy(micEnergy);
  }, [micEnergy]);

  useEffect(() => {
    const syncPaused = () => {
      orbRef.current?.setPaused(document.hidden);
    };
    syncPaused();
    document.addEventListener("visibilitychange", syncPaused);
    return () => document.removeEventListener("visibilitychange", syncPaused);
  }, []);

  return (
    <canvas
      ref={canvasRef}
      width={size}
      height={size}
      className={`block rounded-full ${className}`}
      style={{ width: size, height: size }}
      aria-hidden
    />
  );
});
