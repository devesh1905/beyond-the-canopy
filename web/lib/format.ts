/** Formatting helpers. Missing values render as a plain hyphen. */

export const MISSING = "-";

const num = (v: unknown): number | null =>
  typeof v === "number" && Number.isFinite(v) ? v : null;

export function pct(v: unknown, digits = 0): string {
  const n = num(v);
  return n === null ? MISSING : `${(n * 100).toFixed(digits)}%`;
}

export function fixed(v: unknown, digits = 2): string {
  const n = num(v);
  return n === null ? MISSING : n.toFixed(digits);
}

export function int(v: unknown): string {
  const n = num(v);
  return n === null ? MISSING : Math.round(n).toLocaleString("en-US");
}

export function sigma(v: unknown): string {
  const n = num(v);
  return n === null ? MISSING : `${n.toFixed(2)}σ`;
}

/** Text from the data, with dash ranges spelled out ("2.8 to 4.1 kHz"). */
export function plain(v: unknown): string {
  if (typeof v !== "string") return "";
  return v
    .replace(/(\d)\s*[\u2013\u2014]\s*(\d)/g, "$1 to $2")
    .replace(/\s*[\u2013\u2014]\s*/g, ", ");
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-11-22T06:29:00" or "2014-03-29 19:52:46" to "22 Nov 2026, 06:29" without timezone shifts. */
export function when(ts: string | null | undefined, withTime = true): string {
  if (!ts) return MISSING;
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(ts);
  if (!m) return MISSING;
  const date = `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}`;
  return withTime && m[4] ? `${date}, ${m[4]}:${m[5]}` : date;
}

/** Minutes since epoch for a timestamp string, read as UTC. */
export function minutes(ts: string | null | undefined): number | null {
  if (!ts) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(ts);
  if (!m) return null;
  return Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] ?? 0), +(m[5] ?? 0)) / 60000;
}

export function dayKey(ts: string | null | undefined): string | null {
  if (!ts) return null;
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(ts);
  return m ? m[1] : null;
}

export const displayName = (o: { pred_common: string | null; pred_label: string | null }, fallback = "Unlabelled") =>
  o.pred_common || o.pred_label || fallback;

const GROUPS: Record<string, string> = {
  "Eumyias albicaudatus": "Bird", "Montecincla cachinnans": "Bird", "Sholicola major": "Bird",
  "Elachura formosa": "Bird", "Turdus simillimus": "Bird", "Ficedula nigrorufa": "Bird",
  "Columba elphinstonii": "Bird", "Anthus nilghiriensis": "Bird", "Zosterops palpebrosus": "Bird",
  "Myophonus horsfieldii": "Bird", "Trogon fasciatus": "Bird", "Lophura nycthemera": "Bird",
  "Gallus sonneratii": "Bird", "Cyornis pallidipes": "Bird", "Aegithina tiphia": "Bird",
  "Pellorneum ruficeps": "Bird", "Stachyridopsis rufifrons": "Bird", "Psilopogon viridis": "Bird",
  "Pericrocotus flammeus": "Bird", "Spilornis cheela": "Bird", "Ketupa zeylonensis": "Bird",
  "Glaucidium radiatum": "Bird", "Aves": "Bird",
  "Semnopithecus johnii": "Mammal", "Martes gwatkinsii": "Mammal", "Nilgiritragus hylocrius": "Mammal",
  "Rusa unicolor": "Mammal", "Muntiacus muntjak": "Mammal", "Sus scrofa": "Mammal", "Bos gaurus": "Mammal",
  "Panthera pardus": "Mammal", "Cuon alpinus": "Mammal", "Viverricula indica": "Mammal",
  "Ratufa indica": "Mammal", "Funambulus sublineatus": "Mammal", "Macaca radiata": "Mammal",
  "Rodentia": "Mammal", "Procyon lotor": "Mammal", "Sciuridae": "Mammal", "Felis catus": "Mammal",
  "Canis latrans": "Mammal", "Canis lupus familiaris": "Mammal", "Lynx rufus": "Mammal",
  "Mustelidae": "Mammal", "Vulpes": "Mammal", "Cervidae": "Mammal", "Bos taurus": "Mammal",
  "Didelphis virginiana": "Mammal", "Chiroptera": "Mammal", "Lagomorpha": "Mammal",
  "Raorchestes tinniens": "Amphibian", "Raorchestes signatus": "Amphibian",
  "Pseudophilautus wynaadensis": "Amphibian", "Ghatixalus variabilis": "Amphibian",
  "Troides minos": "Insect",
};

/** Taxonomic group for the Trends page; mirrors infer_species_group in app/data.py. */
export function speciesGroup(label: string | null | undefined): string {
  if (!label) return "Other";
  if (GROUPS[label]) return GROUPS[label];
  const low = label.toLowerCase();
  if (/raorchestes|frog|philautus|ghatixalus/.test(low)) return "Amphibian";
  if (/troides|insect|cicada|moth/.test(low)) return "Insect";
  return "Other";
}

/** The Nilgiris study area, generously boxed (lat 10.8 to 12.0 N, lon 76.0 to 77.4 E). */
const STUDY = { latMin: 10.8, latMax: 12.0, lonMin: 76.0, lonMax: 77.4 };

/**
 * Whether the Nilgiris geo prior means anything for this observation. Rows with
 * coordinates must fall inside the study area; rows without them count unless
 * they come from a dataset recorded elsewhere (Caltech Camera Traps, California).
 */
export function inStudyArea(o: { obs_id: string; lat?: number | null; lon?: number | null }): boolean {
  if (typeof o.lat === "number" && typeof o.lon === "number" && Number.isFinite(o.lat) && Number.isFinite(o.lon)) {
    return o.lat >= STUDY.latMin && o.lat <= STUDY.latMax && o.lon >= STUDY.lonMin && o.lon <= STUDY.lonMax;
  }
  return !/^cct:/i.test(o.obs_id);
}
