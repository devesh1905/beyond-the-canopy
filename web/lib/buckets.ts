import type { Bucket } from "./types";

export const BUCKETS: Bucket[] = ["known", "uncertain", "possibly_new", "noise"];

export const BUCKET_LABEL: Record<Bucket, string> = {
  known: "Known",
  uncertain: "Uncertain",
  possibly_new: "Possibly new",
  noise: "Noise",
};

export const BUCKET_HELP: Record<Bucket, string> = {
  known: "Confident match to a species in the gallery.",
  uncertain: "Several species are plausible; the 90% set holds more than one.",
  possibly_new: "Unlike any trained species. A candidate for review.",
  noise: "Rain, wind, engines or an empty frame. Not a biological signal.",
};

/** CSS variable for each bucket. These four colours mean buckets and nothing else. */
export const BUCKET_VAR: Record<Bucket, string> = {
  known: "var(--color-known)",
  uncertain: "var(--color-uncertain)",
  possibly_new: "var(--color-new)",
  noise: "var(--color-noise)",
};

/** Each bucket also has its own shape, so colour is never the only cue. */
export const BUCKET_SHAPE: Record<Bucket, "circle" | "diamond" | "triangle" | "square"> = {
  known: "circle",
  uncertain: "diamond",
  possibly_new: "triangle",
  noise: "square",
};

export const isBucket = (v: unknown): v is Bucket =>
  typeof v === "string" && (BUCKETS as string[]).includes(v);
