import type { PropsWithChildren } from "react";

type Props = PropsWithChildren<{
  title?: string;
  className?: string;
}>;

/**
 * Reusable glassmorphism surface — composes the global `.glass-panel` class.
 */
export function GlassCard({ title, children, className = "" }: Props) {
  return (
    <div className={`glass-panel rounded-2xl p-4 transition-all duration-300 ${className}`}>
      {title ? (
        <h3 className="mb-3 border-b border-white/[0.06] pb-2 font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-300">
          {title}
        </h3>
      ) : null}
      {children}
    </div>
  );
}
