"use client";

import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BucketChip, BucketGlyph, Empty } from "@/components/kit";
import { AudioClip, isAudio } from "@/components/media";
import { Spectrogram } from "@/components/spectrogram";
import { CompareSlider } from "@/components/ui/compare-slider";
import { BUCKET_LABEL, BUCKET_VAR, BUCKETS } from "@/lib/buckets";
import { fixed, sigma } from "@/lib/format";
import type { Bucket, Observation } from "@/lib/types";
import { cn } from "@/lib/utils";
import { BucketToggles } from "./species-explorer";

const field = "min-h-11 w-full rounded-tag border border-edge bg-panel px-3 text-sm text-ink";

export function NoiseHistogram({ rows, threshold }: { rows: Observation[]; threshold: number | null }) {
  const data = useMemo(() => {
    const bins = Array.from({ length: 20 }, (_, i) => ({ x: i / 20, label: `${(i * 5).toString()}%`, known: 0, uncertain: 0, possibly_new: 0, noise: 0 }));
    for (const r of rows) {
      if (typeof r.noise_score !== "number") continue;
      const i = Math.min(19, Math.floor(r.noise_score * 20));
      bins[i][r.bucket]++;
    }
    return bins;
  }, [rows]);
  return (
    <div role="img" aria-label="Histogram of noise scores, stacked by decision bucket" className="h-[240px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 0, right: 8, top: 16, bottom: 0 }} barCategoryGap={2}>
          <CartesianGrid vertical={false} stroke="var(--color-rule)" />
          <XAxis dataKey="x" tickFormatter={(v: number) => v.toFixed(1)} tick={{ fill: "var(--color-muted)", fontSize: 12 }} stroke="var(--color-rule)" interval={3} />
          <YAxis allowDecimals={false} tick={{ fill: "var(--color-muted)", fontSize: 12 }} stroke="var(--color-rule)" width={40} />
          <Tooltip
            cursor={{ fill: "var(--color-panel-2)" }}
            contentStyle={{ background: "var(--color-panel-2)", border: "1px solid var(--color-edge)", borderRadius: 4, fontSize: 13 }}
            labelFormatter={(v) => `Noise score ${Number(v).toFixed(2)} to ${(Number(v) + 0.05).toFixed(2)}`}
          />
          {BUCKETS.map((b) => (
            <Bar key={b} dataKey={b} name={BUCKET_LABEL[b]} stackId="a" fill={BUCKET_VAR[b]} isAnimationActive={false} />
          ))}
          {threshold !== null ? (
            <ReferenceLine
              x={Math.floor(threshold * 20) / 20}
              stroke="var(--color-ink)"
              strokeDasharray="4 3"
              label={{ value: `Rejection threshold ${threshold.toFixed(2)}`, fill: "var(--color-ink)", fontSize: 12, position: "insideTopRight" }}
            />
          ) : null}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export interface StressPair {
  id: string;
  species: string;
  clean: string;
  variants: { case: string; label: string; url: string }[];
}

export function StressCompare({ pairs }: { pairs: StressPair[] }) {
  const [pi, setPi] = useState(0);
  const pair = pairs[pi];
  const [vi, setVi] = useState(0);
  const variant = pair?.variants[Math.min(vi, pair.variants.length - 1)];
  if (!pair || !variant) return <Empty>No stress clips were exported.</Empty>;
  return (
    <div>
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <label className="text-[13px] text-muted">
          Recording
          <select className={cn(field, "mt-1.5")} value={pi} onChange={(e) => setPi(Number(e.target.value))}>
            {pairs.map((p, i) => (
              <option key={p.id} value={i}>
                {p.species} ({p.id})
              </option>
            ))}
          </select>
        </label>
        <fieldset>
          <legend className="text-[13px] text-muted">Added noise</legend>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {pair.variants.map((v, i) => (
              <button
                key={v.case}
                type="button"
                aria-pressed={v === variant}
                onClick={() => setVi(i)}
                className={cn(
                  "min-h-11 rounded-tag border px-3 text-sm",
                  v === variant ? "border-edge bg-panel-2 text-ink" : "border-rule text-muted hover:text-ink",
                )}
              >
                {v.label}
              </button>
            ))}
          </div>
        </fieldset>
      </div>
      <CompareSlider
        label={`Compare the clean clip with ${variant.label.toLowerCase()}`}
        beforeLabel="Clean"
        afterLabel={variant.label}
        before={<Spectrogram audioUrl={pair.clean} label={`clean ${pair.species}`} className="rounded-none" />}
        after={<Spectrogram audioUrl={variant.url} label={`${pair.species} with ${variant.label}`} className="rounded-none" />}
      />
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div>
          <p className="mb-1 text-[13px] text-muted">Clean</p>
          <AudioClip url={pair.clean} label={`clean ${pair.species}`} />
        </div>
        <div>
          <p className="mb-1 text-[13px] text-muted">{variant.label}</p>
          <AudioClip url={variant.url} label={`${pair.species} with ${variant.label}`} />
        </div>
      </div>
    </div>
  );
}

const SORTS = {
  priority: "Priority",
  ood_score: "Unfamiliarity",
  confidence: "Confidence",
  noise_score: "Noise score",
} as const;

export function ClipGallery({ rows }: { rows: Observation[] }) {
  const [buckets, setBuckets] = useState<Set<Bucket>>(new Set(["known", "uncertain", "possibly_new"]));
  const [sort, setSort] = useState<keyof typeof SORTS>("priority");
  const [count, setCount] = useState(6);
  const list = useMemo(
    () =>
      rows
        .filter((r) => buckets.has(r.bucket) && (isAudio(r.media_url) || r.spectrogram_url))
        .sort((a, b) => ((b[sort] as number) ?? 0) - ((a[sort] as number) ?? 0))
        .slice(0, count),
    [rows, buckets, sort, count],
  );
  return (
    <>
      <div className="mb-5 grid gap-4 lg:grid-cols-[auto_minmax(0,1fr)_minmax(0,1fr)] lg:items-end">
        <BucketToggles value={buckets} onChange={setBuckets} legend="Show buckets" />
        <label className="text-[13px] text-muted">
          Sort by
          <select className={cn(field, "mt-1.5")} value={sort} onChange={(e) => setSort(e.target.value as keyof typeof SORTS)}>
            {Object.entries(SORTS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label className="text-[13px] text-muted">
          Clips to show
          <select className={cn(field, "mt-1.5")} value={count} onChange={(e) => setCount(Number(e.target.value))}>
            {[3, 6, 9, 12].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
      </div>
      {list.length ? (
        <ul className="grid gap-x-6 gap-y-8 sm:grid-cols-2 xl:grid-cols-3">
          {list.map((r) => {
            const name = r.pred_common || r.pred_label || "Noise or unknown";
            return (
              <li key={r.obs_id} className="min-w-0">
                <div className="mb-2 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="truncate font-display text-[17px] text-ink">{name}</h3>
                    <p className="truncate font-mono text-[12px] text-muted">{r.obs_id}</p>
                  </div>
                  <BucketChip bucket={r.bucket} />
                </div>
                <Spectrogram audioUrl={isAudio(r.media_url) ? r.media_url : null} imageUrl={r.spectrogram_url} label={name} />
                {isAudio(r.media_url) ? (
                  <div className="mt-2">
                    <AudioClip url={r.media_url!} label={name} />
                  </div>
                ) : null}
                <p className="mt-1.5 text-[13px] text-muted">
                  Site {r.site_id ?? "-"}, noise {fixed(r.noise_score)}, unfamiliarity {sigma(r.ood_score)}
                </p>
              </li>
            );
          })}
        </ul>
      ) : (
        <Empty>No clips with audio or a spectrogram match these buckets.</Empty>
      )}
      <p className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted">
        {BUCKETS.map((b) => (
          <span key={b} className="flex items-center gap-1.5">
            <BucketGlyph bucket={b} /> {BUCKET_LABEL[b]}
          </span>
        ))}
      </p>
    </>
  );
}
