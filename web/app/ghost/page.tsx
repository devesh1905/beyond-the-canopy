import type { Metadata } from "next";
import { Empty, PageHeader, Panel, StatStrip } from "@/components/kit";
import { RegionChart, VerdictExplorer } from "@/components/views/ghost-view";
import { getGhost } from "@/lib/data";
import { pct } from "@/lib/format";
import type { GhostData } from "@/lib/types";

export const metadata: Metadata = { title: "Ghost population" };

const title = (r: string) => r[0] + r.slice(1).toLowerCase();
const guild = (g: string) => g.replace("_", " ");

/** What changed in how a region was observed, read from the survey log. */
function observationNote(d: GhostData, region: string) {
  const mean = (m: string, waves: string[], k: "minutes" | "f2") => {
    const v = d.coverage.filter((c) => c.region === region && c.modality === m && waves.includes(c.wave)).map((c) => c[k]);
    return v.reduce((a, b) => a + b, 0) / v.length;
  };
  const parts: string[] = [];
  for (const [m, name] of [["audio", "recorder"], ["camera", "camera"]]) {
    const change = mean(m, ["W2", "W3"], "minutes") / mean(m, ["W0", "W1"], "minutes") - 1;
    if (change < -0.15) parts.push(`${name} time fell ${pct(-change)}`);
  }
  const f2 = mean("audio", ["W2", "W3"], "f2");
  if (f2 > 0) parts.push(`${f2 > 0.99 ? "all" : `${pct(f2)} of`} surveys moved to firmware F2`);
  const s = parts.join("; ");
  return s ? `From W2: ${s}.` : "Coverage held steady.";
}

export default function GhostPage() {
  const d = getGhost();
  const lede = "Which species are truly disappearing, and which are only no longer being detected.";
  if (!d) {
    return (
      <>
        <PageHeader title="Ghost population" lede={lede} />
        <Empty>No results yet. Run scripts/run_ghost.py to create them.</Empty>
      </>
    );
  }
  const v = d.validation;
  const n = d.blind_verdicts;
  const losses = (n["Confirmed loss"] ?? 0) + (n["Probable loss"] ?? 0);
  const regions = d.region_priorities.map((r) => r.region);
  const chosen = d.sites.filter((s) => s.selected);

  return (
    <>
      <PageHeader title="Ghost population" lede={lede} />
      <StatStrip
        stats={[
          { label: "Losses in the raw record", value: String(d.blind_raw_losses), note: "Seen in W0, not in W3" },
          { label: "Losses the model supports", value: String(losses), note: `${n["Confirmed loss"] ?? 0} confirmed, ${n["Probable loss"] ?? 0} probable` },
          { label: "Ghost losses", value: String(n["Ghost loss"] ?? 0), note: "Went quiet, but no real loss" },
          { label: "Sites to visit", value: String(chosen.length), note: `${d.plan.spent} of ${d.plan.budget} units spent` },
        ]}
      />

      <Panel title="What each region really did" aside="Share of site and species pairs occupied, 60 blind sites">
        <div className="grid gap-x-8 gap-y-6 lg:grid-cols-3">
          {regions.map((r) => {
            const row = d.regions.find((x) => x.region === r && x.split === "BLIND")!;
            const delta = (a: number[]) => {
              const c = Math.round((a[3] - a[0]) * 100);
              return `${c > 0 ? "+" : ""}${c} points`;
            };
            return (
              <div key={r} className="min-w-0">
                <h3 className="font-display text-[17px] text-ink">{title(r)}</h3>
                <p className="mt-0.5 text-[13px] text-muted">
                  Raw {delta(row.raw)}, corrected {delta(row.corrected)}
                </p>
                <RegionChart row={row} />
                <p className="mt-1 text-[13px] text-muted">{observationNote(d, r)}</p>
              </div>
            );
          })}
        </div>
        <p className="mt-5 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted">
          <span className="inline-flex items-center gap-2">
            <span aria-hidden className="h-0 w-5 border-t-2 border-dashed border-edge" />
            Raw record
          </span>
          <span className="inline-flex items-center gap-2">
            <span aria-hidden className="h-2.5 w-5 border-y-[3px] border-accent-wash bg-accent" />
            Corrected, with 90% range
          </span>
        </p>
      </Panel>

      <div className="mt-6">
        <VerdictExplorer rows={d.rows} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Panel title="Where to send the field team" aside={`${d.plan.spent} of ${d.plan.budget} units, ${chosen.length} sites`}>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Chosen field sites">
            <table className="w-full min-w-[460px] text-sm">
              <thead>
                <tr className="border-b border-rule text-left text-[13px] text-muted">
                  <th scope="col" className="py-2 font-normal">Site</th>
                  <th scope="col" className="py-2 font-normal">Region</th>
                  <th scope="col" className="py-2 pr-6 text-right font-normal">Cost</th>
                  <th scope="col" className="py-2 font-normal">Check first</th>
                  <th scope="col" className="py-2 text-right font-normal" title="Share of refitted models that also chose this site">Agreement</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-rule">
                {regions.flatMap((r) =>
                  chosen.filter((s) => s.region === r).map((s) => (
                    <tr key={s.site_id}>
                      <th scope="row" className="py-2 text-left font-mono text-[13px] font-normal text-ink">{s.site_id}</th>
                      <td className="py-2 text-muted">{title(s.region)}</td>
                      <td className="py-2 pr-6 text-right">{s.audit_cost}</td>
                      <td className="py-2 font-mono text-[13px] text-ink">{s.check_species.split(" ").join(", ")}</td>
                      <td className="py-2 text-right">{pct(s.selection_stability)}</td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[13px] text-muted">
            The best possible use of the budget with at least two sites per region. It is worth {(d.plan.value / d.plan.random_plan_value).toFixed(1)} times
            the average random plan. Agreement is how often refitted models pick the same site.
          </p>
        </Panel>

        <Panel title="Most at risk" aside="Blind sites, by weighted losses">
          <ol className="divide-y divide-rule border-y border-rule">
            {d.priorities.slice(0, 8).map((p) => (
              <li key={p.region + p.species_id} className="flex items-baseline justify-between gap-3 py-2.5">
                <span className="min-w-0">
                  <span className="font-mono text-[13px] text-ink">{p.species_id}</span>
                  <span className="ml-2 text-sm text-muted">{guild(p.guild)}, {title(p.region)}</span>
                </span>
                <span className="shrink-0 text-sm text-ink">
                  {p.occupied_W0.toFixed(0)} to {p.occupied_W3.toFixed(0)} sites
                </span>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-[13px] text-muted">
            Estimated sites occupied in W0 and W3, out of 20 per region. Ranked by expected losses times conservation weight, so a species that also gained new sites can still rank high.
          </p>
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Panel title="Can you trust it?" aside="60 calibration sites, each predicted unseen">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-rule text-[13px] text-muted">
                <th scope="col" className="py-2 text-left font-normal">Check against known truth</th>
                <th scope="col" className="py-2 text-right font-normal">Raw record</th>
                <th scope="col" className="py-2 text-right font-normal">Corrected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {[
                ["Presence called correctly", pct(v.naive_accuracy), pct(v.presence_accuracy)],
                ["Called losses that were real", pct(v.naive_loss_precision), pct(v.loss_precision)],
                ["Real losses found", pct(v.naive_loss_recall), pct(v.loss_recall)],
              ].map(([k, a, b]) => (
                <tr key={k}>
                  <th scope="row" className="py-2.5 text-left font-normal text-ink">{k}</th>
                  <td className="py-2.5 text-right text-muted">{a}</td>
                  <td className="py-2.5 text-right font-medium text-ink">{b}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul className="mt-4 space-y-1 text-[13px] text-muted">
            {Object.entries(v.verdicts).map(([k, x]) => (
              <li key={k}>
                {k}: {x.correct} of {x.n} {x.claim}
              </li>
            ))}
          </ul>
        </Panel>
        <Panel title="What was wrong with the data" aside="Every repair is counted">
          <dl className="divide-y divide-rule border-y border-rule text-sm">
            {Object.entries(d.cleaning).filter(([, c]) => c > 0).sort((a, b) => b[1] - a[1]).map(([k, c]) => (
              <div key={k} className="flex justify-between gap-4 py-1.5">
                <dt className="text-muted">{k}</dt>
                <dd className="text-ink">{c.toLocaleString("en-US")}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-[13px] text-muted">
            Firmware F2 also raised false alarms from {pct(d.false_alarm_rate.F1, 1)} to {pct(d.false_alarm_rate.F2, 1)} where the species was absent.
          </p>
        </Panel>
      </div>
    </>
  );
}
