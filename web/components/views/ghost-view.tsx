"use client";

import { useMemo, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Empty, Panel } from "@/components/kit";
import { pct } from "@/lib/format";
import type { GhostRegion, GhostRow, GhostVerdict } from "@/lib/types";
import { cn } from "@/lib/utils";

const WAVES = ["W0", "W1", "W2", "W3"];
const tick = { fill: "var(--color-muted)", fontSize: 12 };
const tip = { background: "var(--color-panel-2)", border: "1px solid var(--color-edge)", borderRadius: 4, fontSize: 13 };
const label = (v: unknown) => (Array.isArray(v) ? `${pct(v[0])} to ${pct(v[1])}` : pct(v));
/** A model is never quite certain, so probabilities stop short of 0% and 100%. */
const chance = (v: number) => (v > 0.99 ? ">99%" : v < 0.01 ? "<1%" : pct(v));
const title = (r: string) => r[0] + r.slice(1).toLowerCase();

export function RegionChart({ row }: { row: GhostRegion }) {
  const data = WAVES.map((wave, i) => ({ wave, raw: row.raw[i], corrected: row.corrected[i], range: [row.low[i], row.high[i]] }));
  return (
    <div
      role="img"
      aria-label={`${title(row.region)}: raw record ${pct(row.raw[0])} to ${pct(row.raw[3])}, corrected ${pct(row.corrected[0])} to ${pct(row.corrected[3])}`}
      className="mt-2 h-[200px]"
    >
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--color-rule)" />
          <XAxis dataKey="wave" tick={tick} stroke="var(--color-rule)" padding={{ left: 12, right: 12 }} />
          <YAxis domain={[0, 0.8]} ticks={[0, 0.2, 0.4, 0.6, 0.8]} tickFormatter={(v: number) => pct(v)} tick={tick} stroke="var(--color-rule)" width={40} />
          <Tooltip contentStyle={tip} formatter={label} />
          <Area dataKey="range" name="90% range" stroke="none" fill="var(--color-accent)" fillOpacity={0.16} isAnimationActive={false} />
          <Line dataKey="raw" name="Raw record" stroke="var(--color-edge)" strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
          <Line dataKey="corrected" name="Corrected" stroke="var(--color-accent)" strokeWidth={2.5} dot={{ r: 3, fill: "var(--color-accent)" }} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

const TABS: { key: GhostVerdict; help: string }[] = [
  { key: "Confirmed loss", help: "At least an 80% chance the species was here in W0 and is gone in W3." },
  { key: "Probable loss", help: "A 50 to 80% chance of a real loss. Treat as a lead, not a finding." },
  { key: "Ghost loss", help: "The raw record looks like a loss, but the chance of a real one is under 20%." },
  { key: "False gain", help: "The raw record looks like an arrival, but the chance of a real one is under 20%." },
  { key: "Real gain", help: "At least a 50% chance the species was absent in W0 and is here in W3." },
  { key: "Unresolved", help: "A 20 to 50% chance of a real loss. The evidence cannot settle it." },
];

function reason(r: GhostRow): string {
  const early = (a: number[]) => (a[0] + a[1]) / 2;
  const drop = (a: number[]) => (early(a) > 0 ? 1 - a[3] / early(a) : 0);
  const out: string[] = [];
  if (r.verdict.endsWith("loss") || r.verdict === "Unresolved") {
    out.push(`Detections went from ${r.raw[0]} in W0 to ${r.raw[3]} in W3.`);
    if (drop(r.audio) > 0.25) out.push(`Recorder time in W3 was down ${pct(drop(r.audio))} on the first two waves.`);
    if (drop(r.camera) > 0.25) out.push(`Camera time in W3 was down ${pct(drop(r.camera))} on the first two waves.`);
    if (r.verdict === "Ghost loss") {
      out.push(
        r.p[3] >= 0.5
          ? `Allowing for that, the species is probably still here (${chance(r.p[3])}).`
          : `It was probably never here: the W0 detections look like false alarms (${chance(r.p[0])} chance of presence then).`,
      );
    } else if (r.verdict !== "Unresolved") {
      out.push(`The silence is still stronger than the coverage explains. The most likely loss is by ${r.wave}.`);
      if (r.disturbance[3] - r.disturbance[0] > 0.1) out.push(`Disturbance rose from ${r.disturbance[0]} to ${r.disturbance[3]}.`);
      if (r.canopy[0] - r.canopy[3] > 0.1) out.push(`Canopy fell from ${pct(r.canopy[0])} to ${pct(r.canopy[3])}.`);
    }
  } else {
    out.push(`Detections went from ${r.raw[0]} in W0 to ${r.raw[3]} in W3.`);
    if (r.f2) out.push("W3 surveys here used firmware F2, which raises false alarms.");
    if (r.verdict === "False gain")
      out.push(r.p[0] >= 0.5 ? `The species was probably here all along (${chance(r.p[0])} in W0).` : `It is probably still absent (${chance(r.p[3])} chance of presence).`);
    else out.push(`Presence rose from ${chance(r.p[0])} to ${chance(r.p[3])}, more than false alarms explain.`);
  }
  return out.join(" ");
}

export function VerdictExplorer({ rows }: { rows: GhostRow[] }) {
  const [tab, setTab] = useState<GhostVerdict>("Confirmed loss");
  const [region, setRegion] = useState("ALL");
  const [picked, setPicked] = useState<string | null>(null);
  const regions = useMemo(() => [...new Set(rows.map((r) => r.region))].sort(), [rows]);
  const inRegion = useMemo(() => rows.filter((r) => region === "ALL" || r.region === region), [rows, region]);
  const list = useMemo(() => {
    const strength = (r: GhostRow) => (tab === "False gain" ? r.raw[3] - r.raw[0] : tab === "Real gain" ? r.p[3] - r.p[0] : tab === "Ghost loss" ? r.raw[0] : r.loss);
    return inRegion.filter((r) => r.verdict === tab).sort((a, b) => strength(b) - strength(a) || b.weight - a.weight);
  }, [inRegion, tab]);
  const id = (r: GhostRow) => `${r.site}|${r.species}`;
  const sel = list.find((r) => id(r) === picked) ?? list[0];

  return (
    <Panel
      title="Real loss or just silence?"
      aside={
        <label className="inline-flex items-center gap-2">
          Region
          <select value={region} onChange={(e) => setRegion(e.target.value)} className="min-h-11 rounded-tag border border-edge bg-panel px-3 text-sm text-ink">
            <option value="ALL">All</option>
            {regions.map((r) => (
              <option key={r} value={r}>{title(r)}</option>
            ))}
          </select>
        </label>
      }
    >
      <div className="flex flex-wrap gap-2" role="group" aria-label="Verdict">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            aria-pressed={tab === t.key}
            onClick={() => setTab(t.key)}
            className={cn(
              "min-h-11 rounded-full border px-4 text-sm",
              tab === t.key ? "border-accent bg-accent text-accent-ink" : "border-rule bg-panel text-ink hover:bg-panel-2",
            )}
          >
            {t.key} {inRegion.filter((r) => r.verdict === t.key).length}
          </button>
        ))}
      </div>
      <p className="mt-3 text-sm text-muted">{TABS.find((t) => t.key === tab)!.help}</p>

      {sel ? (
        <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <ul className="max-h-[420px] divide-y divide-rule overflow-y-auto border-y border-rule">
            {list.map((r) => (
              <li key={id(r)}>
                <button
                  type="button"
                  aria-pressed={r === sel}
                  onClick={() => setPicked(id(r))}
                  className={cn("flex min-h-11 w-full items-center justify-between gap-3 px-3 py-2 text-left", r === sel ? "bg-accent-wash" : "hover:bg-panel-2")}
                >
                  <span className="min-w-0 truncate">
                    <span className="font-mono text-[13px] text-ink">{r.species} at {r.site}</span>
                    <span className="ml-2 text-[13px] text-muted">{title(r.region)}</span>
                  </span>
                  <span className="shrink-0 text-sm text-ink">
                    {chance(r.p[0])} to {chance(r.p[3])}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <div className="min-w-0">
            <h3 className="font-display text-[17px] text-ink">
              {sel.species} at {sel.site}
            </h3>
            <p className="mt-0.5 text-[13px] text-muted">
              {sel.guild.replace("_", " ")}, conservation weight {sel.weight}. Chance of a real loss {chance(sel.loss)} (90% range {chance(sel.lossLow)} to {chance(sel.lossHigh)}).
            </p>
            <p className="mt-3 max-w-[62ch] text-[15px] text-ink">{reason(sel)}</p>
            <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Evidence by wave">
              <table className="w-full min-w-[380px] text-sm">
                <thead>
                  <tr className="border-b border-rule text-[13px] text-muted">
                    <th scope="col" className="py-2 text-left font-normal">Wave</th>
                    {WAVES.map((w) => (
                      <th key={w} scope="col" className="py-2 text-right font-normal">{w}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-rule">
                  {[
                    ["Chance of presence", sel.p.map((x) => chance(x))],
                    ["90% range", sel.p.map((_, i) => `${chance(sel.low[i])} to ${chance(sel.high[i])}`)],
                    ["Detections", sel.raw.map(String)],
                    ["Recorder minutes", sel.audio.map(String)],
                    ["Camera minutes", sel.camera.map(String)],
                  ].map(([k, cells], i) => (
                    <tr key={k as string}>
                      <th scope="row" className="py-2 pr-2 text-left font-normal text-muted">{k}</th>
                      {(cells as string[]).map((c, j) => (
                        <td key={j} className={cn("whitespace-nowrap py-2 pl-2 text-right", i === 0 ? "font-medium text-ink" : "text-ink", i === 1 && "text-[12px] text-muted")}>{c}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        <div className="mt-4">
          <Empty>None in this region.</Empty>
        </div>
      )}
    </Panel>
  );
}
