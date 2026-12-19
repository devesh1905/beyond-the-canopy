"use client";

import { useMemo, useState } from "react";
import { BucketChip, Empty, StatStrip } from "@/components/kit";
import { FrameWithBoxes, isImage, parseBoxes } from "@/components/media";
import { BUCKETS } from "@/lib/buckets";
import { minutes, pct, when } from "@/lib/format";
import type { Bucket, Observation } from "@/lib/types";
import { cn } from "@/lib/utils";
import { PlausibilityChip } from "./observation-detail";
import { BucketToggles } from "./species-explorer";

const field = "min-h-11 w-full rounded-tag border border-edge bg-panel px-3 text-sm text-ink";

type Framed = Observation & { burst: string };

function withBursts(rows: Observation[], windowMin: number): Framed[] {
  const sorted = [...rows].sort((a, b) => {
    const s = (a.site_id ?? "").localeCompare(b.site_id ?? "");
    return s || (minutes(a.timestamp) ?? 0) - (minutes(b.timestamp) ?? 0);
  });
  const out: Framed[] = [];
  let site: string | null = null;
  let last: number | null = null;
  let k = 0;
  for (const r of sorted) {
    const t = minutes(r.timestamp);
    const s = r.site_id ?? "unknown";
    if (s !== site) {
      site = s;
      k = 0;
      last = null;
    }
    if (last === null || t === null || t - last > windowMin) k++;
    last = t;
    out.push({ ...r, burst: `${s}-B${String(k).padStart(3, "0")}` });
  }
  return out;
}

export function CameraView({ rows }: { rows: Observation[] }) {
  const [windowMin, setWindowMin] = useState(10);
  const [buckets, setBuckets] = useState<Set<Bucket>>(new Set(BUCKETS));
  const [site, setSite] = useState("");
  const [boxes, setBoxes] = useState(true);
  const [view, setView] = useState<"grid" | "bursts">("grid");
  const [count, setCount] = useState(12);

  const framed = useMemo(() => withBursts(rows, windowMin), [rows, windowMin]);
  const sites = useMemo(() => [...new Set(rows.map((r) => r.site_id).filter(Boolean) as string[])].sort(), [rows]);
  const filtered = framed.filter((r) => buckets.has(r.bucket) && (!site || r.site_id === site));
  const burstSizes = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of framed) m.set(r.burst, (m.get(r.burst) ?? 0) + 1);
    return m;
  }, [framed]);
  const multi = [...burstSizes.values()].filter((n) => n > 1).length;
  const withBoxes = rows.filter((r) => parseBoxes(r.bboxes).length).length;

  const bursts = useMemo(() => {
    const m = new Map<string, Framed[]>();
    for (const r of filtered) m.set(r.burst, [...(m.get(r.burst) ?? []), r]);
    return [...m.entries()].sort((a, b) => b[1].length - a[1].length || (minutes(b[1][0].timestamp) ?? 0) - (minutes(a[1][0].timestamp) ?? 0));
  }, [filtered]);

  return (
    <>
      <StatStrip
        stats={[
          { label: "Camera frames", value: filtered.length.toLocaleString("en-US"), note: "Matching the filters" },
          { label: "Bursts", value: new Set(filtered.map((r) => r.burst)).size.toLocaleString("en-US"), note: `Within ${windowMin} min at one site` },
          { label: "Multi-frame bursts", value: String(multi), note: "Two or more rapid captures" },
          { label: "Frames with boxes", value: String(withBoxes), note: "Detector boxes in results.json" },
        ]}
      />
      <section aria-label="Filters" className="mb-6 rounded-panel border border-rule bg-panel shadow-card p-5">
        <div className="grid gap-4 lg:grid-cols-[auto_minmax(0,1fr)_minmax(0,1fr)]">
          <BucketToggles value={buckets} onChange={setBuckets} />
          <label className="text-[13px] text-muted">
            Site
            <select className={cn(field, "mt-1.5")} value={site} onChange={(e) => setSite(e.target.value)}>
              <option value="">All sites ({sites.length})</option>
              {sites.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label className="text-[13px] text-muted">
            Burst window <span className="font-medium text-ink">{windowMin} min</span>
            <input type="range" min={1} max={30} value={windowMin} onChange={(e) => setWindowMin(Number(e.target.value))} className="mt-1.5 block h-11 w-full" />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
          <div role="group" aria-label="Layout" className="flex overflow-hidden rounded-tag border border-edge">
            {(
              [
                ["grid", "Frame grid"],
                ["bursts", "Grouped by burst"],
              ] as const
            ).map(([v, l]) => (
              <button
                key={v}
                type="button"
                aria-pressed={view === v}
                onClick={() => setView(v)}
                className={cn("min-h-11 px-3 text-sm", view === v ? "bg-ink text-white" : "text-muted hover:text-ink")}
              >
                {l}
              </button>
            ))}
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
            <input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} className="size-5" />
            Draw detector boxes
          </label>
          {view === "grid" ? (
            <label className="flex items-center gap-2 text-sm text-muted">
              Frames
              <select className="min-h-11 rounded-tag border border-edge bg-panel px-3 text-sm text-ink" value={count} onChange={(e) => setCount(Number(e.target.value))}>
                {[8, 12, 16, 24].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
          ) : null}
        </div>
      </section>

      {!filtered.length ? (
        <Empty>No camera frames match these filters.</Empty>
      ) : view === "grid" ? (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,240px),1fr))] gap-x-5 gap-y-7">
          {[...filtered]
            .sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0))
            .slice(0, count)
            .map((r, i) => (
              <li key={r.obs_id} className="min-w-0">
                <Frame obs={r} boxes={boxes} priority={i < 4} />
              </li>
            ))}
        </ul>
      ) : (
        <div className="flex flex-col gap-3">
          {bursts.slice(0, 10).map(([id, frames]) => (
            <details key={id} open={frames.length > 1} className="rounded-panel border border-rule bg-panel shadow-card">
              <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-4 px-5 text-sm text-ink">
                <span className="min-w-0 truncate">
                  <span className="font-mono text-[13px] text-muted">{id}</span>{" "}
                  {frames[0].pred_common || frames[0].pred_label || "Noise or empty"}
                </span>
                <span className="shrink-0 text-muted">
                  {frames.length} {frames.length === 1 ? "frame" : "frames"}, {when(frames[0].timestamp)}
                </span>
              </summary>
              <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,200px),1fr))] gap-4 border-t border-rule p-5">
                {frames.map((r) => (
                  <li key={r.obs_id} className="min-w-0">
                    <Frame obs={r} boxes={boxes} />
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </div>
      )}
    </>
  );
}

function Frame({ obs, boxes, priority }: { obs: Framed; boxes: boolean; priority?: boolean }) {
  return (
    <figure className="min-w-0">
      {isImage(obs.media_url) ? (
        <FrameWithBoxes obs={obs} showBoxes={boxes} priority={priority} />
      ) : (
        <p className="flex aspect-[4/3] items-center justify-center rounded-tag border border-dashed border-edge px-3 text-center text-[13px] text-muted">
          No frame exported
        </p>
      )}
      <figcaption className="mt-2">
        <span className="block truncate text-sm text-ink">
          {obs.pred_common || obs.pred_label || "Empty or noise"} <span className="text-muted">{pct(obs.confidence)}</span>
        </span>
        <span className="block truncate text-[13px] text-muted">
          {obs.burst}, {when(obs.timestamp)}
        </span>
        <span className="mt-1.5 flex flex-wrap gap-1.5">
          <BucketChip bucket={obs.bucket} />
          <PlausibilityChip obs={obs} />
        </span>
      </figcaption>
    </figure>
  );
}
