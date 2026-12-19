export type Bucket = "known" | "uncertain" | "possibly_new" | "noise";
export type Source = "live" | "mock";

/** One row of results.json (docs/DATA_CONTRACT.md). Any field can be null. */
export interface Observation {
  obs_id: string;
  modality: "audio" | "image" | "fused" | string;
  timestamp: string | null;
  lat: number | null;
  lon: number | null;
  site_id: string | null;
  media_path: string | null;
  spectrogram_path: string | null;
  bucket: Bucket;
  pred_label: string | null;
  pred_common: string | null;
  confidence: number | null;
  conformal_set: string[] | null;
  ood_score: number | null;
  noise_score: number | null;
  audio_label: string | null;
  audio_conf: number | null;
  image_label: string | null;
  image_conf: number | null;
  conflict: boolean | null;
  geo_prior: number | null;
  plausibility: string | null;
  unusual_score: number | null;
  cluster_id: number | null;
  priority: number | null;
  neighbors: string[] | null;
  explanation: string | null;
  eval_set?: string | null;
  true_label?: string | null;
  bboxes?: number[][] | string | null;
  /** Resolved on the server: a URL under /media or /media-mock, or null. */
  media_url?: string | null;
  spectrogram_url?: string | null;
}

export interface Cluster {
  cluster_id: number;
  n: number;
  medoid_obs_id: string;
  dbcv: number | null;
  n_sites: number | null;
  n_days: number | null;
  artefact_flag: boolean | null;
  umap_x: number;
  umap_y: number;
  top_guess: string | null;
  summary: string | null;
}

export interface UmapPoint {
  obs_id: string;
  x: number;
  y: number;
  bucket: Bucket;
  cluster_id: number;
  pred_label: string | null;
}

export interface TrendRow {
  date: string;
  site_id: string;
  label: string;
  count: number;
}

export interface StressCase {
  case: string;
  n: number;
  conf: number | null;
  clean_conf: number | null;
  same_as_clean: number | null;
  correct: number | null;
  buckets: Record<string, number>;
  expect: string;
}

export interface AnalystRun {
  model: string;
  seconds?: number;
  n: number;
  faithfulness: number;
  fully_faithful: number;
  format: number;
  decision: number;
  plain_language: number;
  priority_agrees: number;
  reference_completions?: Record<string, number>;
}

export type Metrics = Record<string, unknown> & {
  known_top1?: number;
  known_top5?: number;
  open_set_auroc?: number;
  open_set_fpr95?: number;
  noise_auroc?: number;
  conformal_coverage?: number;
  conformal_target?: number;
  dbcv?: number | null;
  modality_accuracy?: Record<string, number>;
  n_known_species_in_gallery?: number;
};

export interface Meta {
  generated_at?: string;
  source?: string;
  counts?: Record<string, number>;
}

export interface SourceInfo {
  source: Source;
  /** Asked for live but its files are missing, so mock is shown. */
  fellBack: boolean;
  generatedAt: string | null;
  count: number;
}

export interface FeedbackRow {
  obs_id: string;
  action: string;
  label: string;
  timestamp: string;
}
