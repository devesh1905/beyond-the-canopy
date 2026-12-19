import type { Metadata } from "next";
import { Empty, PageHeader, Panel, StatStrip } from "@/components/kit";
import { ClustersView } from "@/components/views/clusters-view";
import { getClusters, getUmap, loadPage } from "@/lib/data";
import { fixed, plain } from "@/lib/format";
import type { Observation } from "@/lib/types";

export const metadata: Metadata = { title: "Unknown clusters" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function ClustersPage({ searchParams }: Props) {
  const { source, info, results } = await loadPage(await searchParams);
  const clusters = getClusters(source);
  const umap = getUmap(source);
  const byId = new Map(results.map((r) => [r.obs_id, r]));
  const medoids: Record<string, Observation> = {};
  for (const c of clusters) {
    const m = byId.get(c.medoid_obs_id);
    if (m) medoids[c.medoid_obs_id] = m;
  }
  const clustered = clusters.reduce((s, c) => s + (c.n ?? 0), 0);
  const dbcv = clusters.map((c) => c.dbcv).filter((v): v is number => typeof v === "number");
  return (
    <>
      <PageHeader
        title="Unknown clusters"
        lede="Sounds and frames the model could not place, grouped by similarity. A tight cluster seen at several sites on several days is the strongest lead for a species nobody has labelled yet."
        info={info}
      />
      <StatStrip
        stats={[
          { label: "Candidate clusters", value: String(clusters.length), note: "HDBSCAN on unfamiliar embeddings" },
          { label: "Clustered points", value: clustered.toLocaleString("en-US"), note: "Possibly-new observations grouped" },
          { label: "Mean DBCV", value: fixed(dbcv.length ? dbcv.reduce((a, b) => a + b, 0) / dbcv.length : null), note: "From -1 to 1, higher is tighter" },
          { label: "Artefact flags", value: String(clusters.filter((c) => c.artefact_flag).length), note: "Likely weather or sensor" },
        ]}
      />
      {umap.length ? <ClustersView points={umap} clusters={clusters} medoids={medoids} /> : <Empty>No map coordinates in umap.json.</Empty>}
      {clusters.length ? (
        <Panel title="All clusters" className="mt-6">
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Clusters table">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b border-rule text-left text-[13px] text-muted">
                  {["Cluster", "Closest guess", "Size", "Sites", "Days", "DBCV", "Artefact", "Summary"].map((h) => (
                    <th key={h} scope="col" className="py-2 pr-3 font-normal">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {clusters.map((c) => (
                  <tr key={c.cluster_id} className="border-b border-rule/70 align-top last:border-0">
                    <th scope="row" className="py-2.5 pr-3 text-left font-normal text-ink">C{c.cluster_id}</th>
                    <td className="py-2.5 pr-3 text-ink">{c.top_guess ?? "-"}</td>
                    <td className="py-2.5 pr-3 text-ink">{c.n}</td>
                    <td className="py-2.5 pr-3 text-muted">{c.n_sites ?? "-"}</td>
                    <td className="py-2.5 pr-3 text-muted">{c.n_days ?? "-"}</td>
                    <td className="py-2.5 pr-3 text-muted">{fixed(c.dbcv)}</td>
                    <td className="py-2.5 pr-3 text-muted">{c.artefact_flag ? "Yes" : "No"}</td>
                    <td className="max-w-[38ch] py-2.5 text-muted">{plain(c.summary)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      ) : null}
    </>
  );
}
