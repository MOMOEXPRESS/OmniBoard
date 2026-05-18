/**
 * Omniboard gold particle orb — adapted from ethanplusai/jarvis orb.ts (Three.js).
 */

import * as THREE from "three";

export type ParticleOrbState = "idle" | "listening" | "thinking" | "speaking" | "error" | "transcribing";

export type ParticleOrbOptions = {
  width: number;
  height: number;
  /** Primary particle / line color (Omniboard gold). */
  color?: number;
};

export interface ParticleOrb {
  setState(s: ParticleOrbState): void;
  /** Brief green flash when mic first detects speech (0–1 strength). */
  setVoiceAck(strength: number): void;
  /** Continuous mic energy input (0–1 strength). */
  setMicEnergy(strength: number): void;
  setAnalyser(a: AnalyserNode | null): void;
  /** Normalized pointer from orb center (-1..1). vx/vy are recent px/frame deltas. */
  setPointer(nx: number, ny: number, active: boolean, vx?: number, vy?: number): void;
  /** Stop RAF/render loop when tab or window is hidden. */
  setPaused(paused: boolean): void;
  destroy(): void;
}

const GOLD = 0xfbbf24;
const GOLD_BRIGHT = 0xfcd34d;
const GOLD_DEEP = 0xf59e0b;
const GREEN_ACK = 0x4ade80;
const RED_ERROR = 0xef4444;

export function createParticleOrb(
  canvas: HTMLCanvasElement,
  options: ParticleOrbOptions,
): ParticleOrb {
  let destroyed = false;
  const N = 1400;
  const primaryColor = options.color ?? GOLD;

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(options.width, options.height, false);
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, options.width / options.height, 1, 500);
  camera.position.z = 72;

  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(N * 3);
  const vel = new Float32Array(N * 3);
  const phase = new Float32Array(N);

  for (let i = 0; i < N; i++) {
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    const r = Math.pow(Math.random(), 0.5) * 22;
    pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = r * Math.cos(phi);
    phase[i] = Math.random() * 1000;
  }

  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));

  const sizeScale = options.width / 148;
  const mat = new THREE.PointsMaterial({
    color: primaryColor,
    size: 0.45 * sizeScale,
    transparent: true,
    opacity: 0.65,
    sizeAttenuation: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });

  const points = new THREE.Points(geo, mat);
  scene.add(points);

  const MAX_LINES = 6000;
  const linePos = new Float32Array(MAX_LINES * 6);
  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute("position", new THREE.BufferAttribute(linePos, 3));
  lineGeo.setDrawRange(0, 0);

  const lineMat = new THREE.LineBasicMaterial({
    color: primaryColor,
    transparent: true,
    opacity: 0,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });

  const lines = new THREE.LineSegments(lineGeo, lineMat);
  scene.add(lines);

  let state: ParticleOrbState = "idle";
  let targetRadius = 22;
  let currentRadius = 22;
  let targetSpeed = 0.3;
  let currentSpeed = 0.3;
  let targetBright = 0.65;
  let currentBright = 0.65;
  let lineAmount = 0;
  let targetLineAmount = 0;
  let lineDistance = 7;

  let spinX = 0;
  let spinY = 0;
  let spinZ = 0;
  let transitionEnergy = 0;
  let lastState: ParticleOrbState = "idle";
  let cloudZ = 0;
  let cloudZVel = 0;

  let analyser: AnalyserNode | null = null;
  let freqData = new Uint8Array(64);
  let bass = 0;
  let mid = 0;

  let ptrX = 0;
  let ptrY = 0;
  let ptrVX = 0;
  let ptrVY = 0;
  let voiceAckStrength = 0;
  let micEnergy = 0;
  let ptrActive = false;
  let smoothPtrX = 0;
  let smoothPtrY = 0;
  let smoothPtrVX = 0;
  let smoothPtrVY = 0;

  const clock = new THREE.Clock();
  let raf = 0;
  let paused = false;

  const baseColor = new THREE.Color(primaryColor);
  const brightColor = new THREE.Color(GOLD_BRIGHT);
  const deepColor = new THREE.Color(GOLD_DEEP);

  function scheduleFrame() {
    if (destroyed || paused) return;
    raf = requestAnimationFrame(animate);
  }

  function animate() {
    if (destroyed || paused) return;
    const t = clock.getElapsedTime();

    switch (state) {
      case "idle":
        targetRadius = 24;
        targetSpeed = 0.2;
        targetBright = 0.55;
        targetLineAmount = 0.12;
        break;
      case "listening":
        targetRadius = 20 - micEnergy * 1.8;
        targetSpeed = 0.32 + micEnergy * 0.25;
        targetBright = 0.7 + micEnergy * 0.15;
        targetLineAmount = 0.35 + micEnergy * 0.35;
        break;
      case "thinking":
        targetRadius = 15;
        targetSpeed = 0.48;
        targetBright = 0.75;
        targetLineAmount = 0.95;
        break;
      case "speaking":
        targetRadius = 17;
        targetSpeed = 0.22;
        targetBright = 0.72;
        targetLineAmount = 0.75;
        break;
      case "transcribing":
        targetRadius = 18;
        targetSpeed = 0.4;
        targetBright = 0.68;
        targetLineAmount = 0.55;
        break;
      case "error":
        targetRadius = 22;
        targetSpeed = 0.15;
        targetBright = 0.85;
        targetLineAmount = 0.2;
        break;
    }

    voiceAckStrength *= 0.9;
    micEnergy *= 0.88;

    currentRadius += (targetRadius - currentRadius) * 0.03;
    currentSpeed += (targetSpeed - currentSpeed) * 0.03;
    currentBright += (targetBright - currentBright) * 0.03;
    lineAmount += (targetLineAmount - lineAmount) * 0.03;

    if (state !== lastState) {
      transitionEnergy = 1;
      lastState = state;
    }
    transitionEnergy *= 0.985;
    if (transitionEnergy > 0.05) {
      spinX += transitionEnergy * 0.012 * Math.sin(t * 1.7);
      spinY += transitionEnergy * 0.015;
      spinZ += transitionEnergy * 0.008 * Math.cos(t * 1.3);
    }

    const ptrLerp = ptrActive ? 0.22 : 0.12;
    smoothPtrX += (ptrX - smoothPtrX) * ptrLerp;
    smoothPtrY += (ptrY - smoothPtrY) * ptrLerp;
    smoothPtrVX += (ptrVX - smoothPtrVX) * 0.25;
    smoothPtrVY += (ptrVY - smoothPtrVY) * 0.25;
    if (!ptrActive) {
      smoothPtrX *= 0.9;
      smoothPtrY *= 0.9;
      smoothPtrVX *= 0.88;
      smoothPtrVY *= 0.88;
    }

    camera.position.x *= 0.9;
    camera.position.y *= 0.9;
    camera.lookAt(0, 0, 0);

    let touchX = 0;
    let touchY = 0;
    let touchZ = 0;
    let touchAmount = 0;
    const ptrR2 = smoothPtrX * smoothPtrX + smoothPtrY * smoothPtrY;
    if (ptrActive && ptrR2 <= 1) {
      const zNorm = Math.sqrt(Math.max(0.02, 1 - ptrR2));
      const R = currentRadius * 1.02;
      touchX = smoothPtrX * R;
      touchY = -smoothPtrY * R;
      touchZ = zNorm * R;
      touchAmount = 1;
    } else {
      touchAmount *= 0.88;
    }

    const moveEnergy = Math.min(2, Math.hypot(smoothPtrVX, smoothPtrVY) * 0.04);
    const patchRadius = currentRadius * 0.38;

    bass = 0;
    mid = 0;
    if (analyser) {
      analyser.getByteFrequencyData(freqData);
      let bSum = 0;
      let mSum = 0;
      for (let i = 0; i < 8; i++) bSum += freqData[i];
      for (let i = 8; i < 24; i++) mSum += freqData[i];
      bass = bSum / (8 * 255);
      mid = mSum / (16 * 255);
    }

    let zTarget = Math.sin(t * 0.12) * 6;
    if (state === "thinking") zTarget = Math.sin(t * 0.3) * 12;
    else if (state === "speaking") zTarget = Math.sin(t * 0.15) * 5 - bass * 8;
    cloudZVel += (zTarget - cloudZ) * 0.01;
    cloudZVel *= 0.94;
    cloudZ += cloudZVel;

    points.rotation.x = spinX;
    points.rotation.y = spinY;
    points.rotation.z = spinZ;
    points.position.z = cloudZ;
    lines.rotation.copy(points.rotation);
    lines.position.z = cloudZ;

    const p = geo.getAttribute("position") as THREE.BufferAttribute;
    const a = p.array as Float32Array;

    for (let i = 0; i < N; i++) {
      const i3 = i * 3;
      let x = a[i3];
      let y = a[i3 + 1];
      let z = a[i3 + 2];
      const px = phase[i];

      vel[i3] += Math.sin(t * 0.05 + px) * 0.001 * currentSpeed;
      vel[i3 + 1] += Math.cos(t * 0.06 + px * 1.3) * 0.001 * currentSpeed;
      vel[i3 + 2] += Math.sin(t * 0.055 + px * 0.7) * 0.001 * currentSpeed;

      const dist = Math.sqrt(x * x + y * y + z * z) || 0.01;
      const pull = Math.max(0, dist - currentRadius) * 0.0025 + 0.00035;
      vel[i3] -= (x / dist) * pull;
      vel[i3 + 1] -= (y / dist) * pull;
      vel[i3 + 2] -= (z / dist) * pull;

      if (bass > 0.05) {
        vel[i3] += (x / dist) * bass * 0.018;
        vel[i3 + 1] += (y / dist) * bass * 0.018;
        vel[i3 + 2] += (z / dist) * bass * 0.018;
      }

      if (touchAmount > 0.06) {
        const dx = x - touchX;
        const dy = y - touchY;
        const dz = z - touchZ;
        const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (d < patchRadius) {
          const w = 1 - d / patchRadius;
          const w2 = w * w;
          const nx = x / dist;
          const ny = y / dist;
          const nz = z / dist;
          vel[i3] += nx * w2 * (0.042 + moveEnergy * 0.012);
          vel[i3 + 1] += ny * w2 * (0.042 + moveEnergy * 0.012);
          vel[i3 + 2] += nz * w2 * (0.042 + moveEnergy * 0.012);
          vel[i3] += smoothPtrVX * w2 * 0.0001;
          vel[i3 + 1] += -smoothPtrVY * w2 * 0.0001;
        }
      }

      vel[i3] *= 0.992;
      vel[i3 + 1] *= 0.992;
      vel[i3 + 2] *= 0.992;
      a[i3] += vel[i3];
      a[i3 + 1] += vel[i3 + 1];
      a[i3 + 2] += vel[i3 + 2];
    }
    p.needsUpdate = true;

    if (lineAmount > 0.02) {
      const lp = lineGeo.getAttribute("position") as THREE.BufferAttribute;
      const la = lp.array as Float32Array;
      let lineCount = 0;
      const maxDist = lineDistance * (1 + bass * 0.4);
      const maxDistSq = maxDist * maxDist;
      const step = Math.max(1, Math.floor(N / 500));

      for (let i = 0; i < N && lineCount < MAX_LINES; i += step) {
        const i3 = i * 3;
        const x1 = a[i3];
        const y1 = a[i3 + 1];
        const z1 = a[i3 + 2];
        for (let j = i + step; j < N && lineCount < MAX_LINES; j += step) {
          const j3 = j * 3;
          const dx = a[j3] - x1;
          const dy = a[j3 + 1] - y1;
          const dz = a[j3 + 2] - z1;
          if (dx * dx + dy * dy + dz * dz < maxDistSq) {
            const idx = lineCount * 6;
            la[idx] = x1;
            la[idx + 1] = y1;
            la[idx + 2] = z1;
            la[idx + 3] = a[j3];
            la[idx + 4] = a[j3 + 1];
            la[idx + 5] = a[j3 + 2];
            lineCount++;
          }
        }
      }
      lineGeo.setDrawRange(0, lineCount * 2);
      lp.needsUpdate = true;
      lineMat.opacity = lineAmount * 0.14;
    } else {
      lineGeo.setDrawRange(0, 0);
    }

    mat.opacity = currentBright + bass * 0.1 + touchAmount * 0.12 + micEnergy * 0.1;
    const ackColor = new THREE.Color(GREEN_ACK);
    const errColor = new THREE.Color(RED_ERROR);
    if (state === "error") mat.color.lerp(errColor, 0.08);
    else if (voiceAckStrength > 0.02) mat.color.lerp(ackColor, 0.12 * voiceAckStrength);
    else if (state === "thinking" || state === "transcribing") mat.color.lerp(brightColor, 0.02);
    else if (state === "speaking") mat.color.lerp(deepColor, 0.02);
    else mat.color.lerp(baseColor, 0.02);
    lineMat.color.copy(mat.color);

    renderer.render(scene, camera);
    scheduleFrame();
  }

  function resize() {
    const w = options.width;
    const h = options.height;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  }

  scheduleFrame();

  return {
    setState(s: ParticleOrbState) {
      state = s;
    },
    setPaused(next: boolean) {
      paused = next;
      if (paused) {
        cancelAnimationFrame(raf);
        raf = 0;
      } else if (!destroyed) {
        scheduleFrame();
      }
    },
    setVoiceAck(strength: number) {
      voiceAckStrength = Math.max(voiceAckStrength, Math.min(1, strength));
    },
    setMicEnergy(strength: number) {
      micEnergy = Math.max(micEnergy, Math.min(1, strength));
    },
    setAnalyser(a: AnalyserNode | null) {
      analyser = a;
      if (a) freqData = new Uint8Array(a.frequencyBinCount);
    },
    setPointer(nx: number, ny: number, active: boolean, vx = 0, vy = 0) {
      ptrX = Math.max(-1.35, Math.min(1.35, nx));
      ptrY = Math.max(-1.35, Math.min(1.35, ny));
      ptrActive = active;
      ptrVX = vx;
      ptrVY = vy;
    },
    destroy() {
      destroyed = true;
      cancelAnimationFrame(raf);
      renderer.dispose();
      geo.dispose();
      mat.dispose();
      lineGeo.dispose();
      lineMat.dispose();
    },
  };
}
