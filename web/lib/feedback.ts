import fs from "node:fs";
import path from "node:path";
import type { FeedbackRow } from "./types";
import { parseCsvLine } from "./data";

/** outputs/feedback.csv at the repo root, the same file app/data.py append_feedback writes. */
export const FEEDBACK_CSV = path.resolve(process.cwd(), "..", "outputs", "feedback.csv");
const COLUMNS = ["obs_id", "action", "label", "timestamp"] as const;

const cell = (v: string) => (/[",\r\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);

export function readFeedback(): FeedbackRow[] {
  if (!fs.existsSync(FEEDBACK_CSV)) return [];
  const lines = fs.readFileSync(FEEDBACK_CSV, "utf8").split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return [];
  const head = parseCsvLine(lines[0]);
  return lines.slice(1).map((l) => {
    const c = parseCsvLine(l);
    const get = (k: string) => c[head.indexOf(k)] ?? "";
    return { obs_id: get("obs_id"), action: get("action"), label: get("label"), timestamp: get("timestamp") };
  });
}

/** Python's datetime.now(timezone.utc).isoformat(timespec="seconds"). */
export const utcStamp = () => new Date().toISOString().replace(/\.\d{3}Z$/, "+00:00");

export function appendFeedback(row: FeedbackRow) {
  fs.mkdirSync(path.dirname(FEEDBACK_CSV), { recursive: true });
  const needsHeader = !fs.existsSync(FEEDBACK_CSV) || fs.statSync(FEEDBACK_CSV).size === 0;
  let prefix = needsHeader ? `${COLUMNS.join(",")}\n` : "";
  if (!needsHeader) {
    // Keep the file line-terminated if something else wrote it last.
    const buf = fs.readFileSync(FEEDBACK_CSV);
    if (buf.length && buf[buf.length - 1] !== 0x0a) prefix = "\n";
  }
  fs.appendFileSync(FEEDBACK_CSV, `${prefix}${COLUMNS.map((k) => cell(row[k])).join(",")}\n`, "utf8");
}

/** Undo: removes the last row that matches exactly. Returns whether one was removed. */
export function removeFeedback(row: FeedbackRow): boolean {
  if (!fs.existsSync(FEEDBACK_CSV)) return false;
  const lines = fs.readFileSync(FEEDBACK_CSV, "utf8").split(/\r?\n/);
  const head = parseCsvLine(lines[0] ?? "");
  for (let i = lines.length - 1; i > 0; i--) {
    if (!lines[i].trim()) continue;
    const c = parseCsvLine(lines[i]);
    const get = (k: string) => c[head.indexOf(k)] ?? "";
    if (get("obs_id") === row.obs_id && get("action") === row.action && get("timestamp") === row.timestamp) {
      lines.splice(i, 1);
      const body = lines.filter((l, j) => j === 0 || l.trim()).join("\n");
      fs.writeFileSync(FEEDBACK_CSV, `${body}\n`, "utf8");
      return true;
    }
  }
  return false;
}
