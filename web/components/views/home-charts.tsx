"use client";

import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { BucketGlyph } from "@/components/kit";
import SpendingRing from "@/components/ui/spending-ring";
import { BUCKET_HELP, BUCKET_LABEL, BUCKET_SHAPE, BUCKET_VAR, BUCKETS } from "@/lib/buckets";
import type { Bucket } from "@/lib/types";

export function BucketRing({ counts }: { counts: Record<Bucket, number> }) {
  return (
    <SpendingRing
      title="Decision buckets"
      unit="observations"
      categories={BUCKETS.map((b) => ({
        name: BUCKET_LABEL[b],
        amount: counts[b],
        color: BUCKET_VAR[b],
        glyph: <BucketGlyph bucket={b} size={11} />,
        note: BUCKET_HELP[b],
      }))}
    />
  );
}

export interface MapPoint {
  lat: number;
  lon: number;
  bucket: Bucket;
  name: string;
  site: string;
}

function Tip({ active, payload }: { active?: boolean; payload?: { payload: MapPoint }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-tag border border-edge bg-panel-2 px-3 py-2 text-[13px] text-ink">
      <p className="font-medium">{p.name}</p>
      <p className="text-muted">
        {BUCKET_LABEL[p.bucket]}, site {p.site}
      </p>
      <p className="text-muted tabular-nums">
        {p.lat.toFixed(3)}, {p.lon.toFixed(3)}
      </p>
    </div>
  );
}

/** Recording locations on a plain lat/lon plot: no tiles to fetch, nothing to fail. */
export function LocationMap({ points }: { points: MapPoint[] }) {
  const lats = points.map((p) => p.lat);
  const lons = points.map((p) => p.lon);
  const pad = (a: number[]) => {
    const lo = Math.min(...a);
    const hi = Math.max(...a);
    const d = Math.max(0.05, (hi - lo) * 0.08);
    return [lo - d, hi + d] as [number, number];
  };
  return (
    <div role="img" aria-label={`Map of ${points.length} observations with coordinates, coloured by decision bucket`} className="h-[320px]">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <CartesianGrid stroke="var(--color-rule)" />
          <XAxis
            type="number"
            dataKey="lon"
            domain={pad(lons)}
            tickFormatter={(v: number) => `${v.toFixed(1)}°E`}
            tick={{ fill: "var(--color-muted)", fontSize: 12 }}
            stroke="var(--color-rule)"
            tickCount={5}
          />
          <YAxis
            type="number"
            dataKey="lat"
            domain={pad(lats)}
            tickFormatter={(v: number) => `${v.toFixed(1)}°N`}
            tick={{ fill: "var(--color-muted)", fontSize: 12 }}
            stroke="var(--color-rule)"
            width={56}
            tickCount={5}
          />
          <ZAxis range={[44, 44]} />
          <Tooltip content={<Tip />} cursor={false} />
          {BUCKETS.map((b) => (
            <Scatter
              key={b}
              name={BUCKET_LABEL[b]}
              data={points.filter((p) => p.bucket === b)}
              fill={BUCKET_VAR[b]}
              fillOpacity={0.85}
              shape={BUCKET_SHAPE[b]}
              isAnimationActive={false}
            />
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}
