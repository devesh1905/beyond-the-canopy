import type { Metadata } from "next";
import { BucketGlyph, Empty, Note, PageHeader, Panel, StatStrip } from "@/components/kit";
import { CanopySpectrum } from "@/components/ui/canopy-spectrum";
import { HoverTraceBarChart } from "@/components/ui/hover-trace-bar-chart";
import { BucketRing, LocationMap, type MapPoint } from "@/components/views/home-charts";
import { BUCKET_LABEL, BUCKETS } from "@/lib/buckets";
import type { AnalystRun } from "@/lib/types";
import { getAnalyst, getClusters, getMetrics, loadPage } from "@/lib/data";
import { fixed, pct } from "@/lib/format";
import type { Bucket, Metrics } from "@/lib/types";

export const metadata: Metadata = { title: "Overview" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

export default async function Home({ searchParams }: Props) {
  const { source, info, results } = await loadPage(await searchParams);
  const metrics = getMetrics(source);
  const clusters = getClusters(source);
  const analyst = getAnalyst(source);

  const counts = Object.fromEntries(BUCKETS.map((b) => [b, 0])) as Record<Bucket, number>;
  for (const r of results) if (r.bucket in counts) counts[r.bucket]++;
  const species = new Set(
    results.filter((r) => (r.bucket === "known" || r.bucket === "uncertain") && r.pred_label).map((r) => r.pred_label),
  ).size;
  const nonNoise = results.filter((r) => r.bucket !== "noise" && num(r.confidence) !== null);
  const meanConf = nonNoise.length ? nonNoise.reduce((s, r) => s + (r.confidence ?? 0), 0) / nonNoise.length : null;
  const conflicts = results.filter((r) => r.conflict).length;
  const n = results.length;

  // The signature's heights: observations per confidence band.
  const bands = Array.from({ length: 10 }, () => 0);
  for (const r of results) {
    const c = num(r.confidence);
    if (c !== null) bands[Math.min(9, Math.floor(c * 10))]++;
  }
  const bandLabels = bands.map((_, i) => `${i * 10} to ${i * 10 + 10}% confidence`);

  const points: MapPoint[] = results
    .filter((r) => num(r.lat) !== null && num(r.lon) !== null)
    .map((r) => ({
      lat: r.lat as number,
      lon: r.lon as number,
      bucket: r.bucket,
      name: r.pred_common || r.pred_label || "Noise or empty",
      site: r.site_id ?? "unknown",
    }));

  return (
    <>
      <PageHeader
        title="Beyond the Canopy"
        lede="Multimodal biodiversity AI for the Nilgiris. Forest audio and camera traps are sorted into four decisions, so people only listen to what the model cannot settle."
        info={info}
      >
        <div className="absolute inset-y-0 right-0 hidden w-[46%] md:block">
          <CanopySpectrum bands={bands} labels={bandLabels} />
        </div>
      </PageHeader>

      <StatStrip
        stats={[
          { label: "Observations", value: n.toLocaleString("en-US"), note: `${conflicts} audio and image conflicts` },
          {
            label: "Species detected",
            value: String(species),
            note: num(metrics.n_known_species_in_gallery) !== null ? `${metrics.n_known_species_in_gallery} in the gallery` : "Known or uncertain",
          },
          { label: "Possibly new", value: String(counts.possibly_new), note: `${clusters.length} clusters found` },
          { label: "Noise rejected", value: String(counts.noise), note: n ? `${((counts.noise / n) * 100).toFixed(1)}% of the stream` : undefined },
          { label: "Mean confidence", value: pct(meanConf, 1), note: "Calibrated, noise excluded" },
        ]}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Panel>
          <BucketRing counts={counts} />
        </Panel>
        <Panel
          title="Where the observations come from"
          aside={`${points.length.toLocaleString("en-US")} of ${n.toLocaleString("en-US")} have coordinates`}
        >
          {points.length ? (
            <>
              <LocationMap points={points} />
              <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
                {BUCKETS.map((b) => (
                  <li key={b} className="flex items-center gap-1.5">
                    <BucketGlyph bucket={b} />
                    {BUCKET_LABEL[b]}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-[13px] text-muted">Coordinates of endangered species are rounded to 0.1° before export.</p>
            </>
          ) : (
            <Empty>No observation in this dataset carries coordinates.</Empty>
          )}
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <ScoreTable metrics={metrics} />
        <Panel>
          <AnalystPanel runs={analyst.runs} borrowed={analyst.borrowed} />
        </Panel>
      </div>
    </>
  );
}

const ANALYST_CHECKS: [string, string, keyof AnalystRun][] = [
  ["Faithful to evidence", "Faithful", "faithfulness"],
  ["Every claim supported", "Fully", "fully_faithful"],
  ["Follows the format", "Format", "format"],
  ["Right decision", "Decision", "decision"],
  ["Plain language", "Plain", "plain_language"],
  ["Agrees on priority", "Priority", "priority_agrees"],
];

/**
 * Reads every run in analyst.json (a copy of data/adaption/a6_scores.json).
 * The fine-tuned run is the newest whose name mentions canopy-analyst; the base
 * is the newest other run, preferring an untrained base of the same family.
 * Re-running scripts/export_web_data.py after a new eval fills this in.
 */
function pickRuns(runs: AnalystRun[]) {
  const isTuned = (r: AnalystRun) => /canopy[\s_-]?analyst/i.test(r.model);
  const tuned = [...runs].reverse().find(isTuned) ?? null;
  const others = runs.filter((r) => !isTuned(r));
  const base = [...others].reverse().find((r) => /untrained|base/i.test(r.model)) ?? others.at(-1) ?? null;
  return { base, tuned };
}

const score = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

function AnalystPanel({ runs, borrowed }: { runs: AnalystRun[]; borrowed: boolean }) {
  const { base, tuned } = pickRuns(runs);
  const shown = tuned ?? base;
  if (!shown) return <Empty>No Canopy Analyst evaluation has been exported yet.</Empty>;
  return (
    <>
      <HoverTraceBarChart
        title="Base model vs Canopy Analyst"
        caption={`${shown.model}, ${shown.n} explanations scored`}
        data={ANALYST_CHECKS.map(([label, short, k]) => {
          const b = base && tuned ? score(base[k]) : null;
          return {
            label,
            short,
            value: score(shown[k]),
            note: b !== null ? `base ${Math.round(b * 100)}%` : undefined,
            color: tuned ? "var(--color-accent)" : "var(--color-muted)",
          };
        })}
        restIndex={4}
        height={200}
      />
      <div className="mt-4 overflow-x-auto border-t border-rule pt-3" tabIndex={0} role="region" aria-label="Analyst scores by model">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-[13px] text-muted">
              <th scope="col" className="py-1.5 pr-3 font-normal">Check</th>
              <th scope="col" className="py-1.5 pr-3 text-right font-normal">Base model</th>
              <th scope="col" className="py-1.5 text-right font-normal">Canopy Analyst</th>
            </tr>
          </thead>
          <tbody>
            {ANALYST_CHECKS.map(([label, , k]) => (
              <tr key={k} className="border-t border-rule/70">
                <th scope="row" className="py-1.5 pr-3 text-left font-normal text-ink">{label}</th>
                <td className="py-1.5 pr-3 text-right text-muted">{base && score(base[k]) !== null ? `${Math.round(score(base[k])! * 100)}%` : "-"}</td>
                <td className="py-1.5 text-right text-ink">
                  {tuned && score(tuned[k]) !== null ? (
                    `${Math.round(score(tuned[k])! * 100)}%`
                  ) : (
                    <span className="rounded-tag border border-edge px-1.5 py-px text-[13px] text-muted">Pending</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[13px] text-muted">
        {tuned
          ? `Base: ${base?.model ?? "none"}. Canopy Analyst: ${tuned.model}.`
          : `Base: ${base?.model ?? "none"}. The fine-tuned Canopy Analyst has no eval in analyst.json yet; re-export after it runs.`}
      </p>
      {borrowed ? <div className="mt-3"><Note>Scores come from the live run; mock data has no analyst evaluation.</Note></div> : null}
    </>
  );
}

function ScoreTable({ metrics }: { metrics: Metrics }) {
  const by = (metrics.by_modality ?? null) as Record<string, Record<string, unknown>> | null;
  const audio = by?.audio ?? null;
  const image = by?.image ?? null;
  const acc = metrics.modality_accuracy ?? {};
  const target = num(metrics.conformal_target);
  const rows: { label: string; help: string; all: string; audio?: string; image?: string; target?: string }[] = [
    { label: "Known species, top-1", help: "Held-out recordings of known species where the first guess is right.", all: pct(metrics.known_top1, 1), audio: pct(audio?.known_top1, 1), image: pct(image?.known_top1, 1) },
    { label: "Known species, top-5", help: "The right species is among the first five guesses.", all: pct(metrics.known_top5, 1), audio: pct(audio?.known_top5, 1), image: pct(image?.known_top5, 1) },
    { label: "Open-set AUROC", help: "Separating unfamiliar species from known ones. 1.0 is perfect, 0.5 is chance.", all: fixed(metrics.open_set_auroc, 3), audio: fixed(audio?.open_set_auroc, 3), image: fixed(image?.open_set_auroc, 3) },
    { label: "False alarms at 95% recall", help: "Share of known species flagged as new when 95% of new ones are caught. Lower is better.", all: pct(metrics.open_set_fpr95 ?? metrics.fpr_at_95_near, 1), audio: pct(audio?.open_set_fpr95, 1), image: pct(image?.open_set_fpr95, 1) },
    { label: "Noise AUROC", help: "Separating rain, wind and engines from animals.", all: fixed(metrics.noise_auroc ?? metrics.open_set_auroc_noise, 3), audio: fixed(audio?.noise_auroc, 3), image: fixed(image?.noise_auroc, 3) },
    { label: "Conformal coverage", help: "How often the true species is inside the 90% set.", all: pct(metrics.conformal_coverage, 1), audio: pct(audio?.conformal_coverage, 1), image: pct(image?.conformal_coverage, 1), target: target !== null ? pct(target, 0) : undefined },
    { label: "Cluster quality (DBCV)", help: "How tight and separate the unknown clusters are, from -1 to 1.", all: fixed(metrics.dbcv, 2), audio: fixed(audio?.dbcv, 2), image: fixed(image?.dbcv, 2) },
    { label: "Accuracy, audio only", help: "Top-1 accuracy from sound alone.", all: pct(acc.audio_only, 1) },
    { label: "Accuracy, image only", help: "Top-1 accuracy from camera frames alone.", all: pct(acc.image_only, 1) },
    { label: "Accuracy, audio and image fused", help: "Top-1 accuracy when both agree in time.", all: pct(acc.fused, 1) },
  ];
  const split = !!(audio || image);
  return (
    <Panel title="Evaluation" aside="metrics.json">
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Evaluation table">
        <table className="w-full min-w-[420px] text-sm">
          <thead>
            <tr className="border-b border-rule text-left text-[13px] text-muted">
              <th scope="col" className="py-2 pr-3 font-normal">Measure</th>
              <th scope="col" className="py-2 pr-3 text-right font-normal">{split ? "Headline" : "Result"}</th>
              {split ? <th scope="col" className="py-2 pr-3 text-right font-normal">Audio</th> : null}
              {split ? <th scope="col" className="py-2 pr-3 text-right font-normal">Image</th> : null}
              <th scope="col" className="py-2 text-right font-normal">Target</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label} className="border-b border-rule/70 last:border-0">
                <th scope="row" className="py-2 pr-3 text-left font-normal text-ink" title={r.help}>
                  {r.label}
                </th>
                <td className="py-2 pr-3 text-right text-ink">{r.all}</td>
                {split ? <td className="py-2 pr-3 text-right text-muted">{r.audio ?? "-"}</td> : null}
                {split ? <td className="py-2 pr-3 text-right text-muted">{r.image ?? "-"}</td> : null}
                <td className="py-2 text-right text-muted">{r.target ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[13px] text-muted">Hover a measure for what it means. Only coverage has a stated target; no other target is claimed.</p>
    </Panel>
  );
}
