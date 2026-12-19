"use client";

import { useMemo, useRef, useState } from "react";
import { BucketGlyph, Empty } from "@/components/kit";
import { BUCKET_LABEL, BUCKET_VAR, BUCKETS } from "@/lib/buckets";
import { dayKey, fixed, pct, when } from "@/lib/format";
import type { Bucket, Observation } from "@/lib/types";
import { cn } from "@/lib/utils";
import { ObservationDetail } from "./observation-detail";

const PAGE = 60;
const field = "min-h-11 w-full rounded-tag border border-edge bg-panel px-3 text-sm text-ink";

export function BucketToggles({
  value,
  onChange,
  legend = "Bucket",
}: {
  value: Set<Bucket>;
  onChange: (v: Set<Bucket>) => void;
  legend?: string;
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1.5 text-[13px] text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-1.5">
        {BUCKETS.map((b) => {
          const on = value.has(b);
          return (
            <button
              key={b}
              type="button"
              aria-pressed={on}
              onClick={() => {
                const next = new Set(value);
                if (on) next.delete(b);
                else next.add(b);
                onChange(next);
              }}
              className={cn(
                "flex min-h-11 items-center gap-2 rounded-tag border px-3 text-sm transition-colors",
                on ? "border-edge bg-panel-2 text-ink" : "border-rule text-muted hover:text-ink",
              )}
            >
              <span className={cn(!on && "opacity-40")}>
                <BucketGlyph bucket={b} />
              </span>
              {BUCKET_LABEL[b]}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function SpeciesExplorer({ rows }: { rows: Observation[] }) {
  const [buckets, setBuckets] = useState<Set<Bucket>>(new Set(BUCKETS));
  const [species, setSpecies] = useState("");
  const [site, setSite] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [minConf, setMinConf] = useState(0);
  const [shown, setShown] = useState(PAGE);
  const [selected, setSelected] = useState<string | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  const byId = useMemo(() => new Map(rows.map((r) => [r.obs_id, r])), [rows]);
  const speciesOpts = useMemo(() => [...new Set(rows.map((r) => r.pred_label).filter(Boolean) as string[])].sort(), [rows]);
  const siteOpts = useMemo(() => [...new Set(rows.map((r) => r.site_id).filter(Boolean) as string[])].sort(), [rows]);
  const days = useMemo(() => rows.map((r) => dayKey(r.timestamp)).filter(Boolean).sort() as string[], [rows]);

  const filtered = useMemo(() => {
    return rows
      .filter((r) => buckets.has(r.bucket))
      .filter((r) => !species || r.pred_label === species)
      .filter((r) => !site || r.site_id === site)
      .filter((r) => {
        if (!from && !to) return true;
        const d = dayKey(r.timestamp);
        if (!d) return false;
        return (!from || d >= from) && (!to || d <= to);
      })
      .filter((r) => (r.confidence ?? 0) >= minConf)
      .sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0));
  }, [rows, buckets, species, site, from, to, minConf]);

  const anyTime = filtered.some((r) => !!r.timestamp);
  const current = (selected && byId.get(selected)) || filtered[0] || null;

  const choose = (id: string) => {
    setSelected(id);
    if (window.matchMedia("(max-width: 1023px)").matches) {
      requestAnimationFrame(() => detailRef.current?.scrollIntoView({ block: "start" }));
    }
  };

  const reset = () => {
    setBuckets(new Set(BUCKETS));
    setSpecies("");
    setSite("");
    setFrom("");
    setTo("");
    setMinConf(0);
  };

  return (
    <>
      <section aria-label="Filters" className="mb-6 rounded-panel border border-rule bg-panel shadow-card p-5">
        <div className="grid gap-4 lg:grid-cols-[auto_minmax(0,1fr)_minmax(0,1fr)]">
          <BucketToggles value={buckets} onChange={setBuckets} />
          <label className="min-w-0 text-[13px] text-muted">
            Species
            <select className={cn(field, "mt-1.5")} value={species} onChange={(e) => setSpecies(e.target.value)}>
              <option value="">All species ({speciesOpts.length})</option>
              {speciesOpts.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label className="min-w-0 text-[13px] text-muted">
            Site
            <select className={cn(field, "mt-1.5")} value={site} onChange={(e) => setSite(e.target.value)}>
              <option value="">All sites ({siteOpts.length})</option>
              {siteOpts.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.4fr)_auto] lg:items-end">
          <label className="min-w-0 text-[13px] text-muted">
            Captured from
            <input type="date" className={cn(field, "mt-1.5")} value={from} min={days[0]} max={days.at(-1)} onChange={(e) => setFrom(e.target.value)} />
          </label>
          <label className="min-w-0 text-[13px] text-muted">
            Captured to
            <input type="date" className={cn(field, "mt-1.5")} value={to} min={days[0]} max={days.at(-1)} onChange={(e) => setTo(e.target.value)} />
          </label>
          <label className="min-w-0 text-[13px] text-muted">
            Confidence at least <span className="font-medium text-ink">{Math.round(minConf * 100)}%</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={minConf}
              onChange={(e) => setMinConf(Number(e.target.value))}
              className="mt-1.5 block h-11 w-full"
            />
          </label>
          <button type="button" onClick={reset} className="min-h-11 rounded-tag border border-edge px-4 text-sm text-ink hover:bg-panel-2">
            Clear filters
          </button>
        </div>
      </section>

      <p className="mb-3 text-sm text-muted" role="status">
        Showing {filtered.length.toLocaleString("en-US")} of {rows.length.toLocaleString("en-US")} observations, highest priority first. Choose a
        row to open its tag.
      </p>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] lg:items-start">
        <div className="min-w-0 rounded-panel border border-rule bg-panel shadow-card">
          {filtered.length ? (
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Observations table">
              <table className="w-full min-w-[520px] text-sm">
                <thead className="bg-panel">
                  <tr className="border-b border-rule text-left text-[13px] text-muted">
                    <th scope="col" className="py-2.5 pl-4 pr-2 font-normal">Name</th>
                    <th scope="col" className="px-2 font-normal">Bucket</th>
                    <th scope="col" className="px-2 font-normal">Site</th>
                    <th scope="col" className="px-2 font-normal">Confidence</th>
                    <th scope="col" className="hidden px-2 text-right font-normal 2xl:table-cell">Geo</th>
                    <th scope="col" className="px-2 pr-4 text-right font-normal">Priority</th>
                    {anyTime ? <th scope="col" className="hidden pl-2 pr-4 font-normal 2xl:table-cell">Captured</th> : null}
                  </tr>
                </thead>
                <tbody>
                  {filtered.slice(0, shown).map((r) => {
                    const on = current?.obs_id === r.obs_id;
                    return (
                      <tr
                        key={r.obs_id}
                        onClick={() => choose(r.obs_id)}
                        className={cn("cursor-pointer border-b border-rule/70 last:border-0", on ? "bg-accent-wash" : "hover:bg-panel-2")}
                      >
                        <td className="max-w-[200px] py-0 pl-4 pr-2">
                          <button
                            type="button"
                            aria-pressed={on}
                            onClick={(e) => {
                              e.stopPropagation();
                              choose(r.obs_id);
                            }}
                            className="flex min-h-11 w-full min-w-0 flex-col justify-center text-left"
                          >
                            <span className="truncate text-ink">{r.pred_common || r.pred_label || "Noise or unlabelled"}</span>
                            <span className="truncate font-mono text-[12px] text-muted">{r.obs_id}</span>
                          </button>
                        </td>
                        <td className="whitespace-nowrap px-2">
                          <span className="flex items-center gap-1.5 text-muted">
                            <BucketGlyph bucket={r.bucket} />
                            {BUCKET_LABEL[r.bucket]}
                          </span>
                        </td>
                        <td className="max-w-[110px] truncate px-2 text-muted">{r.site_id ?? "-"}</td>
                        <td className="px-2">
                          <span className="flex items-center gap-2">
                            <span aria-hidden className="h-1.5 w-14 overflow-hidden rounded-full bg-panel-2">
                              <span className="block h-full" style={{ width: `${(r.confidence ?? 0) * 100}%`, background: BUCKET_VAR[r.bucket] }} />
                            </span>
                            <span className="font-mono text-[13px] text-ink">{pct(r.confidence)}</span>
                          </span>
                        </td>
                        <td className="hidden px-2 text-right text-[13px] text-muted 2xl:table-cell">{fixed(r.geo_prior)}</td>
                        <td className="px-2 text-right text-[13px] text-ink">{fixed(r.priority)}</td>
                        {anyTime ? (
                          <td className="hidden whitespace-nowrap pl-2 pr-4 text-[13px] text-muted 2xl:table-cell">
                            {r.timestamp ? when(r.timestamp, false) : <span className="sr-only">No capture time recorded</span>}
                          </td>
                        ) : null}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {shown < filtered.length ? (
                <div className="border-t border-rule p-3">
                  <button
                    type="button"
                    onClick={() => setShown((s) => s + PAGE)}
                    className="min-h-11 w-full rounded-tag border border-edge text-sm text-ink hover:bg-panel-2"
                  >
                    Show {Math.min(PAGE, filtered.length - shown)} more of {(filtered.length - shown).toLocaleString("en-US")}
                  </button>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="p-5">
              <Empty>No observations match these filters.</Empty>
            </div>
          )}
        </div>
        <div ref={detailRef} className="min-w-0 scroll-mt-20">
          {current ? <ObservationDetail obs={current} byId={byId} onSelect={choose} /> : null}
        </div>
      </div>
    </>
  );
}
