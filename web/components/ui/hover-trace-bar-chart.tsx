"use client";

/**
 * Hover-trace bar chart, from the component prompt in docs/design-references.md.
 * Ported for Beyond the Canopy: generic data, no @number-flow (a Motion spring
 * drives the readout), no shadcn chart util, palette tokens, and a keyboard
 * path (arrow keys move the highlight) plus a screen-reader list.
 */

import { useMotionValueEvent, useSpring } from "motion/react";
import * as React from "react";
import { Bar, BarChart, Rectangle, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { cn } from "@/lib/utils";

export interface TraceDatum {
  label: string;
  /** Short axis label; defaults to label. */
  short?: string;
  value: number | null;
  /** Optional second line in the readout, e.g. "3 clips". */
  note?: string;
  /** Bar colour (a CSS var); defaults to the ink. */
  color?: string;
}

export interface HoverTraceBarChartProps {
  title: string;
  data: TraceDatum[];
  /** Upper bound of the y axis; bars always start at zero. */
  max?: number;
  format?: (v: number) => string;
  /** Which bar is lit at rest; the tallest by default. */
  restIndex?: number;
  height?: number;
  className?: string;
  caption?: React.ReactNode;
}

const defaultFormat = (v: number) => `${Math.round(v * 100)}%`;

export function HoverTraceBarChart({
  title,
  data,
  max = 1,
  format = defaultFormat,
  restIndex,
  height = 220,
  className,
  caption,
}: HoverTraceBarChartProps) {
  const rows = React.useMemo(() => data.map((d) => ({ ...d, v: d.value ?? 0 })), [data]);
  const rest = React.useMemo(() => {
    if (restIndex != null && rows[restIndex]) return restIndex;
    return rows.reduce((best, r, i) => (r.v > (rows[best]?.v ?? -1) ? i : best), 0);
  }, [rows, restIndex]);
  const [active, setActive] = React.useState<number | null>(null);
  const shown = active ?? rest;
  const sel = rows[shown];

  const spring = useSpring(sel?.v ?? 0, { stiffness: 110, damping: 20 });
  const [traceY, setTraceY] = React.useState(sel?.v ?? 0);
  useMotionValueEvent(spring, "change", (v) => setTraceY(v));
  React.useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) spring.jump(sel?.v ?? 0);
    else spring.set(sel?.v ?? 0);
  }, [sel?.v, spring]);

  const onKey = (e: React.KeyboardEvent) => {
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!step || !rows.length) return;
    e.preventDefault();
    setActive(((shown + step) % rows.length + rows.length) % rows.length);
  };

  return (
    <figure className={cn("flex flex-col", className)}>
      <div className="mb-3" aria-live="polite">
        <div className="flex items-start justify-between gap-4">
          <figcaption className="min-w-0">
            <span className="block font-display text-xl text-ink">{title}</span>
            {caption ? <span className="mt-0.5 block text-sm text-muted">{caption}</span> : null}
          </figcaption>
          <p className="shrink-0 font-display text-3xl leading-none text-ink tabular-nums">
            {sel && sel.value != null ? format(sel.v) : "-"}
          </p>
        </div>
        <p className="mt-2 min-h-5 text-[13px] text-muted">
          <span className="text-ink">{sel?.label}</span>
          {sel?.note ? `, ${sel.note}` : ""}
        </p>
      </div>
      <div
        role="group"
        tabIndex={0}
        aria-label={`${title}. Arrow keys move between bars.`}
        onKeyDown={onKey}
        onBlur={() => setActive(null)}
        className="rounded-tag"
        style={{ height }}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={rows}
            margin={{ left: 4, right: 8, top: 10, bottom: 0 }}
            onMouseMove={(state) => {
              const i = state?.activeTooltipIndex;
              if (i != null) setActive(Number(i));
            }}
            onMouseLeave={() => setActive(null)}
          >
            <XAxis
              dataKey={(d: TraceDatum) => d.short ?? d.label}
              tickLine={false}
              axisLine={{ stroke: "var(--color-rule)" }}
              tickMargin={8}
              interval={0}
              tick={{ fill: "var(--color-muted)", fontSize: 12 }}
            />
            <YAxis hide domain={[0, max]} />
            <Tooltip cursor={false} content={() => null} />
            <Bar
              dataKey="v"
              isAnimationActive={false}
              shape={(props: unknown) => {
                const p = props as { x: number; y: number; width: number; height: number; index: number; payload: TraceDatum & { v: number } };
                const lit = p.index === shown;
                return (
                  <g>
                    <Rectangle x={p.x} y={0} width={p.width} height={p.y + p.height} fill="transparent" />
                    <Rectangle
                      x={p.x}
                      y={p.y}
                      width={p.width}
                      height={Math.max(0, p.height)}
                      radius={[2, 2, 0, 0]}
                      fill={p.payload.color ?? "var(--color-ink)"}
                      fillOpacity={lit ? 1 : 0.28}
                      className="transition-[fill-opacity] duration-200"
                    />
                  </g>
                );
              }}
            />
            <ReferenceLine y={traceY} stroke="var(--color-ink)" strokeOpacity={0.6} strokeDasharray="3 3" ifOverflow="extendDomain" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="sr-only">
        {rows.map((r) => (
          <li key={r.label}>
            {r.label}: {r.value == null ? "no value" : format(r.v)}
            {r.note ? `, ${r.note}` : ""}
          </li>
        ))}
      </ul>
    </figure>
  );
}

export default HoverTraceBarChart;
