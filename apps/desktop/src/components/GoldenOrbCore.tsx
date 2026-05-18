import { useId, useMemo } from "react";

type Props = {
  phase: "idle" | "listening" | "processing" | "live";
  energy?: number;
  hovered?: boolean;
  size?: number;
};

function ringNodes(count: number, radius: number, cx = 50, cy = 50) {
  return Array.from({ length: count }, (_, i) => {
    const a = (i / count) * Math.PI * 2 - Math.PI / 2;
    return { x: cx + Math.cos(a) * radius, y: cy + Math.sin(a) * radius, i };
  });
}

/**
 * Dense golden lattice — multiple rings, cross-links, and node filaments.
 */
export function GoldenOrbCore({ phase, energy = 0, hovered = false, size = 112 }: Props) {
  const uid = useId().replace(/:/g, "");
  const active = phase === "listening" || phase === "live";
  const think = phase === "processing";
  const pulse = 0.5 + energy * 0.5 + (hovered ? 0.12 : 0);
  const breathe = Math.max(1, 2.6 - energy * 1.3 - (hovered ? 0.4 : 0));

  const coreColor = think ? "#fcd34d" : active ? "#fbbf24" : "#f59e0b";
  const rimOpacity = 0.4 + pulse * 0.5;

  const outer = useMemo(() => ringNodes(24, 44), []);
  const mid = useMemo(() => ringNodes(14, 30), []);
  const inner = useMemo(() => ringNodes(8, 17), []);

  const edges = useMemo(() => {
    const lines: { x1: number; y1: number; x2: number; y2: number; key: string }[] = [];
    for (let i = 0; i < outer.length; i += 1) {
      const a = outer[i];
      const b = outer[(i + 1) % outer.length];
      lines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y, key: `o-${i}` });
      const m = mid[i % mid.length];
      lines.push({ x1: a.x, y1: a.y, x2: m.x, y2: m.y, key: `om-${i}` });
    }
    for (let i = 0; i < mid.length; i += 1) {
      const a = mid[i];
      const b = mid[(i + 1) % mid.length];
      lines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y, key: `m-${i}` });
      const n = inner[i % inner.length];
      lines.push({ x1: a.x, y1: a.y, x2: n.x, y2: n.y, key: `mi-${i}` });
      lines.push({ x1: a.x, y1: a.y, x2: 50, y2: 50, key: `mc-${i}` });
    }
    for (let i = 0; i < inner.length; i += 1) {
      const a = inner[i];
      const b = inner[(i + 1) % inner.length];
      lines.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y, key: `i-${i}` });
    }
    return lines;
  }, [outer, mid, inner]);

  const allNodes = useMemo(() => [...outer, ...mid, ...inner], [outer, mid, inner]);

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      className="golden-orb-core pointer-events-none absolute inset-0"
      aria-hidden
      style={{ ["--golden-breathe" as string]: `${breathe}s` }}
    >
      <defs>
        <radialGradient id={`${uid}-core`} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#fffbeb" stopOpacity={0.98 * pulse} />
          <stop offset="30%" stopColor={coreColor} stopOpacity={0.9 * pulse} />
          <stop offset="65%" stopColor="#d97706" stopOpacity={0.4 * pulse} />
          <stop offset="100%" stopColor="#000" stopOpacity={0} />
        </radialGradient>
        <radialGradient id={`${uid}-halo`} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#fde68a" stopOpacity={0.55 * pulse} />
          <stop offset="100%" stopColor="#f59e0b" stopOpacity={0} />
        </radialGradient>
        <filter id={`${uid}-glow`}>
          <feGaussianBlur stdDeviation="1.8" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <circle cx="50" cy="50" r="48" fill={`url(#${uid}-halo)`} className="golden-halo-pulse" />

      <g className="golden-ring golden-ring-a" style={{ transformOrigin: "50px 50px" }} opacity={rimOpacity}>
        <ellipse cx="50" cy="50" rx="42" ry="16" fill="none" stroke="#fde68a" strokeWidth="0.5" opacity="0.65" />
        <ellipse cx="50" cy="50" rx="16" ry="42" fill="none" stroke="#fbbf24" strokeWidth="0.45" opacity="0.5" />
        <ellipse cx="50" cy="50" rx="36" ry="36" fill="none" stroke="#f59e0b" strokeWidth="0.35" opacity="0.35" />
      </g>

      <g className="golden-ring golden-ring-b" style={{ transformOrigin: "50px 50px" }} opacity={rimOpacity * 0.85}>
        <circle cx="50" cy="50" r="38" fill="none" stroke="#fcd34d" strokeWidth="0.4" strokeDasharray="2 4" />
        <circle cx="50" cy="50" r="26" fill="none" stroke="#fbbf24" strokeWidth="0.35" strokeDasharray="1.5 3.5" />
      </g>

      <g className="golden-ring golden-ring-c" style={{ transformOrigin: "50px 50px" }} opacity={rimOpacity * 0.7}>
        <circle cx="50" cy="50" r="44" fill="none" stroke="#fff7ed" strokeWidth="0.25" strokeDasharray="1 6" />
      </g>

      <g className="golden-lattice" filter={`url(#${uid}-glow)`} opacity={0.55 + pulse * 0.45}>
        {edges.map((e, i) => (
          <line
            key={e.key}
            x1={e.x1}
            y1={e.y1}
            x2={e.x2}
            y2={e.y2}
            stroke="#fef9c3"
            strokeWidth="0.3"
            className="golden-filament"
            style={{ animationDelay: `${(i % 12) * 0.06}s` }}
          />
        ))}
        {allNodes.map((n, i) => (
          <circle
            key={`n-${i}`}
            cx={n.x}
            cy={n.y}
            r={i < outer.length ? 1.1 : i < outer.length + mid.length ? 0.95 : 0.8}
            fill="#fffbeb"
            className="golden-spark"
            style={{ animationDelay: `${(i % 20) * 0.09}s` }}
          />
        ))}
      </g>

      <circle
        cx="50"
        cy="50"
        r="12"
        fill={`url(#${uid}-core)`}
        className="golden-core-breathe"
        style={{ transformOrigin: "50px 50px" }}
      />
    </svg>
  );
}
