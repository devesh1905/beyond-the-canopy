import type { ReactNode } from "react";
import { BUCKET_HELP, BUCKET_LABEL, BUCKET_SHAPE, BUCKET_VAR } from "@/lib/buckets";
import { when } from "@/lib/format";
import type { Bucket, SourceInfo } from "@/lib/types";
import { cn } from "@/lib/utils";
import { RollingNumber } from "./ui/metric-card";

/** The shape that goes with each bucket, so colour is never the only cue. */
export function BucketGlyph({ bucket, size = 10 }: { bucket: Bucket; size?: number }) {
  const shape = BUCKET_SHAPE[bucket];
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 10 10" className="shrink-0" style={{ color: BUCKET_VAR[bucket] }}>
      {shape === "circle" && <circle cx="5" cy="5" r="4.2" fill="currentColor" />}
      {shape === "diamond" && <path d="M5 0.5 9.5 5 5 9.5 0.5 5Z" fill="currentColor" />}
      {shape === "triangle" && <path d="M5 0.8 9.6 9.2H0.4Z" fill="currentColor" />}
      {shape === "square" && <rect x="1" y="1" width="8" height="8" fill="currentColor" />}
    </svg>
  );
}

const CHIP: Record<Bucket, string> = {
  known: "bg-known-wash text-known-ink",
  uncertain: "bg-uncertain-wash text-uncertain-ink",
  possibly_new: "bg-new-wash text-new-ink",
  noise: "bg-noise-wash text-noise-ink",
};

export function BucketChip({ bucket }: { bucket: Bucket }) {
  return (
    <span
      title={BUCKET_HELP[bucket]}
      className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[13px] font-medium", CHIP[bucket])}
    >
      <BucketGlyph bucket={bucket} />
      {BUCKET_LABEL[bucket]}
    </span>
  );
}

type Tone = "neutral" | "alert" | "accent";
export function Chip({ children, tone = "neutral", title }: { children: ReactNode; tone?: Tone; title?: string }) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[13px]",
        tone === "neutral" && "border-rule bg-panel-2 text-ink",
        tone === "alert" && "border-ember/50 bg-ember-wash text-ember",
        tone === "accent" && "border-accent/40 bg-accent-wash text-ink",
      )}
    >
      {children}
    </span>
  );
}

export function Panel({
  title,
  aside,
  children,
  className,
  id,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section id={id} className={cn("min-w-0 rounded-panel border border-rule bg-panel shadow-card p-5 sm:p-6", className)}>
      {title || aside ? (
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          {title ? <h2 className="font-display text-xl text-ink">{title}</h2> : <span />}
          {aside ? <div className="text-sm text-muted">{aside}</div> : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function PageHeader({
  title,
  lede,
  info,
  children,
}: {
  title: string;
  lede: string;
  /** Leave out on pages that do not read the observation set. */
  info?: SourceInfo;
  children?: ReactNode;
}) {
  return (
    <header className="relative mb-8 overflow-hidden">
      {children}
      <div className="relative">
        <h1 className="font-display text-[clamp(2rem,4vw,3.1rem)] leading-[1.05] text-ink">{title}</h1>
        <p className="mt-3 max-w-[62ch] text-[17px] leading-relaxed text-muted">{lede}</p>
        {info ? (
          <p className="mt-4 text-sm text-muted" role="status">
            <span className={cn("font-medium", info.source === "live" ? "text-accent" : "text-ink")}>
              {info.source === "live" ? "Live" : "Mock"}
            </span>{" "}
            {info.source === "live" ? "outputs/" : "outputs/mock/"}, {info.count.toLocaleString("en-US")} observations
            {info.generatedAt ? `, exported ${when(info.generatedAt)}` : ""}
            {info.fellBack ? ". Live files are missing, so the demo set is shown." : ""}
          </p>
        ) : null}
      </div>
    </header>
  );
}

export interface Stat {
  label: string;
  value: string;
  note?: string;
  title?: string;
}

/** One panel, hairlines between figures: not a row of identical boxes. */
export function StatStrip({ stats }: { stats: Stat[] }) {
  return (
    <dl className="mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-panel border border-rule bg-rule shadow-card sm:grid-cols-[repeat(auto-fit,minmax(150px,1fr))] max-sm:[&>*:last-child:nth-child(odd)]:col-span-2">
      {stats.map((s) => (
        <div key={s.label} title={s.title} className="min-w-0 bg-panel px-5 py-4">
          <dt className="truncate text-sm text-muted">{s.label}</dt>
          <dd className="mt-1 font-display text-[28px] leading-none text-ink">
            <span className="sr-only">{s.value}</span>
            <RollingNumber value={s.value} />
          </dd>
          {s.note ? <dd className="mt-1.5 truncate text-[13px] text-muted">{s.note}</dd> : null}
        </div>
      ))}
    </dl>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-tag border border-dashed border-edge px-4 py-6 text-center text-sm text-muted">{children}</p>;
}

export function Note({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "alert" }) {
  return (
    <p
      role="note"
      className={cn(
        "rounded-tag px-3 py-2 text-sm leading-snug",
        tone === "alert" ? "bg-ember-wash text-ink" : "bg-panel-2 text-muted",
      )}
    >
      {children}
    </p>
  );
}
