import { BUCKET_LABEL, isBucket } from "./buckets";
import type { StressCase } from "./types";

export const CASE_LABEL: Record<string, string> = {
  clean: "Clean",
  rain_0db: "Rain at 0 dB",
  saw_m5db: "Chainsaw at -5 dB",
  engine: "Engine",
  chorus: "Dawn chorus",
  noise_only: "Noise only",
  blank: "Blank frame",
  blur: "Blur",
  crop_edge: "Edge crop",
  dark: "Dark",
  ir_night: "IR at night",
};

export function stressData(cases: StressCase[]) {
  return cases.map((c) => {
    const routed = Object.entries(c.buckets ?? {})
      .map(([b, k]) => `${isBucket(b) ? BUCKET_LABEL[b].toLowerCase() : b} ${k}`)
      .join(", ");
    return {
      label: CASE_LABEL[c.case] ?? c.case,
      short: (CASE_LABEL[c.case] ?? c.case).split(" ")[0],
      value: c.conf,
      note: `${c.n} clips, routed ${routed}`,
    };
  });
}

