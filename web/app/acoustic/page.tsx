import type { Metadata } from "next";
import { Empty, Note, PageHeader, Panel, StatStrip } from "@/components/kit";
import { AudioClip, isAudio } from "@/components/media";
import { HoverTraceBarChart } from "@/components/ui/hover-trace-bar-chart";
import { ClipGallery, NoiseHistogram, StressCompare, type StressPair } from "@/components/views/acoustic-view";
import { getMetrics, getStress, getStressClips, loadPage } from "@/lib/data";
import { fixed, sigma } from "@/lib/format";
import { CASE_LABEL, stressData } from "@/lib/stress";

export const metadata: Metadata = { title: "Acoustic signals" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function AcousticPage({ searchParams }: Props) {
  const { source, info, results } = await loadPage(await searchParams);
  const metrics = getMetrics(source);
  const stress = getStress(source);
  const audio = results.filter((r) => r.modality === "audio" || r.modality === "fused" || r.spectrogram_url);
  const noise = audio.filter((r) => r.bucket === "noise");
  const scores = audio.map((r) => r.noise_score).filter((v): v is number => typeof v === "number");
  const ood = audio.map((r) => r.ood_score).filter((v): v is number => typeof v === "number");
  const by = metrics.by_modality as Record<string, { thresholds?: { t_noise?: number } }> | undefined;
  const threshold = by?.audio?.thresholds?.t_noise ?? null;

  // Clean clips paired with their noisy copies, from media/stress/manifest.csv.
  const clips = getStressClips();
  const pairs: StressPair[] = [];
  for (const c of clips.filter((x) => x.case === "clean")) {
    const id = c.sourceObs.split("/").pop()?.replace(/\.\w+$/, "") ?? c.sourceObs;
    const variants = clips
      .filter((x) => x.sourceObs === c.sourceObs && x.case !== "clean")
      .map((x) => ({ case: x.case, label: CASE_LABEL[x.case] ?? x.case, url: x.url }));
    if (variants.length) pairs.push({ id, species: c.trueLabel || "Unknown", clean: c.url, variants });
  }

  const noiseExamples = [...noise].sort((a, b) => (b.noise_score ?? 0) - (a.noise_score ?? 0)).slice(0, 6);

  return (
    <>
      <PageHeader
        title="Acoustic signals"
        lede="What the recorders heard, how much of it was weather and machines, and whether a call survives rain or a chainsaw on top of it."
        info={info}
      />
      {audio.length ? (
        <>
          <StatStrip
            stats={[
              { label: "Audio clips", value: audio.length.toLocaleString("en-US"), note: "Audio or fused recordings" },
              { label: "Rejected as noise", value: noise.length.toLocaleString("en-US"), note: `${((noise.length / audio.length) * 100).toFixed(1)}% of audio` },
              { label: "Mean noise score", value: fixed(scores.reduce((s, v) => s + v, 0) / (scores.length || 1)), note: "0 is a clean call, 1 pure noise" },
              { label: "Most unfamiliar", value: sigma(ood.length ? Math.max(...ood) : null), note: "Highest unfamiliarity score" },
            ]}
          />

          <div className="grid gap-6">
            <Panel title="Clean call against added noise" aside="Stress test">
              <StressCompare pairs={pairs} />
            </Panel>
            <Panel>
              {stress.audio.length ? (
                <div className="grid gap-6 lg:grid-cols-2">
                  <HoverTraceBarChart
                    title="Confidence under stress"
                    caption="Mean confidence per audio stress case"
                    data={stressData(stress.audio)}
                    restIndex={Math.max(0, stress.audio.findIndex((c) => c.case === "rain_0db"))}
                    height={210}
                  />
                  {stress.image.length ? (
                    <div className="border-t border-rule pt-5 lg:border-t-0 lg:border-l lg:pl-6 lg:pt-0">
                      <HoverTraceBarChart
                        title="Camera frames under stress"
                        caption="Mean confidence per image stress case"
                        data={stressData(stress.image)}
                        height={180}
                      />
                    </div>
                  ) : null}
                  {stress.borrowed ? (
                    <div className="lg:col-span-2">
                      <Note>Stress results come from the live run; the mock set has none.</Note>
                    </div>
                  ) : null}
                </div>
              ) : (
                <Empty>No stress test results were exported.</Empty>
              )}
            </Panel>
          </div>

          <Panel title="Noise scores by decision" aside={threshold !== null ? "Threshold from metrics.json" : "No threshold in metrics.json"} className="mt-6">
            <NoiseHistogram rows={audio} threshold={threshold} />
          </Panel>

          <Panel title="Clips worth a listen" className="mt-6">
            <ClipGallery rows={audio} />
          </Panel>

          <Panel title="Rejected as noise" aside="Highest noise scores first" className="mt-6">
            {noiseExamples.some((r) => isAudio(r.media_url)) ? (
              <ul className="grid gap-x-6 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
                {noiseExamples
                  .filter((r) => isAudio(r.media_url))
                  .map((r) => (
                    <li key={r.obs_id} className="min-w-0 border-t border-rule pt-3">
                      <p className="truncate font-mono text-[12px] text-muted">{r.obs_id}</p>
                      <p className="mb-2 text-sm text-ink">Noise score {fixed(r.noise_score)}</p>
                      <AudioClip url={r.media_url!} label={`rejected clip ${r.obs_id}`} />
                    </li>
                  ))}
              </ul>
            ) : (
              <ul className="divide-y divide-rule border-y border-rule">
                {noiseExamples.map((r) => (
                  <li key={r.obs_id} className="flex min-h-11 items-center justify-between gap-4 text-sm">
                    <span className="min-w-0 truncate font-mono text-[13px] text-muted">{r.obs_id}</span>
                    <span className="shrink-0 text-ink">Noise score {fixed(r.noise_score)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </>
      ) : (
        <Empty>No acoustic observations in this dataset.</Empty>
      )}
    </>
  );
}
