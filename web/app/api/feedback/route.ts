import { NextResponse } from "next/server";
import { appendFeedback, readFeedback, removeFeedback, utcStamp } from "@/lib/feedback";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const ACTIONS = new Set(["confirm_species", "mark_as_new", "mark_as_noise"]);

export async function GET() {
  try {
    return NextResponse.json({ rows: readFeedback() });
  } catch (e) {
    return NextResponse.json({ error: `Could not read outputs/feedback.csv: ${(e as Error).message}` }, { status: 500 });
  }
}

function clean(v: unknown, max = 300) {
  return typeof v === "string" ? v.replace(/[\r\n]+/g, " ").trim().slice(0, max) : "";
}

export async function POST(req: Request) {
  let body: Record<string, unknown>;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Body must be JSON" }, { status: 400 });
  }
  const obs_id = clean(body.obs_id);
  const action = clean(body.action, 40);
  const label = clean(body.label);
  if (!obs_id) return NextResponse.json({ error: "obs_id is required" }, { status: 400 });
  if (!ACTIONS.has(action)) return NextResponse.json({ error: `Unknown action ${action}` }, { status: 400 });
  const row = { obs_id, action, label, timestamp: utcStamp() };
  try {
    appendFeedback(row);
  } catch (e) {
    return NextResponse.json({ error: `Could not write outputs/feedback.csv: ${(e as Error).message}` }, { status: 500 });
  }
  return NextResponse.json({ row });
}

export async function DELETE(req: Request) {
  let body: Record<string, unknown>;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Body must be JSON" }, { status: 400 });
  }
  const row = { obs_id: clean(body.obs_id), action: clean(body.action, 40), label: clean(body.label), timestamp: clean(body.timestamp, 40) };
  try {
    const removed = removeFeedback(row);
    if (!removed) return NextResponse.json({ error: "That row is no longer in outputs/feedback.csv" }, { status: 404 });
  } catch (e) {
    return NextResponse.json({ error: `Could not update outputs/feedback.csv: ${(e as Error).message}` }, { status: 500 });
  }
  return NextResponse.json({ removed: true });
}
