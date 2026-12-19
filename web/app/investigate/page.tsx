import type { Metadata } from "next";
import { PageHeader } from "@/components/kit";
import { InvestigateView } from "@/components/views/investigate-view";
import { loadPage } from "@/lib/data";

export const metadata: Metadata = { title: "Investigate first" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function InvestigatePage({ searchParams }: Props) {
  const { info, results } = await loadPage(await searchParams);
  const queue = results.filter((r) => r.bucket !== "noise").sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0));
  return (
    <>
      <PageHeader
        title="Investigate first"
        lede="The review queue, highest priority first. Confirm what the model got right, flag what looks new, and throw out noise. Every choice is saved to feedback.csv for the next training round."
        info={info}
      />
      <InvestigateView queue={queue} />
    </>
  );
}
