"use client";

import { Check, Sparkles, VolumeX } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Chip, Empty, StatStrip } from "@/components/kit";
import { isAudio, isImage, ObservationMedia } from "@/components/media";
import { SpecimenTag } from "@/components/specimen-tag";
import { Toaster, usePromiseToast } from "@/components/ui/promise-toast";
import { fixed, inStudyArea, pct, plain, sigma, when } from "@/lib/format";
import type { FeedbackRow, Observation } from "@/lib/types";
import { cn } from "@/lib/utils";
import { GeoSkipped, PlausibilityChip } from "./observation-detail";

type Reason = "conflict" | "ood" | "unusual" | "cluster";
const REASONS: { key: Reason; label: string; test: (o: Observation) => boolean }[] = [
  { key: "conflict", label: "Audio and image disagree", test: (o) => !!o.conflict },
  { key: "ood", label: "Very unfamiliar", test: (o) => (o.ood_score ?? 0) >= 1.5 },
  { key: "unusual", label: "Unusual for place or season", test: (o) => inStudyArea(o) && (o.unusual_score ?? 0) >= 0.5 },
  { key: "cluster", label: "In a candidate cluster", test: (o) => typeof o.cluster_id === "number" && o.cluster_id >= 0 },
];

const ACTION_LABEL: Record<string, string> = {
  confirm_species: "Confirmed species",
  mark_as_new: "Marked as new",
  mark_as_noise: "Marked as noise",
};

async function post(body: { obs_id: string; action: string; label: string }): Promise<FeedbackRow> {
  const res = await fetch("/api/feedback", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? `Server answered ${res.status}`);
  return data.row as FeedbackRow;
}

async function remove(row: FeedbackRow) {
  const res = await fetch("/api/feedback", { method: "DELETE", headers: { "content-type": "application/json" }, body: JSON.stringify(row) });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? `Server answered ${res.status}`);
}

export function InvestigateView({ queue }: { queue: Observation[] }) {
  const toaster = usePromiseToast();
  const [reasons, setReasons] = useState<Set<Reason>>(new Set());
  const [hideReviewed, setHideReviewed] = useState(true);
  const [shown, setShown] = useState(10);
  const [feedback, setFeedback] = useState<FeedbackRow[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const res = await fetch("/api/feedback", { cache: "no-store" });
      if (!res.ok) throw new Error(`Server answered ${res.status}`);
      setFeedback(((await res.json()).rows ?? []) as FeedbackRow[]);
      setLoadError(null);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Could not read feedback");
      setFeedback([]);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const reviewed = useMemo(() => new Set((feedback ?? []).map((f) => f.obs_id)), [feedback]);
  const list = queue
    .filter((o) => !reasons.size || REASONS.some((r) => reasons.has(r.key) && r.test(o)))
    .filter((o) => !hideReviewed || !reviewed.has(o.obs_id));

  const act = (o: Observation, action: string, label: string) => {
    let saved: FeedbackRow | null = null;
    const name = o.pred_common || o.pred_label || o.obs_id;
    toaster.show(
      async () => {
        saved = await post({ obs_id: o.obs_id, action, label });
        await refresh();
        return saved;
      },
      {
        loading: `Saving ${ACTION_LABEL[action].toLowerCase()}`,
        waiting: o.obs_id,
        success: [ACTION_LABEL[action], `${name} written to feedback.csv`],
        error: (e) => ["Could not save the review", e instanceof Error ? e.message : "Unknown error"],
        undo: {
          run: async () => {
            if (saved) await remove(saved);
            await refresh();
          },
          loading: "Removing the review",
          success: ["Review removed", o.obs_id],
        },
      },
    );
  };

  const counts = {
    conflict: queue.filter(REASONS[0].test).length,
    ood: queue.filter(REASONS[1].test).length,
    unusual: queue.filter(REASONS[2].test).length,
  };

  return (
    <>
      <StatStrip
        stats={[
          { label: "In the queue", value: queue.length.toLocaleString("en-US"), note: "Every non-noise observation" },
          { label: "Reviewed", value: feedback ? String(reviewed.size) : "-", note: "Rows in outputs/feedback.csv" },
          { label: "Disagreements", value: String(counts.conflict), note: "Audio and image disagree" },
          { label: "Very unfamiliar", value: String(counts.ood), note: "Unfamiliarity at least 1.5" },
        ]}
      />

      <section aria-label="Filters" className="mb-6 flex flex-wrap items-end gap-x-6 gap-y-4 rounded-panel border border-rule bg-panel shadow-card p-5">
        <fieldset className="min-w-0">
          <legend className="mb-1.5 text-[13px] text-muted">Why it is here</legend>
          <div className="flex flex-wrap gap-1.5">
            {REASONS.map((r) => {
              const on = reasons.has(r.key);
              return (
                <button
                  key={r.key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => {
                    const next = new Set(reasons);
                    if (on) next.delete(r.key);
                    else next.add(r.key);
                    setReasons(next);
                  }}
                  className={cn("min-h-11 rounded-tag border px-3 text-sm", on ? "border-edge bg-panel-2 text-ink" : "border-rule text-muted hover:text-ink")}
                >
                  {r.label}
                </button>
              );
            })}
          </div>
        </fieldset>
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={hideReviewed} onChange={(e) => setHideReviewed(e.target.checked)} className="size-5" />
          Hide reviewed
        </label>
        <p className="ml-auto text-sm text-muted" role="status">
          {list.length.toLocaleString("en-US")} to review
        </p>
      </section>

      {list.length ? (
        <ol className="flex flex-col gap-6">
          {list.slice(0, shown).map((o, i) => {
            const label = o.pred_label || o.pred_common || "unknown";
            const newLabel = typeof o.cluster_id === "number" && o.cluster_id >= 0 ? `cluster_${o.cluster_id}` : "novel_candidate";
            const done = (feedback ?? []).filter((f) => f.obs_id === o.obs_id).at(-1);
            const media = isAudio(o.media_url) || isImage(o.media_url) || !!o.spectrogram_url;
            return (
              <li
                key={o.obs_id}
                className={cn("grid gap-5 rounded-panel border border-rule bg-panel shadow-card p-4 sm:p-5", media && "lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]")}
              >
                {media ? (
                  <div className="min-w-0">
                    <ObservationMedia obs={o} compact />
                  </div>
                ) : null}
                <div className="flex min-w-0 flex-col gap-4">
                  <SpecimenTag
                    headingLevel={3}
                    catalogue={o.obs_id}
                    common={o.pred_common || o.pred_label || "Unidentified"}
                    scientific={o.pred_common ? o.pred_label : null}
                    aside={
                      <span className="shrink-0 text-sm text-muted">
                        <span className="sr-only">Rank </span>#{i + 1}, priority <span className="font-medium text-ink">{fixed(o.priority)}</span>
                      </span>
                    }
                    fields={[
                      { label: "Confidence", value: pct(o.confidence) },
                      { label: "Unfamiliarity", value: sigma(o.ood_score) },
                      { label: "Unusual score", value: inStudyArea(o) ? fixed(o.unusual_score) : "Skipped" },
                      { label: "Site", value: o.site_id ?? "-" },
                      ...(o.timestamp ? [{ label: "Captured", value: when(o.timestamp) }] : []),
                      { label: "Cluster", value: newLabel.startsWith("cluster_") ? `C${o.cluster_id}` : "None" },
                    ]}
                    chips={
                      <>
                        {REASONS.filter((r) => r.test(o)).map((r) => (
                          <Chip key={r.key} tone={r.key === "conflict" ? "alert" : "neutral"}>
                            {r.label}
                          </Chip>
                        ))}
                        <PlausibilityChip obs={o} />
                        <GeoSkipped obs={o} />
                      </>
                    }
                    note={plain(o.analyst_note ?? o.explanation)}
                    noteBy={o.analyst_note ? "Canopy Analyst" : "Pipeline summary"}
                  />
                  <div className="flex flex-wrap gap-2" role="group" aria-label={`Review ${o.obs_id}`}>
                    <button
                      type="button"
                      onClick={() => act(o, "confirm_species", label)}
                      className="flex min-h-11 items-center gap-2 rounded-tag bg-accent px-4 text-sm font-medium text-accent-ink hover:brightness-110"
                    >
                      <Check aria-hidden className="size-4" strokeWidth={1.75} /> Confirm {o.pred_common || o.pred_label ? "species" : "label"}
                    </button>
                    <button
                      type="button"
                      onClick={() => act(o, "mark_as_new", newLabel)}
                      className="flex min-h-11 items-center gap-2 rounded-tag border border-edge px-4 text-sm text-ink hover:bg-panel-2"
                    >
                      <Sparkles aria-hidden className="size-4" strokeWidth={1.75} /> Mark as new
                    </button>
                    <button
                      type="button"
                      onClick={() => act(o, "mark_as_noise", "noise")}
                      className="flex min-h-11 items-center gap-2 rounded-tag border border-edge px-4 text-sm text-ink hover:bg-panel-2"
                    >
                      <VolumeX aria-hidden className="size-4" strokeWidth={1.75} /> Mark as noise
                    </button>
                  </div>
                  {done ? (
                    <p className="text-[13px] text-muted">
                      Reviewed: {ACTION_LABEL[done.action] ?? done.action} as <span className="font-mono text-ink">{done.label}</span>
                    </p>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        <Empty>{queue.length ? "Everything in this view has been reviewed." : "Nothing needs a second look in this dataset."}</Empty>
      )}
      {shown < list.length ? (
        <button
          type="button"
          onClick={() => setShown((s) => s + 10)}
          className="mt-6 min-h-11 w-full rounded-tag border border-edge text-sm text-ink hover:bg-panel-2"
        >
          Show 10 more of {list.length - shown}
        </button>
      ) : null}

      <section className="mt-8 rounded-panel border border-rule bg-panel shadow-card p-5 sm:p-6">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="font-display text-xl text-ink">Recorded reviews</h2>
          <span className="font-mono text-[13px] text-muted">outputs/feedback.csv</span>
        </div>
        {loadError ? <p className="text-sm text-ember">{loadError}</p> : null}
        {feedback?.length ? (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Recorded reviews table">
            <table className="w-full min-w-[520px] text-sm">
              <thead>
                <tr className="border-b border-rule text-left text-[13px] text-muted">
                  <th scope="col" className="py-2 pr-3 font-normal">Observation</th>
                  <th scope="col" className="py-2 pr-3 font-normal">Action</th>
                  <th scope="col" className="py-2 pr-3 font-normal">Label</th>
                  <th scope="col" className="py-2 font-normal">Saved</th>
                </tr>
              </thead>
              <tbody>
                {[...feedback].reverse().slice(0, 20).map((f) => (
                  <tr key={`${f.obs_id}-${f.timestamp}-${f.action}`} className="border-b border-rule/70 last:border-0">
                    <td className="py-2 pr-3 font-mono text-[13px] text-ink">{f.obs_id}</td>
                    <td className="py-2 pr-3 text-ink">{ACTION_LABEL[f.action] ?? f.action}</td>
                    <td className="py-2 pr-3 font-mono text-[13px] text-muted">{f.label}</td>
                    <td className="py-2 text-muted">{when(f.timestamp)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted">{feedback ? "No reviews saved yet." : "Reading feedback.csv"}</p>
        )}
      </section>

      <Toaster toaster={toaster} className="fixed right-4 bottom-4 z-50 w-[min(380px,calc(100vw-2rem))]" />
    </>
  );
}
