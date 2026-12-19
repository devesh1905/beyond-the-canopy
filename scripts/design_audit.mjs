#!/usr/bin/env node
// Re-runnable design audit for the Beyond the Canopy dashboard (playbook: D:\Downloads\design\audit.md).
// Usage: node scripts/design_audit.mjs [base=http://localhost:8504] [--axe path/to/axe.min.js] [--out docs/design-audit.json]
//        [--pages streamlit|web]  web = the Next.js app in web/ (e.g. base http://localhost:3007); default streamlit
// Needs puppeteer-core (global npm install is fine) and Chrome/Edge. On every page at 1440 and 390 px:
//   axe      WCAG 2.0-2.2 A/AA; serious + critical counted as fails
//   targets  visible controls at least 44 x 44 px (Apple HIG); 24 px is the WCAG 2.2 AA floor
//   fields   inputs/selects have an edge of at least 3:1 against the surface behind them
//   motion   nothing animates under prefers-reduced-motion
// Streamlit renders charts and custom components in iframes; axe runs per frame.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { execSync } from "node:child_process";
import { join } from "node:path";

const args = process.argv.slice(2);
const opt = (n, d) => (args.includes(n) ? args[args.indexOf(n) + 1] : d);
const base = (args.find((a) => /^https?:\/\//.test(a)) ?? "http://localhost:8504").replace(/\/$/, "");
const axePath = opt("--axe", process.env.AXE_PATH);
if (!axePath || !existsSync(axePath)) throw new Error("pass --axe <axe.min.js> (or AXE_PATH)");
const axeSource = readFileSync(axePath, "utf8");
const out = opt("--out", null);

const req = createRequire(join(execSync("npm root -g").toString().trim(), "x.js"));
const puppeteer = (await import("file:///" + req.resolve("puppeteer-core").replace(/\\/g, "/"))).default;
const chrome = [process.env.CHROME_PATH, "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe", "/usr/bin/google-chrome"].find((p) => p && existsSync(p));

const MODE = opt("--pages", "streamlit");
const PAGES = MODE === "web"
  ? ["", "species", "acoustic", "camera", "clusters", "trends", "investigate"]
  : ["", "Species_Results", "Acoustic_Signals", "Camera_Traps", "Unknown_Clusters", "Trends_and_Ecology", "Investigate_First"];
const WIDTHS = [1440, 390];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await puppeteer.launch({ executablePath: chrome, headless: "new", args: ["--no-sandbox"] });
const report = [];
for (const width of WIDTHS) {
  for (const p of PAGES) {
    const page = await browser.newPage();
    await page.setViewport({ width, height: width > 800 ? 900 : 844 });
    await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
    await page.goto(`${base}/${p}`, { waitUntil: "networkidle2", timeout: 90000 }).catch(() => {});
    // wait for Streamlit to finish running the script
    for (let i = 0; MODE === "streamlit" && i < 40; i++) {
      const busy = await page.evaluate(() => !!document.querySelector('[data-testid="stStatusWidget"]') ||
        !document.querySelector('[data-testid="stMain"], section.main'));
      if (!busy) break;
      await sleep(500);
    }
    await sleep(2500);

    // axe in the page and in same-origin frames
    const axe = { serious: 0, critical: 0, rules: {} };
    for (const f of page.frames()) {
      try {
        await f.evaluate(axeSource);
        const r = await f.evaluate(async () => (await window.axe.run(document, {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations
          .map((v) => ({ id: v.id, impact: v.impact, n: v.nodes.length, help: v.help,
            sample: v.nodes.slice(0, 2).map((n) => n.target.join(" ")) })));
        for (const v of r) {
          if (v.impact === "serious") axe.serious += v.n;
          if (v.impact === "critical") axe.critical += v.n;
          const k = `${v.id} (${v.impact})`;
          axe.rules[k] = axe.rules[k] || { n: 0, help: v.help, sample: v.sample };
          axe.rules[k].n += v.n;
        }
      } catch { /* cross-origin frame (map tiles etc.) */ }
    }

    const probe = await page.evaluate(() => {
      const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
        return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
      const rgb = (c) => (c.match(/[\d.]+/g) || []).map(Number);
      const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
      const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
      const bgOf = (e) => { for (let n = e.parentElement; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor);
        if (c.length >= 3 && (c[3] === undefined || c[3] > 0.5)) return c; } return rgb(getComputedStyle(document.body).backgroundColor); };
      const small = [], weak = [];
      const ctl = 'button, a[href], input, select, textarea, [role="button"], [role="tab"], [role="checkbox"], [role="radio"], [role="slider"], [role="option"], summary';
      for (const e of document.querySelectorAll(ctl)) {
        if (!vis(e)) continue;
        const r = e.getBoundingClientRect();
        // count a label/wrapper that hosts the control as its hit area
        const host = e.closest('label, [data-baseweb="select"], [data-baseweb="input"], [data-testid="stCheckbox"], [data-testid="stRadio"] label') || e;
        const h = host.getBoundingClientRect();
        const w = Math.max(r.width, h.width), hh = Math.max(r.height, h.height);
        if (w < 44 || hh < 44) small.push(`${e.tagName.toLowerCase()}${e.getAttribute("aria-label") ? `[${e.getAttribute("aria-label")}]` : ""} ${Math.round(w)}x${Math.round(hh)}${w < 24 || hh < 24 ? " (<24)" : ""}`);
      }
      for (const e of document.querySelectorAll('[data-baseweb="input"], [data-baseweb="select"] > div, textarea, input[type="text"], input[type="number"]')) {
        if (!vis(e)) continue;
        const s = getComputedStyle(e); const edge = rgb(s.borderTopColor || s.borderColor);
        const wpx = parseFloat(s.borderTopWidth) || 0; const back = bgOf(e);
        const fill = rgb(s.backgroundColor);
        const r1 = wpx > 0 && edge.length >= 3 ? ratio(edge, back) : 0;
        const r2 = fill.length >= 3 && (fill[3] === undefined || fill[3] > 0.5) ? ratio(fill, back) : 0;
        const best = Math.max(r1, r2);
        if (best < 3) weak.push(`${e.tagName.toLowerCase()}${e.getAttribute("data-baseweb") ? "." + e.getAttribute("data-baseweb") : ""} ${best.toFixed(2)}:1`);
      }
      const anim = document.getAnimations().filter((a) => a.playState === "running" &&
        (a.effect?.getTiming?.().iterations === Infinity || (a.effect?.getTiming?.().duration ?? 0) > 50)).length;
      return { small: [...new Set(small)], weak: [...new Set(weak)], anim };
    });
    const row = { page: p || "Home", width, axe_serious: axe.serious, axe_critical: axe.critical,
      axe_rules: axe.rules, targets_under_44: probe.small.length, targets_under_24: probe.small.filter((s) => s.includes("<24")).length,
      target_samples: probe.small.slice(0, 6), weak_fields: probe.weak, running_animations_reduced_motion: probe.anim };
    report.push(row);
    console.log(`${row.page.padEnd(18)} ${String(width).padStart(4)}px  axe serious/critical ${axe.serious}/${axe.critical}  ` +
      `targets<44 ${row.targets_under_44} (<24: ${row.targets_under_24})  weak fields ${probe.weak.length}  anim(reduced) ${probe.anim}`);
    await page.close();
  }
}
await browser.close();
if (out) writeFileSync(out, JSON.stringify(report, null, 1));
const tot = (k) => report.reduce((s, r) => s + (typeof r[k] === "number" ? r[k] : 0), 0);
console.log(`\nTOTAL axe serious ${tot("axe_serious")} critical ${tot("axe_critical")} | targets<44 ${tot("targets_under_44")} (<24 ${tot("targets_under_24")}) | weak fields ${report.reduce((s, r) => s + r.weak_fields.length, 0)} | anim under reduced motion ${tot("running_animations_reduced_motion")}`);
const rules = {};
for (const r of report) for (const [k, v] of Object.entries(r.axe_rules)) { rules[k] = rules[k] || { n: 0, help: v.help }; rules[k].n += v.n; }
for (const [k, v] of Object.entries(rules).sort((a, b) => b[1].n - a[1].n)) console.log(`  ${k}: ${v.n}  ${v.help}`);
