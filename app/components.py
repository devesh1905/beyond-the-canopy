"""Ported React components for the Night Canopy dashboard.

The user's design prompts named six React components (Kokonut UI spending-ring,
metric-card, activity-terrain and promise-toast, plus CosmicSpectrum and a
Recharts hover-trace bar chart). This app is Streamlit, so each one is rebuilt
here in plain HTML, SVG, CSS and a little inline JS, in the observatory palette.

Interactive pieces mount through ``st.html(..., unsafe_allow_javascript=True)``,
which renders in the page itself (no iframe), so they inherit the fonts, never
clip and size to their content. Static pieces use ``st.markdown``.

Every animation stops under ``prefers-reduced-motion: reduce``.
"""

from __future__ import annotations

import hashlib
import html
import json
import math

import streamlit as st

from theme import (
    BUCKET_COLORS,
    CANOPY,
    CANOPY_HI,
    INK,
    INK_MUTED,
    LICHEN,
    NIGHT,
    RULE,
    _rgba,
)

_EASE = "cubic-bezier(0.23, 1, 0.32, 1)"


def _uid(*parts) -> str:
    raw = json.dumps(parts, default=str, sort_keys=True)
    return "btc" + hashlib.md5(raw.encode()).hexdigest()[:10]


def _mount(body: str) -> None:
    st.html(body, unsafe_allow_javascript=True)


# ── 1. Spending ring (Kokonut UI) ─────────────────────────────────────────────
def spending_ring(rows: list[dict], title: str = "Decision buckets", unit: str = "observations") -> None:
    """A ring you turn to read one slice at a time.

    rows: [{"name", "value", "color", "tip"}]. Drag or flick the ring, click a
    slice or a legend row, or use the arrow keys; the slice under the marker is
    read out in the middle. Port of Kokonut UI's spending-ring.
    """
    uid = _uid("ring", rows, title)
    data = json.dumps(
        [{"name": r["name"], "value": int(r["value"]), "color": r["color"], "tip": r.get("tip", "")} for r in rows]
    )
    legend = "".join(
        f'<li><button type="button" data-i="{i}" title="{html.escape(r.get("tip", ""), quote=True)}">'
        f'<span class="sw" style="background:{r["color"]}"></span>'
        f'<span class="nm">{html.escape(r["name"])}</span>'
        f'<span class="vl">{int(r["value"]):,}</span></button></li>'
        for i, r in enumerate(rows)
    )
    _mount(
        f"""
<div class="btc-ring" id="{uid}">
  <style>
  #{uid} {{ font-family: var(--btc-ui); color: {INK}; }}
  #{uid} .dial {{ position: relative; width: 100%; max-width: 248px; aspect-ratio: 1; margin: 0.4rem auto 0;
      touch-action: none; user-select: none; border-radius: 50%; cursor: grab; outline: none; }}
  #{uid} .dial.drag {{ cursor: grabbing; }}
  #{uid} .dial:focus-visible {{ box-shadow: 0 0 0 2px {NIGHT}, 0 0 0 4px {LICHEN}; }}
  #{uid} svg {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }}
  #{uid} path.seg {{ fill: none; transition: stroke-width 200ms {_EASE}, opacity 200ms {_EASE}; }}
  #{uid} .read {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
      justify-content: center; text-align: center; pointer-events: none; }}
  #{uid} .read .n {{ font-size: 0.82rem; color: {INK_MUTED}; display: flex; gap: 0.4rem; align-items: center; justify-content: center; }}
  #{uid} .read .v {{ font-family: var(--btc-display); font-weight: 600; font-variant-numeric: tabular-nums; letter-spacing: -0.02em; font-size: 2.1rem; line-height: 1.05; margin-top: 0.15rem;
      font-variant-numeric: tabular-nums; }}
  #{uid} .read .s {{ font-size: 0.8rem; color: {INK_MUTED}; margin-top: 0.15rem; font-variant-numeric: tabular-nums; }}
  #{uid} .read > div {{ transition: opacity 200ms ease-out, transform 200ms ease-out; }}
  #{uid} .read > div.swap {{ opacity: 0; transform: translateY(4px); }}
  #{uid} .sw {{ width: 9px; height: 9px; border-radius: 2px; flex: none; display: inline-block; }}
  #{uid} ul {{ list-style: none; margin: 1rem 0 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 0.25rem; }}
  #{uid} li {{ margin: 0; padding: 0; }}
  #{uid} li button {{ all: unset; box-sizing: border-box; display: flex; align-items: center; gap: 0.55rem; width: 100%;
      min-height: 44px; padding: 0 0.7rem; border-radius: 10px; font-size: 0.9rem; color: {INK_MUTED}; cursor: pointer;
      transition: background-color 150ms ease-out, color 150ms ease-out; }}
  #{uid} li button:hover {{ background: {CANOPY}; color: {INK}; }}
  #{uid} li button[aria-pressed="true"] {{ background: {CANOPY_HI}; color: {INK}; }}
  #{uid} li button:focus-visible {{ outline: 2px solid {LICHEN}; outline-offset: 1px; }}
  #{uid} .nm {{ flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  #{uid} .vl {{ font-variant-numeric: tabular-nums; color: {INK}; }}
  @media (prefers-reduced-motion: reduce) {{ #{uid} * {{ transition: none !important; }} }}
  </style>
  <div class="dial" role="slider" tabindex="0" aria-label="{html.escape(title)}. Use the arrow keys to turn the ring.">
    <div class="read"><div><p class="n" style="margin:0"><span class="sw"></span><span class="nl"></span></p>
      <p class="v" style="margin:0"></p><p class="s" style="margin:0"></p></div></div>
  </div>
  <ul>{legend}</ul>
<script>
(function() {{
  const root = document.getElementById("{uid}");
  if (!root || root.dataset.ready) return; root.dataset.ready = "1";
  const cats = {data}; const unit = {json.dumps(unit)};
  const SIZE = 240, C = 120, R = 90, STROKE = 22, GAP = 2.4, RATE = 11, DAMP = 0.78, PROJECT = 0.2, SLOP = 5;
  const total = cats.reduce((s, c) => s + c.value, 0);
  let at = 0;
  const spans = cats.map(c => {{ const sw = total ? c.value / total * 360 : 360 / cats.length;
    const s = {{from: at, to: at + sw, mid: at + sw / 2}}; at += sw; return s; }});
  const wrap = d => ((((d + 180) % 360) + 360) % 360) - 180;
  const polar = (deg) => {{ const r = deg * Math.PI / 180; return [C + R * Math.sin(r), C - R * Math.cos(r)]; }};
  const arc = (a, b) => {{ const [x0, y0] = polar(a), [x1, y1] = polar(b);
    return `M${{x0.toFixed(2)}} ${{y0.toFixed(2)}} A${{R}} ${{R}} 0 ${{b - a > 180 ? 1 : 0}} 1 ${{x1.toFixed(2)}} ${{y1.toFixed(2)}}`; }};
  const sliceAt = deg => {{ const a = ((deg % 360) + 360) % 360; const i = spans.findIndex(s => a >= s.from && a < s.to); return i < 0 ? 0 : i; }};
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dial = root.querySelector(".dial");
  const ns = "http://www.w3.org/2000/svg";
  // st.html sanitises inline SVG away, so the drawing is built here.
  const svgEl = document.createElementNS(ns, "svg"); svgEl.setAttribute("viewBox", "0 0 240 240"); svgEl.setAttribute("aria-hidden", "true");
  const ring = document.createElementNS(ns, "g"); svgEl.appendChild(ring);
  const marker = document.createElementNS(ns, "path"); marker.setAttribute("d", "M115 2 L125 2 L120 9 Z"); marker.setAttribute("fill", "{INK}");
  svgEl.appendChild(marker); dial.insertBefore(svgEl, dial.firstChild);
  const paths = spans.map((s, i) => {{ const p = document.createElementNS(ns, "path"); p.setAttribute("class", "seg");
    const sweep = s.to - s.from; const g = Math.min(GAP, sweep * 0.4);
    p.setAttribute("d", arc(s.from + g / 2, Math.max(s.from + g / 2 + 0.01, Math.min(s.to - g / 2, s.from + 359.9))));
    p.setAttribute("stroke", cats[i].color); ring.appendChild(p); return p; }});
  const readBox = root.querySelector(".read > div");
  const buttons = [...root.querySelectorAll("li button")];
  let selected = -1;
  function show(i) {{
    if (i === selected) return; selected = i; const c = cats[i];
    paths.forEach((p, j) => {{ p.setAttribute("stroke-width", j === i ? STROKE + 8 : STROKE); p.style.opacity = j === i ? 1 : 0.42; }});
    buttons.forEach((b, j) => b.setAttribute("aria-pressed", j === i ? "true" : "false"));
    const share = total ? Math.round(c.value / total * 100) : 0;
    const fill = () => {{ root.querySelector(".read .sw").style.background = c.color; root.querySelector(".nl").textContent = c.name;
      root.querySelector(".v").textContent = c.value.toLocaleString("en-US"); root.querySelector(".s").textContent = share + "% of " + unit; }};
    if (reduce) {{ fill(); }} else {{ readBox.classList.add("swap"); setTimeout(() => {{ fill(); readBox.classList.remove("swap"); }}, 90); }}
    dial.setAttribute("aria-valuenow", i + 1); dial.setAttribute("aria-valuetext", `${{c.name}}, ${{c.value}} ${{unit}}`);
  }}
  const sim = {{ a: -(spans[0] ? spans[0].mid : 0), v: 0, target: 0, raf: 0, last: 0, coast: false, drag: null }};
  sim.target = sim.a;
  const paint = () => ring.setAttribute("transform", `rotate(${{sim.a.toFixed(3)}} ${{C}} ${{C}})`);
  const track = () => show(sliceAt(-sim.a));
  function step(target, dt) {{ const n = Math.ceil(dt / (1 / 240)), h = dt / n;
    for (let k = 0; k < n; k++) {{ const acc = -RATE * RATE * (sim.a - target) - 2 * DAMP * RATE * sim.v; sim.v += acc * h; sim.a += sim.v * h; }}
    return Math.abs(sim.a - target) < 0.05 && Math.abs(sim.v) < 2; }}
  function tick(now) {{ sim.raf = 0; if (sim.drag) return;
    const dt = sim.last ? Math.min((now - sim.last) / 1000, 1 / 30) : 1 / 60; sim.last = now;
    const done = step(sim.target, dt); if (done) {{ sim.a = sim.target; sim.v = 0; }}
    paint(); if (sim.coast) track();
    if (done) {{ sim.last = 0; sim.coast = false; }} else sim.raf = requestAnimationFrame(tick); }}
  function turnTo(i, rest, coast) {{ rest = rest === undefined ? sim.a : rest;
    const goal = -spans[i].mid; sim.target = rest + wrap(goal - rest); sim.coast = !!coast; if (!coast) show(i);
    if (reduce) {{ sim.a = sim.target; sim.v = 0; sim.coast = false; paint(); track(); return; }}
    if (!sim.raf) {{ sim.last = 0; sim.raf = requestAnimationFrame(tick); }} }}
  const angleOf = e => {{ const r = dial.getBoundingClientRect(); return Math.atan2(e.clientX - r.left - r.width / 2, -(e.clientY - r.top - r.height / 2)) * 180 / Math.PI; }};
  dial.addEventListener("pointerdown", e => {{ if (sim.drag || (e.pointerType === "mouse" && e.button !== 0)) return;
    dial.setPointerCapture(e.pointerId); cancelAnimationFrame(sim.raf); sim.raf = 0; sim.v = 0;
    sim.drag = {{ id: e.pointerId, angle: angleOf(e), time: e.timeStamp, moved: 0, x: e.clientX, y: e.clientY }}; }});
  dial.addEventListener("pointermove", e => {{ const d = sim.drag; if (!d || d.id !== e.pointerId) return;
    d.moved = Math.max(d.moved, Math.hypot(e.clientX - d.x, e.clientY - d.y)); if (d.moved < SLOP) return;
    const a = angleOf(e), delta = wrap(a - d.angle), dt = Math.max((e.timeStamp - d.time) / 1000, 1 / 240);
    sim.a += delta; sim.v = sim.v * 0.6 + (delta / dt) * 0.4; d.angle = a; d.time = e.timeStamp;
    dial.classList.add("drag"); paint(); track(); }});
  function release(e) {{ const d = sim.drag; if (!d || d.id !== e.pointerId) return; sim.drag = null; dial.classList.remove("drag");
    if (d.moved < SLOP) {{ const r = dial.getBoundingClientRect();
      const dist = Math.hypot(e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2);
      if (dist > (R - STROKE) / SIZE * r.width) turnTo(sliceAt(angleOf(e) - sim.a)); return; }}
    if (e.timeStamp - d.time > 80) sim.v = 0; sim.v = Math.max(-1440, Math.min(1440, sim.v));
    const rest = sim.a + sim.v * PROJECT; turnTo(sliceAt(-rest), rest, true); }}
  ["pointerup", "pointercancel", "lostpointercapture"].forEach(t => dial.addEventListener(t, release));
  dial.addEventListener("keydown", e => {{ const st = {{ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}}; let n = null;
    if (e.key in st) n = (selected + st[e.key] + cats.length) % cats.length; else if (e.key === "Home") n = 0; else if (e.key === "End") n = cats.length - 1;
    if (n !== null) {{ e.preventDefault(); turnTo(n); }} }});
  buttons.forEach(b => b.addEventListener("click", () => turnTo(+b.dataset.i)));
  dial.setAttribute("aria-valuemin", 1); dial.setAttribute("aria-valuemax", cats.length);
  paint(); show(0);
}})();
</script>
</div>
"""
    )


# ── 2. Metric cards (Kokonut UI) ──────────────────────────────────────────────
def _rolling(value: str) -> str:
    """Each digit rolls on its own wheel to its place; separators sit still."""
    out = []
    for ch in value:
        if ch.isdigit():
            wheel = "".join(f"<span>{d}</span>" for d in range(10))
            out.append(f'<span class="rd" aria-hidden="true"><span class="rw" style="--d:{ch}">{wheel}</span></span>')
        else:
            out.append(f'<span aria-hidden="true">{html.escape(ch)}</span>')
    return "".join(out)


def _sparkline(values: list[float]) -> str:
    vals = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    w, h, pad = 200.0, 36.0, 3.0
    pts = [(i / (len(vals) - 1) * w, pad + (1 - (v - lo) / span) * (h - pad * 2)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"0,{h:.0f} {line} {w:.0f},{h:.0f}"
    gid = _uid("spark", values)
    return (
        f'<svg class="mc-spark" viewBox="0 0 {w:.0f} {h:.0f}" preserveAspectRatio="none" aria-hidden="true">'
        f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{LICHEN}" stop-opacity="0.16"/><stop offset="1" stop-color="{LICHEN}" stop-opacity="0"/>'
        f"</linearGradient></defs>"
        f'<polygon points="{area}" fill="url(#{gid})"/>'
        f'<polyline points="{line}" fill="none" stroke="{LICHEN}" stroke-width="1.5" vector-effect="non-scaling-stroke" '
        f'stroke-linejoin="round" stroke-linecap="round"/></svg>'
    )


def metric_cards(cards: list[dict]) -> None:
    """A row of readouts in one panel, split by hairlines.

    Each card: {"label", "value", "sub" (optional), "tip", "swatch" (optional
    bucket colour, for readouts that count one bucket), "spark" (optional list
    of numbers), "parts" (optional [(name, value, colour)] breakdown bar)}.
    Digits roll into place when a value first appears or changes.
    """
    cells = []
    for c in cards:
        tip = html.escape(c.get("tip", ""), quote=True)
        sw = c.get("swatch")
        sw_html = f'<span class="mc-sw" style="background:{sw}"></span>' if sw else ""
        sub = c.get("sub") or ""
        sub_html = f'<div class="mc-sub">{html.escape(sub)}</div>' if sub else ""
        spark = _sparkline(c["spark"]) if c.get("spark") else ""
        parts_html = ""
        if c.get("parts"):
            tot = sum(p[1] for p in c["parts"]) or 1
            segs = "".join(
                f'<span title="{html.escape(p[0], quote=True)}: {p[1]:,} ({p[1] / tot:.0%})" '
                f'style="flex-grow:{max(p[1], 0)};background:{p[2]}"></span>'
                for p in c["parts"]
                if p[1] > 0
            )
            parts_html = f'<div class="mc-parts">{segs}</div>'
        value = str(c["value"])
        cells.append(
            f'<div class="mc" title="{tip}">'
            f'<div class="mc-label">{sw_html}<span>{html.escape(c["label"])}</span></div>'
            f'<div class="mc-value" role="text" aria-label="{html.escape(value, quote=True)}">{_rolling(value)}</div>'
            f"{sub_html}{spark}{parts_html}</div>"
        )
    st.markdown(f'<div class="mc-row" style="--n:{len(cards)}">{"".join(cells)}</div>', unsafe_allow_html=True)


METRIC_CARD_CSS = f"""
.mc-row {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
    gap: 1px;
    background: {RULE};
    border: 1px solid {RULE};
    border-radius: 16px;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04), 0 4px 16px rgba(0, 0, 0, 0.05);
    margin: 0 0 1.9rem 0;
    overflow: hidden;
}}
.mc {{
    background: {CANOPY};
    padding: 1rem 1.25rem 1.05rem 1.25rem;
    min-width: 0;
    cursor: help;
    display: flex;
    flex-direction: column;
}}
.mc-label {{
    display: flex; align-items: center; gap: 0.45rem;
    font-size: 0.88rem; color: {INK_MUTED}; line-height: 1.3;
}}
.mc-sw {{ width: 9px; height: 9px; border-radius: 2px; flex: none; }}
.mc-value {{
    display: flex;
    font-family: var(--btc-display);
    font-size: clamp(1.6rem, 2.1vw, 2.1rem);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    line-height: 1.05;
    margin-top: 0.45rem;
    color: {INK};
    font-variant-numeric: tabular-nums lining-nums;
    white-space: nowrap;
}}
.mc-value .rd {{ position: relative; display: inline-block; height: 1.05em; overflow: hidden; }}
.mc-value .rd::before {{ content: "0"; visibility: hidden; }}
.mc-value .rw {{
    position: absolute; left: 0; right: 0; top: 0;
    display: flex; flex-direction: column;
    transform: translateY(calc(var(--d) * -10%));
    animation: mc-roll 900ms {_EASE} both;
}}
.mc-value .rw span {{ display: block; height: 1.05em; line-height: 1.05; text-align: center; }}
@keyframes mc-roll {{ from {{ transform: translateY(0); }} }}
.mc-sub {{ font-size: 0.84rem; color: {INK_MUTED}; margin-top: 0.4rem; line-height: 1.35; }}
.mc-spark {{ display: block; width: 100%; height: 30px; margin-top: auto; padding-top: 0.6rem; box-sizing: content-box; }}
.mc-parts {{ display: flex; gap: 2px; height: 6px; margin-top: 0.7rem; border-radius: 3px; overflow: hidden; }}
.mc-parts span {{ min-width: 3px; }}
@media (prefers-reduced-motion: reduce) {{ .mc-value .rw {{ animation: none; }} }}
"""


# ── 3. Activity terrain (Kokonut UI) ──────────────────────────────────────────
def activity_terrain(counts: list[int], end_date: str, title: str, unit: str = "detections") -> None:
    """Daily counts as a week-by-day board that tilts up into terrain.

    Port of Kokonut UI's activity-terrain: a canvas of columns, one per day,
    that rises in a wave on arrival, turns with a drag, reads a day on hover or
    with the arrow keys, and switches between a flat heatmap and terrain.
    """
    uid = _uid("terrain", counts, end_date, title)
    levels = ["#ebedf0", "#c6e9d6", "#7fcba5", "#2f9e6e", "#0a7d4f"]
    swatches = "".join(f'<span style="background:{c}"></span>' for c in levels)
    _mount(
        f"""
<div class="btc-terrain" id="{uid}">
  <style>
  #{uid} {{ font-family: var(--btc-ui); color: {INK}; background: {CANOPY}; border: 1px solid {RULE};
      border-radius: 16px; user-select: none; }}
  #{uid} .hd {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; padding: 1rem 1.2rem 0; }}
  #{uid} .t {{ margin: 0; font-family: var(--btc-display); font-size: 1.2rem; font-weight: 600; letter-spacing: -0.01em; line-height: 1.2; }}
  #{uid} .ro {{ margin: 0.2rem 0 0; font-size: 0.88rem; color: {INK_MUTED}; font-variant-numeric: tabular-nums; min-height: 1.3em; }}
  #{uid} .seg {{ display: flex; flex: none; padding: 3px; border-radius: 999px; background: {NIGHT}; border: 1px solid {RULE}; }}
  #{uid} .seg button {{ all: unset; box-sizing: border-box; min-height: 38px; min-width: 72px; padding: 0 0.9rem; text-align: center;
      border-radius: 999px; font-size: 0.86rem; color: {INK_MUTED}; cursor: pointer; transition: background-color 200ms ease-out, color 200ms ease-out; }}
  #{uid} .seg button[aria-pressed="true"] {{ background: {CANOPY_HI}; color: {INK}; }}
  #{uid} .seg button:focus-visible {{ outline: 2px solid {LICHEN}; outline-offset: 1px; }}
  #{uid} canvas {{ display: block; width: 100%; height: 300px; cursor: grab; touch-action: pan-y; outline: none; }}
  #{uid} canvas.drag {{ cursor: grabbing; }}
  #{uid} canvas:focus-visible {{ box-shadow: inset 0 0 0 2px {LICHEN}; }}
  #{uid} .lg {{ display: flex; justify-content: flex-end; align-items: center; gap: 4px; padding: 0 1.2rem 0.9rem;
      font-size: 0.8rem; color: {INK_MUTED}; }}
  #{uid} .lg i {{ font-style: normal; margin: 0 4px; }}
  #{uid} .lg span {{ width: 10px; height: 10px; border-radius: 3px; }}
  @media (prefers-reduced-motion: reduce) {{ #{uid} * {{ transition: none !important; }} }}
  </style>
  <div class="hd"><div style="min-width:0"><p class="t">{html.escape(title)}</p><p class="ro" aria-live="polite"></p></div>
    <div class="seg" role="group" aria-label="View"><button type="button" data-flat="1">Flat</button><button type="button" data-flat="0">Terrain</button></div></div>
  <div class="cvhost"></div>
  <div class="lg"><i>Fewer</i>{swatches}<i>More</i></div>
<script>
(function() {{
  const root = document.getElementById("{uid}");
  if (!root || root.dataset.ready) return; root.dataset.ready = "1";
  const data = {json.dumps([int(c) for c in counts])}; const endDate = {json.dumps(end_date)}; const unit = {json.dumps(unit)};
  const LEVELS = {json.dumps(levels)}; const ACCENT = "{INK}"; const TEXT = "{INK_MUTED}";
  const DAYS = 7, GAP = 0.18, MAX_H = 4.2, DEG = Math.PI / 180, PITCH_T = 56 * DEG, YAW_T = 18 * DEG, YAW_L = 38 * DEG, PITCH_L = 66 * DEG;
  const DRAG_YAW = 0.32 * DEG, DRAG_PITCH = 0.36 * DEG, HALF = 0.16, SPIN_IN = (YAW_T * Math.LN2) / HALF;
  const PK = 140, PD = 2 * Math.sqrt(PK), EK = 180, BK = 400, BD = 2 * Math.sqrt(BK) * 0.7, BUMP = 0.45, WAVE = 0.7, PAD = 26, EPS = 0.0005;
  const LABELS = ["Mon", "", "Wed", "", "Fri", "", ""];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const easeOutBack = t => {{ const c = 1.4, u = t - 1; return 1 + (c + 1) * u * u * u + c * u * u; }};
  const rubber = (v, a, b) => v < a ? a - 0.18 * (1 - Math.exp((v - a) / 0.18)) : v > b ? b + 0.18 * (1 - Math.exp((b - v) / 0.18)) : v;
  const hex = h => {{ const n = parseInt(h.replace("#", ""), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }};
  const shade = ([r, g, b], k) => `rgb(${{Math.round(r * (1 - k))}},${{Math.round(g * (1 - k))}},${{Math.round(b * (1 - k))}})`;
  const pal = LEVELS.map(hex), acc = hex(ACCENT);
  const [ey, em, ed] = endDate.split("-").map(Number); const end = Date.UTC(ey, em - 1, ed);
  const start = end - (data.length - 1) * 864e5; const offset = (new Date(start).getUTCDay() + 6) % 7;
  const max = Math.max(1, ...data);
  const cells = data.map((count, index) => {{ const slot = index + offset, norm = count / max;
    return {{ index, col: Math.floor(slot / DAYS), row: slot % DAYS, count, level: count === 0 ? 0 : Math.ceil(norm * 4),
      height: 0.06 + Math.pow(norm, 0.85) * MAX_H, date: new Date(start + index * 864e5) }}; }});
  const weeks = cells.length ? cells[cells.length - 1].col + 1 : 1;
  const total = data.reduce((s, n) => s + n, 0);
  const fmtDay = d => d.toLocaleDateString("en-US", {{ weekday: "short", month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }});
  const fmtMonth = d => d.toLocaleDateString("en-US", {{ month: "short", timeZone: "UTC" }});
  const canvas = document.createElement("canvas"); canvas.tabIndex = 0; canvas.setAttribute("role", "img");
  root.querySelector(".cvhost").appendChild(canvas); const ctx = canvas.getContext("2d"), ro = root.querySelector(".ro");
  const btns = [...root.querySelectorAll(".seg button")];
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const s = {{ yaw: 0, yawV: 0, pitch: 0, pitchV: 0, pitchT: PITCH_T, bumps: new Float64Array(cells.length), bumpV: new Float64Array(cells.length),
    hovered: -1, origin: {{ col: 0, row: 3 }}, w: 0, h: 0, dpr: 1, drag: null, raf: 0, last: 0, visible: false, started: false }};
  const idle = `${{total.toLocaleString("en-US")}} ${{unit}} over ${{weeks}} weeks`;
  canvas.setAttribute("aria-label", `${{idle}}. Use the arrow keys to read each day.`);
  function readout(c) {{ ro.textContent = c ? `${{c.count}} ${{unit}} on ${{fmtDay(c.date)}}` : idle; }}
  function setFlatUI(flat) {{ btns.forEach(b => b.setAttribute("aria-pressed", (b.dataset.flat === "1") === flat ? "true" : "false")); }}
  function project(p, x, y, z) {{ const c = Math.cos(p.yaw), sn = Math.sin(p.yaw); const xr = x * c - z * sn, zr = x * sn + z * c;
    return [p.cx + xr * p.scale, p.cy + (zr * Math.cos(p.pitch) - y * Math.sin(p.pitch)) * p.scale]; }}
  function faces(p, x0, z0, h) {{ const x1 = x0 + 1 - GAP, z1 = z0 + 1 - GAP; const P = (x, y, z) => project(p, x, y, z); const out = [];
    const sn = Math.sin(p.yaw), c = Math.cos(p.yaw);
    if (h > 0.02 && p.pitch > 0.01) {{
      out.push(c > 0 ? {{ pts: [P(x0, 0, z1), P(x1, 0, z1), P(x1, h, z1), P(x0, h, z1)], tone: 0.22 }} : {{ pts: [P(x0, 0, z0), P(x1, 0, z0), P(x1, h, z0), P(x0, h, z0)], tone: 0.22 }});
      if (sn > 0.001) out.push({{ pts: [P(x1, 0, z0), P(x1, 0, z1), P(x1, h, z1), P(x1, h, z0)], tone: 0.38 }});
      else if (sn < -0.001) out.push({{ pts: [P(x0, 0, z0), P(x0, 0, z1), P(x0, h, z1), P(x0, h, z0)], tone: 0.38 }});
    }}
    out.push({{ pts: [P(x0, h, z0), P(x1, h, z0), P(x1, h, z1), P(x0, h, z1)], tone: 0 }}); return out; }}
  function inside(pts, x, y) {{ let hit = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {{ const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) hit = !hit; }} return hit; }}
  function colH(c, lift) {{ const span = Math.hypot(weeks, DAYS) || 1; const d = Math.hypot(c.col - s.origin.col, c.row - s.origin.row) / span;
    const local = clamp(lift * (1 + WAVE) - d * WAVE, 0, 1); return c.height * easeOutBack(local) + s.bumps[c.index]; }}
  function pose() {{ const lift = clamp(s.pitch / PITCH_T, 0, 1.2); const probe = {{ yaw: s.yaw, pitch: s.pitch, scale: 1, cx: 0, cy: 0 }};
    let a = Infinity, b = -Infinity, c = Infinity, d = -Infinity;
    for (const [x, z] of [[0, 0], [weeks, 0], [0, DAYS], [weeks, DAYS]]) for (const y of [0, MAX_H * Math.min(lift, 1)]) {{
      const [px, py] = project(probe, x - weeks / 2, y, z - DAYS / 2); a = Math.min(a, px); b = Math.max(b, px); c = Math.min(c, py); d = Math.max(d, py); }}
    const scale = Math.min((s.w - PAD * 2) / (b - a), (s.h - PAD * 2) / (d - c));
    return {{ yaw: s.yaw, pitch: s.pitch, scale, cx: s.w / 2 - (a + b) / 2 * scale + 8, cy: s.h / 2 - (c + d) / 2 * scale + 4, lift }}; }}
  function ordered(p) {{ const sn = Math.sin(p.yaw), c = Math.cos(p.yaw); const depth = q => (q.col + 0.5 - weeks / 2) * sn + (q.row + 0.5 - DAYS / 2) * c;
    return [...cells].sort((x, y) => depth(x) - depth(y)); }}
  function labels(p) {{ const alpha = clamp(1 - p.lift * 1.6, 0, 1); if (!alpha) return; ctx.globalAlpha = alpha; ctx.fillStyle = TEXT;
    ctx.font = "11px -apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI Variable', system-ui, sans-serif"; ctx.textBaseline = "middle"; ctx.textAlign = "left"; let month = -1;
    for (const c of cells) {{ if (c.row !== 0 && c.index !== 0) continue; const m = c.date.getUTCMonth();
      if (m !== month && c.col < weeks - 1) {{ month = m; const [x, y] = project(p, c.col - weeks / 2, 0, -0.75 - DAYS / 2); ctx.fillText(fmtMonth(c.date), x, y); }} }}
    ctx.textAlign = "right"; for (let r = 0; r < DAYS; r++) if (LABELS[r]) {{ const [x, y] = project(p, -0.35 - weeks / 2, 0, r + 0.4 - DAYS / 2); ctx.fillText(LABELS[r], x, y); }}
    ctx.globalAlpha = 1; }}
  function draw() {{ if (!s.w) return; const p = pose(); ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0); ctx.clearRect(0, 0, s.w, s.h);
    labels(p); ctx.lineJoin = "round";
    for (const c of ordered(p)) {{ const h = colH(c, p.lift); const col = c.index === s.hovered ? acc : pal[c.level];
      for (const f of faces(p, c.col - weeks / 2, c.row - DAYS / 2, h)) {{ ctx.beginPath(); ctx.moveTo(f.pts[0][0], f.pts[0][1]);
        for (let i = 1; i < f.pts.length; i++) ctx.lineTo(f.pts[i][0], f.pts[i][1]); ctx.closePath();
        const fill = shade(col, f.tone); ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = fill; ctx.lineWidth = 0.6; ctx.stroke(); }} }} }}
  function hitTest(x, y) {{ const p = pose(), list = ordered(p); for (let i = list.length - 1; i >= 0; i--) {{ const c = list[i];
    for (const f of faces(p, c.col - weeks / 2, c.row - DAYS / 2, colH(c, p.lift))) if (inside(f.pts, x, y)) return c; }} return null; }}
  function springs(dt) {{ let e = 0;
    if (!s.drag) {{ s.yawV *= Math.pow(0.5, dt / HALF); let t = s.yaw; if (s.pitchT === 0) t = 0; else if (s.yaw > YAW_L) t = YAW_L; else if (s.yaw < -YAW_L) t = -YAW_L;
      if (t !== s.yaw) s.yawV += ((t - s.yaw) * EK - s.yawV * 2 * Math.sqrt(EK)) * dt; s.yaw += s.yawV * dt;
      e = Math.max(e, Math.abs(s.yawV), Math.abs(t - s.yaw));
      s.pitchV += ((s.pitchT - s.pitch) * PK - s.pitchV * PD) * dt; s.pitch += s.pitchV * dt; e = Math.max(e, Math.abs(s.pitchV), Math.abs(s.pitchT - s.pitch)); }}
    for (let i = 0; i < s.bumps.length; i++) {{ const t = i === s.hovered && s.pitch > 0.1 ? BUMP : 0;
      s.bumpV[i] += ((t - s.bumps[i]) * BK - s.bumpV[i] * BD) * dt; s.bumps[i] += s.bumpV[i] * dt; e = Math.max(e, Math.abs(s.bumpV[i]) * 0.1, Math.abs(t - s.bumps[i])); }}
    return e; }}
  function tick(now) {{ s.raf = 0; const dt = s.last ? Math.min((now - s.last) / 1000, 1 / 30) : 1 / 60; s.last = now;
    const e = springs(dt); draw(); if ((s.drag || e > EPS) && s.visible) s.raf = requestAnimationFrame(tick); else s.last = 0; }}
  function turnIn() {{ if (Math.abs(s.yaw) > 2 * DEG) return; if (reduce) s.yaw = YAW_T; else s.yawV = SPIN_IN; }}
  function wake() {{ if (reduce) {{ s.pitch = s.pitchT; s.yaw = s.pitchT === 0 ? 0 : clamp(s.yaw || YAW_T, -YAW_L, YAW_L); s.pitchV = 0; s.yawV = 0; s.bumps.fill(0); draw(); return; }}
    if (!s.raf && s.visible) s.raf = requestAnimationFrame(tick); }}
  new ResizeObserver(([en]) => {{ s.w = en.contentRect.width; s.h = en.contentRect.height; s.dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(s.w * s.dpr); canvas.height = Math.round(s.h * s.dpr); draw(); }}).observe(canvas);
  let onScreen = false;
  const update = () => {{ s.visible = onScreen && !document.hidden;
    if (s.visible) {{ if (!s.started) {{ s.started = true; if (s.pitchT > 0) turnIn(); }} wake(); }}
    else if (s.raf) {{ cancelAnimationFrame(s.raf); s.raf = 0; s.last = 0; }} }};
  new IntersectionObserver(([en]) => {{ onScreen = en.isIntersecting; update(); }}).observe(canvas);
  document.addEventListener("visibilitychange", update);
  function setView(flat, origin) {{ setFlatUI(flat); s.origin = origin || {{ col: flat ? weeks : 0, row: 3 }}; s.pitchT = flat ? 0 : PITCH_T; s.yawV = 0;
    if (!flat) turnIn(); wake(); }}
  btns.forEach(b => b.addEventListener("click", () => setView(b.dataset.flat === "1")));
  const local = e => {{ const r = canvas.getBoundingClientRect(); return {{ x: e.clientX - r.left, y: e.clientY - r.top }}; }};
  function hover(c) {{ const i = c ? c.index : -1; if (i !== s.hovered) {{ s.hovered = i; readout(c); if (reduce) draw(); else wake(); }} }}
  canvas.addEventListener("pointerdown", e => {{ if (e.pointerType === "mouse" && e.button !== 0) return; const {{ x, y }} = local(e);
    canvas.setPointerCapture(e.pointerId); const c = hitTest(x, y); if (c) s.origin = {{ col: c.col, row: c.row }};
    s.drag = {{ id: e.pointerId, x: e.clientX, y: e.clientY, yaw: s.yaw, pitch: s.pitch, moved: false, samples: [{{ t: e.timeStamp, x: e.clientX, y: e.clientY }}] }};
    s.yawV = 0; s.pitchV = 0; canvas.classList.add("drag"); hover(c); wake(); }});
  canvas.addEventListener("pointermove", e => {{ const d = s.drag;
    if (!d || d.id !== e.pointerId) {{ if (e.pointerType === "mouse") {{ const {{ x, y }} = local(e); hover(hitTest(x, y)); }} return; }}
    const dx = e.clientX - d.x, dy = e.clientY - d.y; if (!d.moved && Math.hypot(dx, dy) > 4) d.moved = true; if (!d.moved) return;
    s.yaw = rubber(d.yaw + dx * DRAG_YAW, -YAW_L, YAW_L); s.pitch = rubber(d.pitch + dy * DRAG_PITCH, 0, PITCH_L);
    d.samples.push({{ t: e.timeStamp, x: e.clientX, y: e.clientY }}); if (d.samples.length > 5) d.samples.shift(); if (reduce) draw(); else wake(); }});
  function up(e) {{ const d = s.drag; if (!d || d.id !== e.pointerId) return; s.drag = null; canvas.classList.remove("drag");
    if (!d.moved) {{ wake(); return; }} const f = d.samples[0], l = d.samples[d.samples.length - 1]; const dt = Math.max((l.t - f.t) / 1000, 0.016);
    const recent = e.timeStamp - l.t < 80; s.yawV = recent ? (l.x - f.x) / dt * DRAG_YAW : 0; s.pitchV = recent ? (l.y - f.y) / dt * DRAG_PITCH : 0;
    const flat = s.pitch + s.pitchV * 0.15 < PITCH_T / 2; setFlatUI(flat); s.pitchT = flat ? 0 : PITCH_T; wake(); }}
  ["pointerup", "pointercancel", "lostpointercapture"].forEach(t => canvas.addEventListener(t, up));
  canvas.addEventListener("pointerleave", e => {{ if (!s.drag && e.pointerType === "mouse") hover(null); }});
  canvas.addEventListener("blur", () => {{ if (!s.drag) hover(null); }});
  canvas.addEventListener("keydown", e => {{ const mv = {{ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }}[e.key]; if (!mv) return;
    e.preventDefault(); const cur = cells[s.hovered] || cells[cells.length - 1]; if (!cur) return;
    const nx = cells.find(c => c.col === cur.col + mv[0] && c.row === cur.row + mv[1]); hover(nx || cur); }});
  readout(null); setFlatUI(false);
}})();
</script>
</div>
"""
    )


# ── 4. Promise toast (Kokonut UI) ─────────────────────────────────────────────
def queue_toast(title: str, body: str = "") -> None:
    """Remember a toast to show after the next rerun (the click handler reruns)."""
    st.session_state["_btc_toast"] = {"title": title, "body": body}


def show_pending_toast() -> None:
    """Render a queued toast once: a ring that closes into a tick as the save
    lands, a title and a second line, and a life bar that runs out before it
    leaves. Port of Kokonut UI's promise-toast (resolved state)."""
    t = st.session_state.pop("_btc_toast", None)
    if not t:
        return
    body = f'<p class="tb">{html.escape(t["body"])}</p>' if t.get("body") else ""
    st.markdown(
        f"""<div class="btc-toast" role="status" aria-live="polite">
<svg class="ti" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="11" class="tr"/><circle cx="16" cy="16" r="11" class="tp"/><path d="M11 16.5 L14.6 20 L21 12.5" class="tk"/></svg>
<div class="tt"><p class="th">{html.escape(t["title"])}</p>{body}</div><span class="tl"></span></div>""",
        unsafe_allow_html=True,
    )


TOAST_CSS = f"""
.btc-toast {{
    position: fixed; right: 1.5rem; bottom: 1.5rem; z-index: 1000;
    display: flex; align-items: center; gap: 0.75rem;
    min-width: 280px; max-width: 380px; padding: 0.75rem 1.1rem 0.85rem 0.85rem;
    background: {CANOPY}; border: 1px solid {RULE}; border-radius: 16px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.12);
    overflow: hidden; pointer-events: none;
    animation: tst-in 300ms {_EASE} both, tst-out 240ms ease-in 4.6s forwards;
}}
.btc-toast .ti {{ width: 32px; height: 32px; flex: none; }}
.btc-toast .tr {{ fill: none; stroke: {_rgba(INK, 0.16)}; stroke-width: 2; }}
.btc-toast .tp {{ fill: none; stroke: {BUCKET_COLORS["known"]}; stroke-width: 2; stroke-linecap: round;
    stroke-dasharray: 69.1; stroke-dashoffset: 0; transform: rotate(-90deg); transform-origin: 16px 16px;
    animation: tst-ring 520ms {_EASE} both; }}
.btc-toast .tk {{ fill: none; stroke: {BUCKET_COLORS["known"]}; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round;
    stroke-dasharray: 16; stroke-dashoffset: 0; animation: tst-tick 260ms {_EASE} 420ms both; }}
.btc-toast .tt {{ min-width: 0; }}
.btc-toast .th {{ margin: 0; font-size: 0.95rem; font-weight: 500; color: {INK};
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.btc-toast .tb {{ margin: 0.1rem 0 0; font-size: 0.84rem; color: {INK_MUTED};
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.btc-toast .tl {{ position: absolute; left: 0; right: 0; bottom: 0; height: 2px; background: {INK};
    transform-origin: left; animation: tst-life 4.3s linear 300ms both; opacity: 0.7; }}
@keyframes tst-in {{ from {{ opacity: 0; transform: translateY(14px) scale(0.98); }} }}
@keyframes tst-out {{ to {{ opacity: 0; transform: translateX(24px); visibility: hidden; }} }}
@keyframes tst-ring {{ from {{ stroke-dashoffset: 69.1; }} }}
@keyframes tst-tick {{ from {{ stroke-dashoffset: 16; }} }}
@keyframes tst-life {{ to {{ transform: scaleX(0); }} }}
@media (prefers-reduced-motion: reduce) {{
    .btc-toast, .btc-toast .tp, .btc-toast .tk {{ animation: none; }}
    .btc-toast .tl {{ display: none; }}
}}
"""


# ── 5. Spectrum accent (CosmicSpectrum) ───────────────────────────────────────
def spectrum_svg() -> str:
    """CosmicSpectrum's stepped columns, recoloured from the night ground up to
    lichen, set static behind the right of the Home header. It rises once on
    arrival and does nothing else; reduced motion skips the rise."""
    stops = [
        (0.0, "#e5e5ea", 1), (0.45, "#d2e9dc", 1), (0.8, "#a8d8bf", 1), (1.0, "#a8d8bf", 0),
    ]
    grad = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    cols = [
        (0, 295, 174), (174, 184, 174), (348, 104, 174), (522, 54, 175), (697, 0, 173),
        (870, 54, 175), (1045, 104, 174), (1219, 184, 174), (1393, 294, 174),
    ]
    rects = "".join(
        f'<rect x="{x}" y="{y}" width="{w - 3}" height="{584 - y}" fill="url(#btcspec)"/>' for x, y, w in cols
    )
    return (
        '<svg class="btc-spectrum" viewBox="0 0 1567 584" preserveAspectRatio="none" aria-hidden="true">'
        f'<defs><linearGradient id="btcspec" x1="0" y1="584" x2="0" y2="0" gradientUnits="userSpaceOnUse">{grad}'
        f"</linearGradient></defs>{rects}</svg>"
    )


SPECTRUM_CSS = f"""
.btc-spectrum {{
    position: absolute; right: 0; bottom: 0; width: 44%; height: 100%;
    opacity: 0.55; pointer-events: none; z-index: 0;
    transform-origin: bottom;
    -webkit-mask-image: linear-gradient(90deg, transparent, #000 40%);
            mask-image: linear-gradient(90deg, transparent, #000 40%);
    animation: spec-rise 1200ms {_EASE} 150ms both;
}}
@keyframes spec-rise {{ from {{ transform: scaleY(0.05); opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ .btc-spectrum {{ animation: none; }} }}
"""


# ── 6. Hover-trace bar chart (Recharts prompt) ────────────────────────────────
def hover_bar_chart(
    items: list[tuple[str, float]],
    value_label: str,
    fmt: str = "pct",
    max_value: float | None = None,
    note: str = "",
) -> None:
    """Bars that dim to the one you point at, with a dashed trace line that
    springs to its value and a large readout above.

    items: [(label, value)]. fmt: "pct" (0..1 shown as %), "int" or "dec".
    The tallest bar is read until you hover. Arrow keys move along the bars.
    """
    if not items:
        return
    uid = _uid("bars", items, value_label, fmt)
    data = json.dumps([{"label": str(k), "value": float(v)} for k, v in items])
    note_html = f'<p class="nt">{html.escape(note)}</p>' if note else ""
    _mount(
        f"""
<div class="btc-bars" id="{uid}">
  <style>
  #{uid} {{ font-family: var(--btc-ui); color: {INK}; }}
  #{uid} .hd {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; margin-bottom: 0.6rem; }}
  #{uid} .k {{ margin: 0; font-size: 0.86rem; color: {INK_MUTED}; }}
  #{uid} .v {{ margin: 0.1rem 0 0; font-family: var(--btc-ui); font-weight: 600; font-variant-numeric: tabular-nums; font-size: 1.9rem; line-height: 1.1; letter-spacing: -0.02em;
      font-variant-numeric: tabular-nums; }}
  #{uid} .l {{ margin: 0; font-size: 0.92rem; color: {INK}; text-align: right; max-width: 55%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  #{uid} svg {{ display: block; width: 100%; height: 210px; overflow: visible; outline: none; touch-action: pan-y; }}
  #{uid} svg:focus-visible {{ box-shadow: 0 0 0 2px {LICHEN}; border-radius: 6px; }}
  #{uid} .bar {{ transition: fill-opacity 200ms ease-out; }}
  #{uid} .nt {{ margin: 0.5rem 0 0; font-size: 0.84rem; color: {INK_MUTED}; }}
  @media (prefers-reduced-motion: reduce) {{ #{uid} .bar {{ transition: none; }} }}
  </style>
  <div class="hd"><div><p class="k">{html.escape(value_label)}</p><p class="v"></p></div><p class="l"></p></div>
  <div class="svghost" data-label="{html.escape(value_label, quote=True)} bar chart. Use the arrow keys to read each bar."></div>
  {note_html}
<script>
(function() {{
  const root = document.getElementById("{uid}");
  if (!root || root.dataset.ready) return; root.dataset.ready = "1";
  const data = {data}; const fmt = {json.dumps(fmt)}; const fixedMax = {json.dumps(max_value)};
  const MARGIN = 40, BOTTOM = 26, TOP = 12, H = 210;
  const host = root.querySelector(".svghost"); const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("tabindex", "0"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", host.dataset.label); host.appendChild(svg);
  const vEl = root.querySelector(".v"), lEl = root.querySelector(".l");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const f = v => fmt === "pct" ? (v * 100).toFixed(1) + "%" : fmt === "int" ? Math.round(v).toLocaleString("en-US") : v.toFixed(2);
  const maxIdx = data.reduce((m, d, i) => d.value > data[m].value ? i : m, 0);
  const top = fixedMax != null ? fixedMax : (Math.max(...data.map(d => d.value)) * 1.1 || 1);
  let W = 0, active = null, shown = data[maxIdx].value, vel = 0, raf = 0, last = 0;
  const ns = "http://www.w3.org/2000/svg"; const el = (t, a) => {{ const e = document.createElementNS(ns, t); for (const k in a) e.setAttribute(k, a[k]); return e; }};
  const yOf = v => TOP + (1 - Math.max(0, v) / top) * (H - TOP - BOTTOM);
  let bars = [], line, pill, pillText, dot;
  function build() {{
    W = svg.clientWidth || 600; svg.setAttribute("viewBox", `0 0 ${{W}} ${{H}}`); svg.innerHTML = "";
    const band = (W - MARGIN) / data.length, bw = Math.min(48, band * 0.62);
    svg.appendChild(el("line", {{ x1: MARGIN, x2: W, y1: H - BOTTOM + 0.5, y2: H - BOTTOM + 0.5, stroke: "{_rgba(INK, 0.14)}" }}));
    bars = data.map((d, i) => {{ const x = MARGIN + i * band + (band - bw) / 2, y = yOf(d.value), h = Math.max(1, H - BOTTOM - y);
      const r = el("rect", {{ x, y, width: bw, height: h, rx: 3, fill: "{LICHEN}", class: "bar" }}); svg.appendChild(r);
      const maxCh = Math.max(3, Math.floor(band / 6.6)); const lab = d.label.length > maxCh ? d.label.slice(0, maxCh - 1) + "\\u2026" : d.label;
      const t = el("text", {{ x: MARGIN + i * band + band / 2, y: H - 8, "text-anchor": "middle", fill: "{INK_MUTED}", "font-size": 12 }});
      t.textContent = lab; svg.appendChild(t); return r; }});
    line = el("line", {{ x1: MARGIN, x2: W, stroke: "{INK}", "stroke-dasharray": "3 3", "stroke-opacity": 0.7 }});
    pill = el("rect", {{ x: 0, height: 18, rx: 4, fill: "{INK}" }}); pillText = el("text", {{ x: 6, fill: "{NIGHT}", "font-size": 11, "font-weight": 500,
      "font-family": "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI Variable', system-ui, sans-serif", "font-variant-numeric": "tabular-nums" }});
    dot = el("circle", {{ cx: W - 3, r: 3, fill: "{INK}" }});
    [line, pill, pillText, dot].forEach(n => svg.appendChild(n)); paint(); highlight(); }}
  function paint() {{ const y = yOf(shown); line.setAttribute("y1", y); line.setAttribute("y2", y); dot.setAttribute("cy", y);
    const sel = active == null ? maxIdx : active; pillText.textContent = f(data[sel].value);
    const w = pillText.textContent.length * 7.2 + 12; pill.setAttribute("width", w); pill.setAttribute("y", y - 9); pillText.setAttribute("y", y + 4); }}
  function highlight() {{ const sel = active == null ? maxIdx : active;
    bars.forEach((b, i) => {{ b.setAttribute("fill-opacity", i === sel ? 1 : 0.2); b.setAttribute("stroke", i === active ? "{INK}" : "none"); b.setAttribute("stroke-opacity", 0.35); }});
    vEl.textContent = f(data[sel].value); lEl.textContent = data[sel].label; lEl.title = data[sel].label; }}
  function tick(now) {{ raf = 0; const target = data[active == null ? maxIdx : active].value; const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60; last = now;
    const acc = -110 * (shown - target) - 20 * vel; vel += acc * dt; shown += vel * dt;
    if (Math.abs(shown - target) < top * 0.0005 && Math.abs(vel) < top * 0.001) {{ shown = target; vel = 0; last = 0; paint(); return; }}
    paint(); raf = requestAnimationFrame(tick); }}
  function select(i) {{ if (i === active) return; active = i; highlight();
    if (reduce) {{ shown = data[active == null ? maxIdx : active].value; paint(); return; }} if (!raf) {{ last = 0; raf = requestAnimationFrame(tick); }} }}
  svg.addEventListener("pointermove", e => {{ const r = svg.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width * W;
    if (x < MARGIN) return; select(Math.max(0, Math.min(data.length - 1, Math.floor((x - MARGIN) / ((W - MARGIN) / data.length))))); }});
  svg.addEventListener("pointerleave", () => select(null));
  svg.addEventListener("keydown", e => {{ const d = {{ ArrowRight: 1, ArrowLeft: -1 }}[e.key]; if (!d) return; e.preventDefault();
    const cur = active == null ? maxIdx : active; select((cur + d + data.length) % data.length); }});
  svg.addEventListener("blur", () => select(null));
  new ResizeObserver(() => {{ if (Math.abs((svg.clientWidth || 0) - W) > 1) build(); }}).observe(svg);
  build();
}})();
</script>
</div>
"""
    )


COMPONENT_CSS = METRIC_CARD_CSS + TOAST_CSS + SPECTRUM_CSS
