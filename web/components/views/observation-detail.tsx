"use client";

import { BucketChip, Chip } from "@/components/kit";
import { ObservationMedia } from "@/components/media";
import { SpecimenTag } from "@/components/specimen-tag";
import { HoverTraceBarChart } from "@/components/ui/hover-trace-bar-chart";
import { BUCKET_VAR } from "@/lib/buckets";
import { fixed, inStudyArea, pct, plain, sigma, when } from "@/lib/format";
import type { Observation } from "@/lib/types";

const n = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

export function PlausibilityChip({ obs }: { obs: Observation }) {
  const p = obs.plausibility;
  if (!p || !inStudyArea(obs)) return null;
  const text = p === "plausible" ? "Plausible here" : p === "rare_edge" ? "Edge of range" : "Unusual here";
  return (
    <Chip tone={p === "implausible" ? "alert" : "neutral"} title={`Ecological prior for this place and month: ${fixed(obs.geo_prior)}`}>
      {text} ({fixed(obs.geo_prior)})
    </Chip>
  );
}

/** Shown on specimen tags instead of the geo chip when the Nilgiris prior does not apply. */
export function GeoSkipped({ obs }: { obs: Observation }) {
  if (inStudyArea(obs)) return null;
  return <Chip title="Recorded outside the Nilgiris, so the place-and-season prior is not used.">Outside study area: geo check skipped</Chip>;
}

export function ObservationDetail({
  obs,
  byId,
  onSelect,
}: {
  obs: Observation;
  byId: Map<string, Observation>;
  onSelect: (id: string) => void;
}) {
  const name = obs.pred_common || obs.pred_label || "Noise or unlabelled";
  const evidence = [
    { label: "Calibrated confidence", short: "Conf", value: n(obs.confidence), color: BUCKET_VAR[obs.bucket] },
    { label: "Audio model", short: "Audio", value: n(obs.audio_conf), note: obs.audio_label ?? undefined },
    { label: "Image model", short: "Image", value: n(obs.image_conf), note: obs.image_label ?? undefined },
    { label: "Geo prior", short: "Geo", value: inStudyArea(obs) ? n(obs.geo_prior) : null, note: inStudyArea(obs) ? undefined : "skipped, outside study area" },
    { label: "Noise score", short: "Noise", value: n(obs.noise_score) },
  ];
  const set = obs.conformal_set ?? [];
  const neighbours = (obs.neighbors ?? []).map((id) => ({ id, row: byId.get(id) }));
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <SpecimenTag
        catalogue={obs.obs_id}
        common={name}
        scientific={obs.pred_common ? obs.pred_label : null}
        aside={<span className="shrink-0 text-sm text-muted">Priority <span className="font-medium text-ink">{fixed(obs.priority)}</span></span>}
        fields={[
          { label: "Site", value: obs.site_id ?? "-" },
          ...(obs.timestamp ? [{ label: "Captured", value: when(obs.timestamp) }] : []),
          { label: "Modality", value: obs.modality ? obs.modality[0].toUpperCase() + obs.modality.slice(1) : "-" },
          { label: "Unfamiliarity", value: sigma(obs.ood_score) },
          { label: "Cluster", value: n(obs.cluster_id) !== null && (obs.cluster_id as number) >= 0 ? `C${obs.cluster_id}` : "None" },
          ...(obs.true_label ? [{ label: "Ground truth", value: obs.true_label }] : []),
        ]}
        chips={
          <>
            <BucketChip bucket={obs.bucket} />
            <PlausibilityChip obs={obs} />
            <GeoSkipped obs={obs} />
            {obs.conflict ? <Chip tone="alert" title="Audio and image models are both confident but disagree.">Audio and image disagree</Chip> : null}
            {obs.eval_set ? <Chip title="Which evaluation split this row belongs to.">Eval set: {obs.eval_set.replace(/_/g, " ")}</Chip> : null}
          </>
        }
        note={plain(obs.analyst_note ?? obs.explanation)}
        noteBy={obs.analyst_note ? "Canopy Analyst" : "Pipeline summary"}
      />

      <section aria-label="Media" className="min-w-0">
        <ObservationMedia obs={obs} />
      </section>

      <section className="rounded-panel border border-rule bg-panel shadow-card p-5">
        <HoverTraceBarChart
          title="Evidence"
          caption="Each signal behind the decision, from 0 to 100%"
          data={evidence}
          restIndex={0}
          height={180}
        />
      </section>

      <section className="rounded-panel border border-rule bg-panel shadow-card p-5">
        <h3 className="font-display text-lg text-ink">90% conformal set</h3>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {set.length ? (
            set.map((s) => <Chip key={s}>{s}</Chip>)
          ) : (
            <Chip tone="accent">Empty set, so no known species is plausible</Chip>
          )}
        </div>
        <h3 className="mt-5 font-display text-lg text-ink">Nearest known examples</h3>
        {neighbours.length ? (
          <ul className="mt-2 divide-y divide-rule border-y border-rule">
            {neighbours.map(({ id, row }) => (
              <li key={id}>
                {row ? (
                  <button
                    type="button"
                    onClick={() => onSelect(id)}
                    className="flex min-h-11 w-full items-center justify-between gap-3 px-1 text-left text-sm hover:bg-panel-2"
                  >
                    <span className="min-w-0 truncate text-ink">{row.pred_common || row.pred_label || "Unlabelled"}</span>
                    <span className="shrink-0 text-[13px] text-muted">{pct(row.confidence)}</span>
                  </button>
                ) : (
                  <span className="flex min-h-11 items-center truncate px-1 font-mono text-[13px] text-muted">{id}</span>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-sm text-muted">No neighbours exported.</p>
        )}
      </section>
    </div>
  );
}
