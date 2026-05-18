type Props = {
  levels: number[];
  active: boolean;
};

/** Mic level bars driven by real audio RMS (not decorative). */
export function WaveformBar({ levels, active }: Props) {
  return (
    <div
      className="flex h-7 items-end justify-center gap-0.5"
      role="meter"
      aria-label={active ? "Microphone level" : "Microphone idle"}
    >
      {levels.map((h, i) => (
        <span
          key={i}
          className={`w-1 rounded-full transition-[height,opacity] duration-75 ${
            active ? "bg-emerald-400/90" : "bg-zinc-600/50"
          }`}
          style={{ height: `${Math.round(h * 100)}%`, minHeight: 3 }}
        />
      ))}
    </div>
  );
}
