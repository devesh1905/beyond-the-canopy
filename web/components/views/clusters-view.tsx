"use client";

import { useMemo, useState } from "react";
import { CartesianGrid, LabelList, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { BucketGlyph, Chip, Empty, Note } from "@/components/kit";
import { ObservationMedia } from "@/components/media";
import { BUCKET_LABEL, BUCKET_SHAPE, BUCKET_VAR, BUCKETS } from "@/lib/buckets";
import { fixed, plain } from "@/lib/format";
import type { Cluster, Observation, UmapPoint } from "@/lib/types";
import { cn } from "@/lib/utils";

// Clusters are not buckets: a lightness ramp on the lichen hue, plus ink.
const CLUSTER_FILL = ["var(--color-accent)", "var(--color-ink)", "var(--color-heat-3)", "var(--color-muted)", "var(--color-heat-2)", "var(--color-edge)"];
export const clusterFill = (i: number) => CLUSTER_FILL[i % CLUSTER_FILL.length];

function Tip({ active, payload }: { active?: boolean; payload?: { payload: UmapPoint & { c?: string } }[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  if (p.c) return <div className="rounded-tag border border-edge bg-panel-2 px-3 py-2 text-[13px] text-ink">Centre of {p.c}</div>;
  return (
    <div className="rounded-tag border border-edge bg-panel-2 px-3 py-2 text-[13px] text-ink">
      <p className="font-mono text-[12px] text-muted">{p.obs_id}</p>
      <p>{p.pred_label || "Unlabelled"}</p>
      <p className="text-muted">
        {BUCKET_LABEL[p.bucket]}
        {p.cluster_id >= 0 ? `, cluster C${p.cluster_id}` : ""}
      </p>
    </div>
  );
}

export function ClustersView({
  points,
  clusters,
  medoids,
}: {
  points: UmapPoint[];
  clusters: Cluster[];
  medoids: Record<string, Observation>;
}) {
  const [colour, setColour] = useState<"cluster" | "bucket">("cluster");
  const [sel, setSel] = useState<number | null>(clusters[0]?.cluster_id ?? null);
  const idx = useMemo(() => new Map(clusters.map((c, i) => [c.cluster_id, i])), [clusters]);
  const cur = clusters.find((c) => c.cluster_id === sel) ?? null;
  const centres = clusters.map((c) => ({ x: c.umap_x, y: c.umap_y, c: `C${c.cluster_id}`, cluster_id: c.cluster_id }));

  const pick = (p: { cluster_id?: number }) => {
    if (typeof p?.cluster_id === "number" && p.cluster_id >= 0 && idx.has(p.cluster_id)) setSel(p.cluster_id);
  };

  const series =
    colour === "cluster"
      ? [
          { key: "rest", name: "Known or unclustered", data: points.filter((p) => p.cluster_id < 0 || !idx.has(p.cluster_id)), fill: "var(--color-edge)", opacity: 0.35, shape: "circle" as const },
          ...clusters.map((c, i) => ({
            key: `c${c.cluster_id}`,
            name: `C${c.cluster_id}`,
            data: points.filter((p) => p.cluster_id === c.cluster_id),
            fill: clusterFill(i),
            opacity: sel === null || sel === c.cluster_id ? 0.95 : 0.45,
            shape: "circle" as const,
          })),
        ]
      : BUCKETS.map((b) => ({ key: b, name: BUCKET_LABEL[b], data: points.filter((p) => p.bucket === b), fill: BUCKET_VAR[b], opacity: 0.8, shape: BUCKET_SHAPE[b] }));

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <section className="min-w-0 rounded-panel border border-rule bg-panel shadow-card p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-xl text-ink">Map of what the model heard</h2>
          <div role="group" aria-label="Colour points by" className="flex overflow-hidden rounded-tag border border-edge">
            {(
              [
                ["cluster", "By cluster"],
                ["bucket", "By bucket"],
              ] as const
            ).map(([v, l]) => (
              <button
                key={v}
                type="button"
                aria-pressed={colour === v}
                onClick={() => setColour(v)}
                className={cn("min-h-11 px-3 text-sm", colour === v ? "bg-ink text-white" : "text-muted hover:text-ink")}
              >
                {l}
              </button>
            ))}
          </div>
        </div>
        <div role="img" aria-label={`UMAP embedding of ${points.length} observations. Choose a cluster from the list to inspect it.`} className="h-[420px]">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ left: 0, right: 8, top: 12, bottom: 0 }}>
              <CartesianGrid stroke="var(--color-rule)" />
              <XAxis type="number" dataKey="x" name="UMAP 1" tick={{ fill: "var(--color-muted)", fontSize: 12 }} stroke="var(--color-rule)" domain={["auto", "auto"]} tickCount={6} />
              <YAxis type="number" dataKey="y" name="UMAP 2" tick={{ fill: "var(--color-muted)", fontSize: 12 }} stroke="var(--color-rule)" width={36} domain={["auto", "auto"]} tickCount={6} />
              <ZAxis range={[26, 26]} />
              <Tooltip content={<Tip />} cursor={false} />
              {series.map((s) => (
                <Scatter
                  key={s.key}
                  name={s.name}
                  data={s.data}
                  fill={s.fill}
                  fillOpacity={s.opacity}
                  shape={s.shape}
                  isAnimationActive={false}
                  onClick={(d) => pick(d as unknown as { cluster_id?: number })}
                  className="cursor-pointer"
                />
              ))}
              <Scatter
                data={centres}
                isAnimationActive={false}
                onClick={(d) => pick(d as unknown as { cluster_id?: number })}
                shape={(p: unknown) => {
                  const q = p as { cx: number; cy: number };
                  return <circle cx={q.cx} cy={q.cy} r={9} fill="none" stroke="var(--color-ink)" strokeWidth={1.5} />;
                }}
              >
                <LabelList dataKey="c" position="top" fill="var(--color-ink)" fontSize={12} />
              </Scatter>
            </ScatterChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
          {colour === "bucket"
            ? BUCKETS.map((b) => (
                <span key={b} className="flex items-center gap-1.5">
                  <BucketGlyph bucket={b} /> {BUCKET_LABEL[b]}
                </span>
              ))
            : "Each candidate cluster is labelled at its centre. Grey points are known or unclustered."}
        </p>
      </section>

      <section className="min-w-0 rounded-panel border border-rule bg-panel shadow-card p-5 sm:p-6" aria-label="Cluster inspector">
        {clusters.length ? (
          <>
            <h2 className="font-display text-xl text-ink">Candidate clusters</h2>
            <ul className="mt-3 flex flex-wrap gap-1.5">
              {clusters.map((c, i) => (
                <li key={c.cluster_id}>
                  <button
                    type="button"
                    aria-pressed={sel === c.cluster_id}
                    onClick={() => setSel(c.cluster_id)}
                    className={cn(
                      "flex min-h-11 items-center gap-2 rounded-tag border px-3 text-sm",
                      sel === c.cluster_id ? "border-edge bg-panel-2 text-ink" : "border-rule text-muted hover:text-ink",
                    )}
                  >
                    <span aria-hidden className="size-2.5 rounded-full" style={{ background: clusterFill(i) }} />C{c.cluster_id}
                    <span className="text-muted">{c.n}</span>
                  </button>
                </li>
              ))}
            </ul>
            {cur ? <Inspector c={cur} medoid={medoids[cur.medoid_obs_id]} /> : null}
          </>
        ) : (
          <Empty>No unknown clusters formed in this run.</Empty>
        )}
      </section>
    </div>
  );
}

function Inspector({ c, medoid }: { c: Cluster; medoid?: Observation }) {
  return (
    <div className="mt-5 border-t border-rule pt-5">
      <h3 className="font-display text-2xl text-ink">Cluster C{c.cluster_id}</h3>
      <div className="mt-2 flex flex-wrap gap-1.5">
        <Chip tone="accent" title="Closest known species or acoustic hypothesis">
          Closest guess: {c.top_guess ?? "none"}
        </Chip>
        {c.artefact_flag ? <Chip tone="alert">Possible artefact</Chip> : null}
      </div>
      {c.artefact_flag ? (
        <div className="mt-3">
          <Note tone="alert">This cluster looks like weather, rain or a sensor artefact. Check it before treating it as a new species.</Note>
        </div>
      ) : null}
      <dl className="mt-4 grid grid-cols-4 gap-3 border-y border-rule py-3">
        {[
          ["Size", String(c.n)],
          ["Sites", String(c.n_sites ?? "-")],
          ["Days", String(c.n_days ?? "-")],
          ["DBCV", fixed(c.dbcv)],
        ].map(([k, v]) => (
          <div key={k}>
            <dt className="text-[13px] text-muted">{k}</dt>
            <dd className="font-display text-xl text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      {c.summary ? <p className="mt-3 max-w-[60ch] text-sm leading-relaxed text-ink">{plain(c.summary)}</p> : null}
      <p className="mt-4 text-[13px] text-muted">
        Medoid, the most typical member: <span className="font-mono text-ink">{c.medoid_obs_id}</span>
      </p>
      <div className="mt-2">{medoid ? <ObservationMedia obs={medoid} compact /> : <p className="text-sm text-muted">The medoid is not in results.json.</p>}</div>
    </div>
  );
}
