import type { Metadata } from "next";
import { Empty, PageHeader, Panel, StatStrip } from "@/components/kit";
import ActivityTerrain from "@/components/ui/activity-terrain";
import MetricCard, { type MetricPoint } from "@/components/ui/metric-card";
import { PlausibilityChip } from "@/components/views/observation-detail";
import { getTrends, loadPage } from "@/lib/data";
import { fixed, inStudyArea, pct, speciesGroup } from "@/lib/format";

export const metadata: Metadata = { title: "Trends and ecology" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

const DAY = 86_400_000;
const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
const HEAT = ["bg-heat-0", "bg-heat-1", "bg-heat-2", "bg-heat-3", "bg-heat-4"];

export default async function TrendsPage({ searchParams }: Props) {
  const { source, info, results } = await loadPage(await searchParams);
  const trends = getTrends(source).filter((t) => /^\d{4}-\d{2}-\d{2}/.test(t.date));

  const unusual = results
    .filter((r) => r.bucket !== "noise" && inStudyArea(r) && (r.confidence ?? 0) >= 0.7 && (r.geo_prior ?? 1) <= 0.25)
    .sort((a, b) => (b.unusual_score ?? 0) - (a.unusual_score ?? 0));

  if (!trends.length) {
    return (
      <>
        <PageHeader title="Trends and ecology" lede="Detections over time, by place and by group." info={info} />
        <Empty>No rows in trends.json.</Empty>
      </>
    );
  }

  const total = trends.reduce((s, t) => s + (t.count ?? 0), 0);
  const groupsOrder = ["Bird", "Mammal", "Amphibian", "Insect", "Other"];
  const groups = groupsOrder.filter((g) => trends.some((t) => speciesGroup(t.label) === g));

  // Daily series from the first to the last day.
  const days = trends.map((t) => t.date.slice(0, 10)).sort();
  const start = Date.parse(`${days[0]}T00:00:00Z`);
  const end = Date.parse(`${days.at(-1)}T00:00:00Z`);
  const n = Math.round((end - start) / DAY) + 1;
  const daily: MetricPoint[] = Array.from({ length: n }, (_, i) => ({ date: iso(start + i * DAY), parts: groups.map(() => 0) }));
  for (const t of trends) {
    const i = Math.round((Date.parse(`${t.date.slice(0, 10)}T00:00:00Z`) - start) / DAY);
    const g = groups.indexOf(speciesGroup(t.label));
    if (daily[i] && g >= 0) daily[i].parts[g] += t.count ?? 0;
  }
  const periods = [7, 14, 30, 90, 365, 730].filter((p) => p * 2 <= n).slice(-3);

  // Activity terrain: the last 26 weeks of the record.
  const terrainDays = Math.min(n, 26 * 7);
  const terrain = daily.slice(-terrainDays).map((d) => d.parts.reduce((a, b) => a + b, 0));

  // Heatmap: top species by count against the busiest sites.
  const bySpecies = new Map<string, number>();
  const bySite = new Map<string, number>();
  const cell = new Map<string, number>();
  for (const t of trends) {
    bySpecies.set(t.label, (bySpecies.get(t.label) ?? 0) + t.count);
    bySite.set(t.site_id, (bySite.get(t.site_id) ?? 0) + t.count);
    cell.set(`${t.label}|${t.site_id}`, (cell.get(`${t.label}|${t.site_id}`) ?? 0) + t.count);
  }
  const topSpecies = [...bySpecies.entries()].sort((a, b) => b[1] - a[1]).slice(0, 12).map(([k]) => k);
  const topSites = [...bySite.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([k]) => k).sort();
  const maxCell = Math.max(1, ...topSpecies.flatMap((s) => topSites.map((t) => cell.get(`${s}|${t}`) ?? 0)));
  const level = (v: number) => (v === 0 ? 0 : Math.min(4, Math.ceil((v / maxCell) * 4)));

  return (
    <>
      <PageHeader
        title="Trends and ecology"
        lede="When and where each group was detected, and the confident sightings that do not fit the place or the season."
        info={info}
      />
      <StatStrip
        stats={[
          { label: "Detections", value: total.toLocaleString("en-US"), note: "Non-noise, in trends.json" },
          { label: "Species", value: String(bySpecies.size), note: "Recorded over the window" },
          { label: "Active sites", value: String(bySite.size), note: "Recorders and cameras" },
          { label: "Unusual sightings", value: String(unusual.length), note: "Confident, low geo prior" },
        ]}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Panel>
          {periods.length ? (
            <MetricCard label="Detections by group" unit="detections" segments={groups} data={daily} periods={periods} />
          ) : (
            <Empty>The record is too short to compare periods.</Empty>
          )}
        </Panel>
        <Panel>
          <ActivityTerrain title="Daily detections" data={terrain} endDate={days.at(-1)!} />
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <Panel title="Species by site" aside={`Top ${topSpecies.length} species, ${topSites.length} busiest sites`}>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Species by site heatmap">
            <table className="w-full min-w-[560px] border-separate border-spacing-[3px] text-[13px]">
              <thead>
                <tr>
                  <th scope="col" className="text-left font-normal text-muted">
                    Species
                  </th>
                  {topSites.map((s) => (
                    <th key={s} scope="col" className="max-w-[64px] truncate px-1 text-center font-mono font-normal text-muted" title={s}>
                      {s.length > 7 ? s.slice(-6) : s}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {topSpecies.map((sp) => (
                  <tr key={sp}>
                    <th scope="row" className="max-w-[200px] truncate pr-2 text-left font-normal italic text-ink" title={sp}>
                      {sp}
                    </th>
                    {topSites.map((st) => {
                      const v = cell.get(`${sp}|${st}`) ?? 0;
                      const l = level(v);
                      return (
                        <td
                          key={st}
                          title={`${sp} at ${st}: ${v}`}
                          className={`h-8 min-w-8 rounded-[3px] text-center tabular-nums ${HEAT[l]} ${l >= 3 ? "text-white" : "text-ink"}`}
                        >
                          {v || ""}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 flex items-center gap-1.5 text-[13px] text-muted">
            Fewer
            {HEAT.map((h) => (
              <span key={h} aria-hidden className={`size-3 rounded-[3px] ${h}`} />
            ))}
            More detections
          </p>
        </Panel>

        <Panel title="Unusual here" aside="Confidence at least 70%, geo prior at most 0.25">
          {unusual.length ? (
            <ul className="divide-y divide-rule border-y border-rule">
              {unusual.slice(0, 8).map((r) => (
                <li key={r.obs_id} className="py-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <span className="font-display text-[17px] text-ink">{r.pred_common || r.pred_label}</span>
                    <span className="font-mono text-[12px] text-muted">{r.site_id ?? "-"}</span>
                  </div>
                  <p className="mt-1 text-[13px] text-muted">
                    Confidence {pct(r.confidence)}, unusual score {fixed(r.unusual_score)}
                  </p>
                  <div className="mt-1.5">
                    <PlausibilityChip obs={r} />
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">Nothing confident turned up where it should not be. Every confident sighting fits its place and month.</p>
          )}
          <p className="mt-3 text-[13px] text-muted">Possible range extensions or seasonal shifts. Worth a second look, not a conclusion.</p>
        </Panel>
      </div>
    </>
  );
}
