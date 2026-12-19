import type { Metadata } from "next";
import { Empty, PageHeader } from "@/components/kit";
import { CameraView } from "@/components/views/camera-view";
import { loadPage } from "@/lib/data";

export const metadata: Metadata = { title: "Camera traps" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function CameraPage({ searchParams }: Props) {
  const { info, results } = await loadPage(await searchParams);
  const frames = results.filter((r) => r.modality === "image" || r.modality === "fused");
  return (
    <>
      <PageHeader
        title="Camera traps"
        lede="Frames from the camera stations with the detector's boxes drawn in, grouped into bursts when one animal triggers several shots."
        info={info}
      />
      {frames.length ? <CameraView rows={frames} /> : <Empty>No camera-trap observations in this dataset.</Empty>}
    </>
  );
}
