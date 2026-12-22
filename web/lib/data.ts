import fs from "node:fs";
import path from "node:path";
import { cookies } from "next/headers";
import type {
  AnalystRun,
  Cluster,
  GhostData,
  Meta,
  Metrics,
  Observation,
  Source,
  SourceInfo,
  StressCase,
  TrendRow,
  UmapPoint,
} from "./types";

/** Server-only data access. The JSON lives in public/data (live) and public/data-mock (mock). */

const PUBLIC = path.join(process.cwd(), "public");
const DIRS: Record<Source, { data: string; media: string }> = {
  live: { data: "data", media: "media" },
  mock: { data: "data-mock", media: "media-mock" },
};
const REQUIRED = ["results.json", "clusters.json", "umap.json", "metrics.json", "trends.json"];

export const SOURCE_COOKIE = "canopy-src";

type SearchParams = Record<string, string | string[] | undefined>;

export function liveComplete() {
  return REQUIRED.every((f) => fs.existsSync(path.join(PUBLIC, DIRS.live.data, f)));
}

/** ?src= wins, then the cookie, then live. Live falls back to mock when its files are missing. */
export async function resolveSource(searchParams?: SearchParams): Promise<{ source: Source; fellBack: boolean }> {
  const q = searchParams?.src;
  const fromQuery = Array.isArray(q) ? q[0] : q;
  let wanted: Source = "live";
  if (fromQuery === "mock" || fromQuery === "live") wanted = fromQuery;
  else {
    const jar = await cookies();
    const c = jar.get(SOURCE_COOKIE)?.value;
    if (c === "mock" || c === "live") wanted = c;
  }
  if (wanted === "live" && !liveComplete()) return { source: "mock", fellBack: true };
  return { source: wanted, fellBack: false };
}

const cache = new Map<string, { mtime: number; value: unknown }>();

/** Reads JSON, tolerating the bare NaN that pandas writes into some files. */
function readJson<T>(file: string, fallback: T): T {
  try {
    const stat = fs.statSync(file);
    const hit = cache.get(file);
    if (hit && hit.mtime === stat.mtimeMs) return hit.value as T;
    const text = fs.readFileSync(file, "utf8").replace(/\bNaN\b/g, "null").replace(/-?\bInfinity\b/g, "null");
    const value = JSON.parse(text) as T;
    cache.set(file, { mtime: stat.mtimeMs, value });
    return value;
  } catch {
    return fallback;
  }
}

const dataFile = (source: Source, name: string) => path.join(PUBLIC, DIRS[source].data, name);
const other = (s: Source): Source => (s === "live" ? "mock" : "live");

/** A media path from the contract to a URL, trying the active folder first, then the other one. */
export function mediaUrl(rel: string | null | undefined, source: Source): string | null {
  if (!rel || typeof rel !== "string") return null;
  const clean = rel.replace(/\\/g, "/").replace(/^\/+/, "");
  if (clean.includes("..")) return null;
  for (const s of [source, other(source)]) {
    const dir = DIRS[s].media;
    if (fs.existsSync(path.join(PUBLIC, dir, clean))) return `/${dir}/${clean.split("/").map(encodeURIComponent).join("/")}`;
  }
  return null;
}

function normaliseList(v: unknown): string[] {
  if (Array.isArray(v)) return v.map(String);
  if (typeof v === "string" && v.trim()) {
    try {
      const p = JSON.parse(v);
      if (Array.isArray(p)) return p.map(String);
    } catch {
      /* comma list */
    }
    return v.split(",").map((s) => s.trim()).filter(Boolean);
  }
  return [];
}

export function getResults(source: Source): Observation[] {
  const rows = readJson<Observation[]>(dataFile(source, "results.json"), []);
  return rows.map((r) => ({
    ...r,
    conformal_set: normaliseList(r.conformal_set),
    neighbors: normaliseList(r.neighbors),
    media_url: mediaUrl(r.media_path, source),
    spectrogram_url: mediaUrl(r.spectrogram_path, source),
  }));
}

export const getClusters = (source: Source) =>
  readJson<Cluster[]>(dataFile(source, "clusters.json"), []).sort((a, b) => a.cluster_id - b.cluster_id);
export const getUmap = (source: Source) => readJson<UmapPoint[]>(dataFile(source, "umap.json"), []);
export const getTrends = (source: Source) => readJson<TrendRow[]>(dataFile(source, "trends.json"), []);
export const getMetrics = (source: Source) => readJson<Metrics>(dataFile(source, "metrics.json"), {});
export const getMeta = (source: Source) => readJson<Meta>(dataFile(source, "meta.json"), {});

/** Stress and analyst results come from the pipeline run; mock mode borrows the live files and says so. */
export function getStress(source: Source): { audio: StressCase[]; image: StressCase[]; borrowed: boolean } {
  for (const s of [source, other(source)]) {
    const v = readJson<{ audio?: StressCase[]; image?: StressCase[] } | null>(dataFile(s, "stress.json"), null);
    if (v) return { audio: v.audio ?? [], image: v.image ?? [], borrowed: s !== source };
  }
  return { audio: [], image: [], borrowed: false };
}

export function getAnalyst(source: Source): { runs: AnalystRun[]; borrowed: boolean } {
  for (const s of [source, other(source)]) {
    const v = readJson<AnalystRun[] | null>(dataFile(s, "analyst.json"), null);
    if (v) return { runs: v, borrowed: s !== source };
  }
  return { runs: [], borrowed: false };
}

/** Bonus mission results, written by scripts/run_ghost.py. Not part of the mock set. */
export const getGhost = () => readJson<GhostData | null>(dataFile("live", "ghost.json"), null);

export interface StressClip {
  case: string;
  url: string;
  sourceObs: string;
  trueLabel: string;
  expect: string;
}

/** media/stress/manifest.csv: the clean clip and its rain, chainsaw and engine copies. */
export function getStressClips(): StressClip[] {
  const file = path.join(PUBLIC, "media", "stress", "manifest.csv");
  if (!fs.existsSync(file)) return [];
  const lines = fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean);
  const head = parseCsvLine(lines[0]);
  const idx = (k: string) => head.indexOf(k);
  const out: StressClip[] = [];
  for (const line of lines.slice(1)) {
    const c = parseCsvLine(line);
    if (c[idx("modality")] !== "audio") continue;
    const url = mediaUrl(c[idx("file")], "live");
    if (!url) continue;
    out.push({ case: c[idx("case")], url, sourceObs: c[idx("source_obs_id")], trueLabel: c[idx("true_label")], expect: c[idx("expect")] });
  }
  return out;
}

export function parseCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = "";
  let q = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (q) {
      if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
      else if (ch === '"') q = false;
      else cur += ch;
    } else if (ch === '"') q = true;
    else if (ch === ",") { out.push(cur); cur = ""; }
    else cur += ch;
  }
  out.push(cur);
  return out;
}

export async function loadPage(searchParams?: SearchParams) {
  const { source, fellBack } = await resolveSource(searchParams);
  const meta = getMeta(source);
  const results = getResults(source);
  const info: SourceInfo = { source, fellBack, generatedAt: meta.generated_at ?? null, count: results.length };
  return { source, info, results };
}
