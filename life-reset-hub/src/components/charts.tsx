import { cn } from "@/lib/utils";

/** Barras verticais simples com linha de meta opcional. */
export function BarChart({ data, goal, color = "var(--c-primary)", height = 140, format = (v: number) => String(v) }: {
  data: Array<{ label: string; value: number; highlight?: boolean; muted?: boolean }>;
  goal?: number;
  color?: string;
  height?: number;
  format?: (v: number) => string;
}) {
  const max = Math.max(goal ?? 0, ...data.map((d) => d.value), 1) * 1.1;
  return (
    <div className="relative" style={{ height: height + 34 }}>
      {goal ? (
        <div className="pointer-events-none absolute inset-x-0 z-10 border-t border-dashed border-ink/30" style={{ bottom: 34 + (goal / max) * height }}>
          <span className="absolute -top-4 right-0 bg-surface px-1 text-[10px] font-semibold text-muted">meta {format(goal)}</span>
        </div>
      ) : null}
      <div className="absolute inset-x-0 bottom-0 flex items-end gap-1.5" style={{ height: height + 34 }}>
        {data.map((d, i) => (
          <div key={i} className="flex min-w-0 flex-1 flex-col items-center justify-end gap-1">
            <span className="text-[9px] font-semibold text-faint">{d.value ? format(d.value) : ""}</span>
            <div className="w-full rounded-t-[5px] transition-all duration-500" style={{ height: Math.max(d.value ? 3 : 0, (d.value / max) * height), background: d.muted ? "var(--c-border)" : color, opacity: d.value ? 1 : 0 }} />
            <span className={cn("truncate text-[10px] font-semibold", d.highlight ? "text-primary" : "text-faint")}>{d.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Linha (SVG responsivo) para séries temporais, ex.: peso. */
export function LineChart({ points, goal, color = "var(--c-primary)", height = 180, unit = "" }: {
  points: Array<{ label: string; value: number }>;
  goal?: number | null;
  color?: string;
  height?: number;
  unit?: string;
}) {
  if (points.length === 0) return null;
  const W = 600, H = height, P = 28;
  const vals = points.map((p) => p.value).concat(goal ? [goal] : []);
  const min = Math.min(...vals), max = Math.max(...vals);
  const pad = Math.max(0.5, (max - min) * 0.15);
  const lo = min - pad, hi = max + pad;
  const x = (i: number) => (points.length === 1 ? W / 2 : P + (i * (W - 2 * P)) / (points.length - 1));
  const y = (v: number) => H - P - ((v - lo) / (hi - lo)) * (H - 2 * P);
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const area = `${path} L${x(points.length - 1)},${H - P} L${x(0)},${H - P} Z`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height }} preserveAspectRatio="none" role="img" aria-label="Gráfico de evolução">
      <defs>
        <linearGradient id="lc-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity="0.25" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {goal ? (
        <>
          <line x1={P} x2={W - P} y1={y(goal)} y2={y(goal)} stroke="var(--c-success)" strokeDasharray="6 5" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
          <text x={W - P} y={y(goal) - 6} textAnchor="end" fontSize="12" fill="var(--c-success)">meta {goal}{unit}</text>
        </>
      ) : null}
      <path d={area} fill="url(#lc-fill)" />
      <path d={path} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      {points.map((p, i) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(p.value)} r="4" fill="var(--c-surface)" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />
          {(i === 0 || i === points.length - 1 || points.length <= 8) && (
            <>
              <text x={x(i)} y={y(p.value) - 10} textAnchor="middle" fontSize="12" fontWeight="600" fill="var(--c-text)">{p.value}</text>
              <text x={x(i)} y={H - 8} textAnchor="middle" fontSize="11" fill="var(--c-text-faint)">{p.label}</text>
            </>
          )}
        </g>
      ))}
    </svg>
  );
}
