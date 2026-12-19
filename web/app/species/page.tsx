import type { Metadata } from "next";
import { PageHeader } from "@/components/kit";
import { SpeciesExplorer } from "@/components/views/species-explorer";
import { loadPage } from "@/lib/data";

export const metadata: Metadata = { title: "Species results" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function SpeciesPage({ searchParams }: Props) {
  const { info, results } = await loadPage(await searchParams);
  return (
    <>
      <PageHeader
        title="Species results"
        lede="Every observation the pipeline scored, highest investigation priority first. Filter the list, then open any row as a specimen tag with its media, evidence and 90% set."
        info={info}
      />
      <SpeciesExplorer rows={results} />
    </>
  );
}
