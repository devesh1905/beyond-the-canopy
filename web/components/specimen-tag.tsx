import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * The specimen tag: a museum label for one observation. Catalogue number,
 * the name as a taxonomist writes it, the collecting data in columns, then
 * the analyst's note under a rule.
 */
export function SpecimenTag({
  catalogue,
  common,
  scientific,
  fields,
  chips,
  note,
  noteBy,
  aside,
  children,
  className,
  headingLevel = 2,
}: {
  catalogue: string;
  common: string;
  scientific?: string | null;
  fields: { label: string; value: ReactNode }[];
  chips?: ReactNode;
  note?: string | null;
  /** Who wrote the note, shown above it. */
  noteBy?: string;
  aside?: ReactNode;
  children?: ReactNode;
  className?: string;
  headingLevel?: 2 | 3;
}) {
  const H = headingLevel === 2 ? "h2" : "h3";
  return (
    <article className={cn("relative min-w-0 rounded-panel border border-edge/60 bg-panel p-5", className)}>
      {/* The string hole of a field label. */}
      <span aria-hidden className="absolute right-5 top-5 size-3 rounded-full border border-edge bg-ground" />
      <div className="flex items-start justify-between gap-4 pr-6">
        <p className="min-w-0 truncate font-mono text-[13px] text-muted" title={catalogue}>
          <span className="sr-only">Catalogue number </span>
          {catalogue}
        </p>
        {aside}
      </div>
      <H className="mt-2 font-display text-[26px] leading-tight text-ink">{common}</H>
      {scientific ? <p className="text-[15px] font-medium italic text-muted">{scientific}</p> : null}
      <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2 border-t border-rule pt-3 sm:grid-cols-3">
        {fields.map((f) => (
          <div key={f.label} className="min-w-0">
            <dt className="text-[13px] text-muted">{f.label}</dt>
            <dd className="truncate text-sm text-ink">{f.value}</dd>
          </div>
        ))}
      </dl>
      {chips ? <div className="mt-4 flex flex-wrap gap-1.5">{chips}</div> : null}
      {note ? (
        <div className="mt-4 border-t border-rule pt-3">
          {noteBy ? <p className="text-[13px] text-muted">{noteBy}</p> : null}
          <p className="mt-1 max-w-[65ch] whitespace-pre-line text-sm leading-relaxed text-ink">{note}</p>
        </div>
      ) : null}
      {children}
    </article>
  );
}
