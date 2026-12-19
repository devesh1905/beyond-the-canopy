/* Beyond the Canopy: coded mock screens. Plain JS, no build step, no fetch.
   Renders the shared sidebar, the wireframe toggle, the inline SVG charts and
   the light interactivity of each screen. Data comes from mock-data.js. */
(function () {
  "use strict";

  var D = window.MOCK;
  var NS = "http://www.w3.org/2000/svg";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var PAGES = [
    { file: "index.html", id: "index", icon: "layout-grid", label: "All screens" },
    { file: "home.html", id: "home", icon: "house", label: "Home", purpose: "The station at a glance: counts, decision buckets, a map of the Nilgiris sites and the evaluation scores." },
    { file: "species-results.html", id: "species", icon: "table", label: "Species results", purpose: "Every observation in one filterable table. Pick a row to read its specimen tag." },
    { file: "acoustic-signals.html", id: "acoustic", icon: "audio-waveform", label: "Acoustic signals", purpose: "Bird and frog audio: noise rejection, the before and after stress test, and a spectrogram gallery." },
    { file: "camera-traps.html", id: "camera", icon: "camera", label: "Camera traps", purpose: "Camera-trap frames with detection boxes, grouped into bursts, with blank frames set aside." },
    { file: "unknown-clusters.html", id: "clusters", icon: "chart-scatter", label: "Unknown clusters", purpose: "Unfamiliar calls grouped on a 2-D map, so a scientist reviews a group instead of 50 clips." },
    { file: "trends-ecology.html", id: "trends", icon: "trending-up", label: "Trends and ecology", purpose: "Detections over time, species by site, and confident detections that are unusual for the place." },
    { file: "investigate-first.html", id: "investigate", icon: "list-checks", label: "Investigate first", purpose: "A ranked review queue. Confirm the species, mark it new, or mark it noise." },
    { file: "analyst.html", id: "analyst", icon: "message-square-text", label: "Canopy Analyst", purpose: "Base model against the adapted Canopy Analyst: how well each explains a decision in plain words." }
  ];

  /* Icons: Lucide (ISC licence), fetched as SVG from the Iconify API, the source Better Icons searches. Inlined so file:// works. */
  var ICONS = {
    "audio-waveform": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M2 13a2 2 0 0 0 2-2V7a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0V4a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0v-4a2 2 0 0 1 2-2\"/>",
    "camera": "<path d=\"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z\"/><circle cx=\"12\" cy=\"13\" r=\"3\"/>",
    "chart-scatter": "<circle cx=\"7.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"18.5\" cy=\"5.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"11.5\" cy=\"11.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"7.5\" cy=\"16.5\" r=\".5\" fill=\"currentColor\"/><circle cx=\"17.5\" cy=\"14.5\" r=\".5\" fill=\"currentColor\"/><path d=\"M3 3v16a2 2 0 0 0 2 2h16\"/>",
    "check": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M20 6L9 17l-5-5\"/>",
    "circle-plus": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M8 12h8m-4-4v8\"/>",
    "frame": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M22 6H2m20 12H2M6 2v20M18 2v20\"/>",
    "house": "<path d=\"M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8\"/><path d=\"M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z\"/>",
    "layers": "<path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"/><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"/><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"/>",
    "layout-grid": "<rect width=\"7\" height=\"7\" x=\"3\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"14\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"3\" y=\"14\" rx=\"1\"/>",
    "list-checks": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M13 5h8m-8 7h8m-8 7h8M3 17l2 2l4-4M3 7l2 2l4-4\"/>",
    "menu": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M4 5h16M4 12h16M4 19h16\"/>",
    "message-square-text": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2zM7 11h10M7 15h6M7 7h8\"/>",
    "mic": "<path d=\"M12 19v3m7-12v2a7 7 0 0 1-14 0v-2\"/><rect width=\"6\" height=\"13\" x=\"9\" y=\"2\" rx=\"3\"/>",
    "table": "<path d=\"M12 3v18\"/><rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M3 9h18M3 15h18\"/>",
    "trending-up": "<path d=\"M16 7h6v6\"/><path d=\"m22 7l-8.5 8.5l-5-5L2 17\"/>",
    "triangle-alert": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"m21.73 18l-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3M12 9v4m0 4h.01\"/>",
    "volume-x": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M11 4.702a.7.7 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.7.7 0 0 0 11 19.298zm5.5 9.798l5-5m-5 0l5 5\"/>",
    "x": "<path fill=\"none\" stroke=\"currentColor\" stroke-linecap=\"round\" stroke-linejoin=\"round\" stroke-width=\"2\" d=\"M18 6L6 18M6 6l12 12\"/>"
    };
  function icon(name, cls) {
    return '<svg class="ico' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">' + (ICONS[name] || "") + "</svg>";
  }

  var BUCKETS = ["known", "uncertain", "possibly_new", "noise"];
  var BLABEL = { known: "Known", uncertain: "Uncertain", possibly_new: "Possibly new", noise: "Noise" };
  var BVAR = { known: "var(--known)", uncertain: "var(--uncertain)", possibly_new: "var(--new)", noise: "var(--noise)" };
  var SITES = {};
  D.sites.forEach(function (s) { SITES[s.id] = s; });
  var OBS = {};
  D.observations.forEach(function (o) { OBS[o.obs_id] = o; });

  /* ---------- small helpers ---------- */
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function pct(v, d) { return (v * 100).toFixed(d || 0) + "%"; }
  function dec(v, d) { return Number(v).toFixed(d == null ? 2 : d); }
  function num(v) { return Number(v).toLocaleString("en-IN"); }
  function hash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed) {
    var a = typeof seed === "string" ? hash(seed) : seed >>> 0;
    return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; var t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function gauss(r) { var u = r() || 1e-9, v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  function badge(b) { return '<span class="badge b-' + b + '"><i aria-hidden="true"></i>' + BLABEL[b] + "</span>"; }
  function fmtTime(ts) { if (!ts) return "No time"; var d = new Date(ts); return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }) + ", " + ts.slice(11, 16); }
  function svgEl(tag, attrs) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  function responsive(el, render) {
    var last = 0;
    function go() { var w = Math.round(el.clientWidth); if (w && w !== last) { last = w; render(w); } }
    go();
    if (window.ResizeObserver) new ResizeObserver(go).observe(el); else window.addEventListener("resize", go);
  }
  var MOD_ICON = { audio: "mic", image: "camera", fused: "layers" };
  function modality(o) { return '<span class="mod">' + icon(MOD_ICON[o.modality] || "layers") + "<span>" + esc(o.modality) + "</span></span>"; }
  function displayName(o) { return o.pred_common || (o.bucket === "noise" ? (o.noise_kind || "Noise") : "Unknown"); }
  function coords(o) {
    var s = SITES[o.site_id]; if (!s) return "No coordinates";
    return o.sensitive ? s.lat.toFixed(1) + ", " + s.lon.toFixed(1) + " (rounded, sensitive species)" : s.lat.toFixed(3) + ", " + s.lon.toFixed(3);
  }

  /* ---------- shell: sidebar, wireframe toggle, toasts ---------- */
  function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage can be blocked on file:// */ } }
  var params = new URLSearchParams(location.search);
  var wire = params.has("wire") ? params.get("wire") !== "0" : safeGet("btc-wire") === "1";

  function navHref(file) { return file + (wire ? "?wire" : ""); }

  function initShell() {
    var page = document.body.getAttribute("data-page");
    var side = $("#side");
    if (!side) return;
    var items = PAGES.map(function (p) {
      return '<li><a href="' + navHref(p.file) + '" data-file="' + p.file + '"' + (p.id === page ? ' aria-current="page"' : "") + '>' + icon(p.icon) + "<span>" + p.label + "</span>" + "</a></li>";
    }).join("");
    side.innerHTML =
      '<a class="brand" href="' + navHref("home.html") + '" data-file="home.html">' + brandMark() + "<b>Beyond the Canopy</b></a>" +
      '<button class="btn menu-btn" type="button" aria-expanded="false" aria-controls="side-nav">' + icon("menu") + '<span>Menu</span></button>' +
      '<nav aria-label="Screens" id="side-nav"><ul class="nav">' + items + "</ul></nav>" +
      '<div class="side-foot">' +
      '<span class="status"><i aria-hidden="true"></i>' + esc(D.note) + "</span>" +
      '<button class="btn" type="button" id="wire-toggle" aria-pressed="' + wire + '">' + icon("frame") + "<span>" + (wire ? "Show hi-fi mock" : "Show wireframe") + "</span></button>" +
      "</div>";
    $(".menu-btn", side).addEventListener("click", function () {
      var open = side.classList.toggle("open");
      this.setAttribute("aria-expanded", open);
      this.innerHTML = icon(open ? "x" : "menu") + "<span>" + (open ? "Close" : "Menu") + "</span>";
    });
    $("#wire-toggle").addEventListener("click", function () { setWire(!wire); });
  }
  function setWire(on) {
    wire = on;
    document.body.classList.toggle("wire", on);
    safeSet("btc-wire", on ? "1" : "0");
    try {
      var url = new URL(location.href);
      url.search = on ? "?wire" : "";
      history.replaceState(null, "", url.href);
    } catch (e) { /* some browsers refuse replaceState on file:// */ }
    $$("[data-file]").forEach(function (a) { a.setAttribute("href", navHref(a.getAttribute("data-file"))); });
    var b = $("#wire-toggle");
    if (b) { b.setAttribute("aria-pressed", on); b.innerHTML = icon("frame") + "<span>" + (on ? "Show hi-fi mock" : "Show wireframe") + "</span>"; }
  }
  function brandMark() {
    return '<svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4">' +
      '<path d="M2 22 Q8 10 15 16 T28 12" opacity=".5"/><path d="M2 26 Q9 16 15 20 T28 18"/>' +
      '<path d="M8 8v6M11 6v10M14 9v4M17 5v12M20 8v6M23 10v2" stroke="var(--accent)"/></svg>';
  }

  function toast(msg, undo) {
    var box = $("#toasts");
    if (!box) return;
    var t = document.createElement("div");
    t.className = "toast";
    t.innerHTML = "<span>" + esc(msg) + "</span>";
    var timer;
    if (undo) {
      var b = document.createElement("button");
      b.className = "btn"; b.type = "button"; b.textContent = "Undo";
      b.addEventListener("click", function () { clearTimeout(timer); undo(); t.remove(); });
      t.appendChild(b);
    }
    box.appendChild(t);
    timer = setTimeout(function () { t.remove(); }, 5000);
  }

  /* ---------- decorative SVG: waveform, contours, signature ---------- */
  function waveformSVG(seed, bars, h) {
    bars = bars || 160; h = h || 28;
    var r = rng(seed), out = "", w = 1000 / bars;
    for (var i = 0; i < bars; i++) {
      var env = Math.pow(Math.sin(Math.PI * i / bars), 0.6);
      var burst = 0.35 + 0.65 * Math.abs(Math.sin(i * 0.21 + r() * 0.6));
      var a = Math.max(0.06, env * burst * (0.45 + 0.55 * r()));
      var bh = a * h;
      out += '<rect x="' + (i * w).toFixed(1) + '" y="' + ((h - bh) / 2).toFixed(1) + '" width="' + (w * 0.5).toFixed(1) + '" height="' + bh.toFixed(1) + '"/>';
    }
    return '<svg class="wave deco" viewBox="0 0 1000 ' + h + '" preserveAspectRatio="none" aria-hidden="true" fill="currentColor">' + out + "</svg>";
  }
  function contourSVG(seed) {
    var r = rng(seed), paths = "";
    for (var k = 1; k <= 8; k++) {
      var R = 18 + k * 17, pts = [], ph = r() * 6;
      for (var i = 0; i <= 64; i++) {
        var t = i / 64 * Math.PI * 2;
        var rr = R * (1 + 0.12 * Math.sin(3 * t + ph) + 0.07 * Math.sin(5 * t + k));
        pts.push((280 + rr * 1.9 * Math.cos(t)).toFixed(1) + "," + (90 + rr * 0.62 * Math.sin(t)).toFixed(1));
      }
      paths += '<polyline points="' + pts.join(" ") + '"/>';
    }
    return '<svg class="hills deco" viewBox="0 0 560 150" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1">' + paths + "</svg>";
  }
  function ridgeY(x, k, W) {
    return 60 + k * 22 + 18 * Math.sin(x / W * Math.PI * (2 + k * 0.7) + k * 1.3) + 10 * Math.sin(x / W * Math.PI * 7 + k);
  }
  function signatureArt(seed) {
    var W = 1200, H = 170, r = rng(seed), s = "";
    for (var k = 0; k < 4; k++) {
      var d = "";
      for (var x = 0; x <= W; x += 10) d += (x ? "L" : "M") + x + " " + ridgeY(x, k, W).toFixed(1);
      s += '<path class="ridge' + (k === 3 ? " front" : "") + '" d="' + d + '" stroke-width="' + (k === 3 ? 1.6 : 1) + '"/>';
    }
    // a waveform standing on the front ridge: the station listening to the hills
    for (var x2 = 6; x2 < W; x2 += 8) {
      var env = Math.pow(Math.sin(Math.PI * x2 / W), 1.4);
      var h = Math.max(1.5, env * (8 + 46 * r() * Math.abs(Math.sin(x2 * 0.013))));
      var y = ridgeY(x2, 3, W);
      s += '<rect class="bar" x="' + x2 + '" y="' + (y - h - 3).toFixed(1) + '" width="2.4" height="' + h.toFixed(1) + '" opacity="' + (0.25 + 0.6 * env).toFixed(2) + '"/>';
    }
    return '<svg class="sig-art deco" viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="xMidYMax slice" aria-hidden="true">' + s + "</svg>" +
      '<div class="wire-ph" aria-hidden="true">Signature art: contour hills with a waveform</div>';
  }
  function decorateHeads() {
    $$("[data-wave]").forEach(function (el) { el.outerHTML = waveformSVG(el.getAttribute("data-wave")); });
    $$("[data-hills]").forEach(function (el) { el.outerHTML = contourSVG(el.getAttribute("data-hills")); });
    $$("[data-signature]").forEach(function (el) { el.outerHTML = signatureArt(el.getAttribute("data-signature")); });
  }

  /* ---------- spectrograms and camera frames ---------- */
  function spectro(kinds, seed, opt) {
    opt = opt || {};
    if (typeof kinds === "string") kinds = [kinds];
    var C = 60, R = 24, cw = 4, ch = 4, r = rng(seed), g = [];
    for (var y = 0; y < R; y++) { g.push([]); for (var x = 0; x < C; x++) g[y].push(0.03 * r()); }
    function put(x, y, v) { x = Math.round(x); y = Math.round(y); if (x >= 0 && x < C && y >= 0 && y < R) g[y][x] = Math.max(g[y][x], Math.min(1, v)); }
    kinds.forEach(function (k) {
      var x, y, i;
      if (k === "whistle") {
        for (var n = 0; n < 4; n++) { var x0 = 4 + n * 14 + r() * 3, y0 = 5 + r() * 2; for (i = 0; i < 9; i++) { put(x0 + i, y0 + i * 0.7, 0.95 - i * 0.04); put(x0 + i, y0 + i * 0.7 + 1, 0.4); } }
      } else if (k === "clicks") {
        for (x = 3; x < C; x += 3) { if (r() < 0.2) continue; for (y = 8; y < 13; y++) put(x, y, 0.55 + 0.4 * r()); }
      } else if (k === "chorus") {
        for (i = 0; i < 9; i++) { x = r() * C; y = 3 + r() * 14; var len = 4 + r() * 6, sl = (r() - 0.5) * 1.4; for (var j = 0; j < len; j++) put(x + j, y + j * sl, 0.5 + 0.45 * r()); }
      } else if (k === "rain") {
        for (y = 0; y < R; y++) for (x = 0; x < C; x++) if (r() < 0.38) put(x, y, 0.15 + 0.5 * r() * (0.4 + y / R));
      } else if (k === "saw") {
        for (x = 0; x < C; x++) { [14, 17, 19, 21].forEach(function (yy, ii) { put(x, yy, 0.85 - ii * 0.12 + 0.1 * r()); }); if (r() < 0.5) put(x, 10 + r() * 4, 0.3 * r()); }
      } else if (k === "hum") {
        for (x = 0; x < C; x++) { put(x, R - 2, 0.9); put(x, R - 4, 0.6); put(x, R - 6, 0.35); }
      } else if (k === "buzz") {
        for (x = 0; x < C; x++) for (y = 2; y < 8; y++) if (r() < 0.75) put(x, y, 0.35 + 0.45 * r());
      }
    });
    var cells = "";
    for (var yy = 0; yy < R; yy++) for (var xx = 0; xx < C; xx++) {
      var v = g[yy][xx]; if (v < 0.06) continue;
      cells += '<rect x="' + xx * cw + '" y="' + yy * ch + '" width="' + cw + '" height="' + ch + '" fill-opacity="' + v.toFixed(2) + '"/>';
    }
    return '<svg viewBox="0 0 ' + C * cw + " " + R * ch + '" role="img" aria-label="' + esc(opt.label || "Spectrogram") + '" preserveAspectRatio="none">' +
      '<rect width="100%" height="100%" fill="var(--well)"/><g fill="var(--spec)">' + cells + "</g></svg>";
  }
  function cameraFrame(o, showBox) {
    var r = rng(o.obs_id), W = 320, H = 200;
    var hr = o.timestamp ? +o.timestamp.slice(11, 13) : 12;
    var night = hr < 6 || hr >= 18;
    var s = '<rect width="' + W + '" height="' + H + '" fill="var(--well-2)"/>';
    s += '<path d="M0 ' + (120 + r() * 20).toFixed(0) + " Q 110 " + (100 + r() * 30).toFixed(0) + " 200 " + (125 + r() * 10).toFixed(0) + ' T 320 118 V200 H0Z" fill="var(--well)" opacity=".95"/>';
    for (var i = 0; i < 5; i++) s += '<rect x="' + (r() * W).toFixed(0) + '" y="0" width="' + (4 + r() * 10).toFixed(0) + '" height="' + (110 + r() * 40).toFixed(0) + '" fill="var(--well-3)" opacity=".6"/>';
    var hasAnimal = o.bucket !== "noise";
    if (hasAnimal) {
      var cx = 90 + r() * 120, cy = 118 + r() * 20, bw = 50 + r() * 50, bh = bw * 0.55;
      s += '<g fill="var(--well-muted)" opacity=".8"><ellipse cx="' + cx + '" cy="' + cy + '" rx="' + bw / 2 + '" ry="' + bh / 2 + '"/>' +
        '<circle cx="' + (cx + bw / 2 + 6) + '" cy="' + (cy - bh / 3) + '" r="' + bh / 3 + '"/>' +
        '<rect x="' + (cx - bw / 3) + '" y="' + cy + '" width="4" height="' + bh * 0.8 + '"/><rect x="' + (cx + bw / 4) + '" y="' + cy + '" width="4" height="' + bh * 0.8 + '"/></g>';
      if (showBox) {
        var bx = cx - bw / 2 - 6, by = cy - bh / 2 - bh / 3 - 6, bW = bw + bh / 1.5 + 18, bH = bh + bh / 3 + bh * 0.8 + 6;
        var lab = displayName(o) + " " + pct(o.confidence);
        var lw = lab.length * 6.4 + 10;
        var lx = Math.min(bx, W - lw - 2);
        s += '<rect x="' + bx.toFixed(0) + '" y="' + by.toFixed(0) + '" width="' + bW.toFixed(0) + '" height="' + bH.toFixed(0) + '" fill="none" stroke="' + BVAR[o.bucket] + '" stroke-width="2"/>';
        s += '<rect x="' + lx.toFixed(0) + '" y="' + (by - 18).toFixed(0) + '" width="' + lw.toFixed(0) + '" height="18" fill="' + BVAR[o.bucket] + '"/>';
        s += '<text x="' + (lx + 5).toFixed(0) + '" y="' + (by - 5).toFixed(0) + '" font-size="11" font-weight="500" style="font-family:var(--f-ui)" fill="var(--box-ink)">' + esc(lab) + "</text>";
      }
    }
    var stamp = (o.site_id || "") + "  " + (o.timestamp || "").replace("T", " ") + (night ? "  IR" : "");
    s += '<rect y="' + (H - 20) + '" width="' + W + '" height="20" fill="var(--well-3)" opacity=".88"/>';
    s += '<text x="8" y="' + (H - 6) + '" font-size="11" style="font-family:var(--f-mono)" fill="var(--well-ink)">' + esc(stamp) + "</text>";
    return '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Mock camera-trap frame: ' + esc(hasAnimal ? displayName(o) : "no animal") + '">' + s + "</svg>";
  }

  /* ---------- tiles, sparkline ---------- */
  function sparkline(values) {
    var max = Math.max.apply(null, values), min = Math.min.apply(null, values);
    var pts = values.map(function (v, i) { return (i / (values.length - 1) * 100).toFixed(1) + "," + (28 - (v - min) / (max - min || 1) * 26).toFixed(1); }).join(" ");
    return '<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><polyline points="' + pts + '" fill="none" stroke="currentColor" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>';
  }
  function tiles(el, items) {
    el.innerHTML = items.map(function (t) {
      var parts = t.parts ? '<div class="parts" aria-hidden="true">' + t.parts.map(function (p) { return '<span style="flex:' + p[1] + ";background:" + BVAR[p[0]] + '"></span>'; }).join("") + "</div>" : "";
      return '<div class="tile"><div class="k">' + esc(t.k) + '</div><div class="v">' + esc(t.v) + "</div>" + (t.s ? '<div class="s">' + esc(t.s) + "</div>" : "") + (t.spark ? sparkline(t.spark) : "") + parts + "</div>";
    }).join("");
  }

  /* ---------- donut ---------- */
  function donut(el, counts) {
    var total = BUCKETS.reduce(function (a, b) { return a + counts[b]; }, 0);
    var C = 2 * Math.PI * 62, off = 0, segs = "";
    BUCKETS.forEach(function (b) {
      var len = counts[b] / total * C;
      segs += '<circle data-b="' + b + '" cx="80" cy="80" r="62" fill="none" stroke="' + BVAR[b] + '" stroke-width="22" stroke-dasharray="' + Math.max(0, len - 3).toFixed(1) + " " + (C - len + 3).toFixed(1) + '" stroke-dashoffset="' + (-off).toFixed(1) + '" transform="rotate(-90 80 80)"/>';
      off += len;
    });
    el.innerHTML =
      '<div class="donut-wrap"><svg viewBox="0 0 160 160" width="170" height="170" role="img" aria-label="Decision buckets: ' + BUCKETS.map(function (b) { return BLABEL[b] + " " + num(counts[b]); }).join(", ") + '">' + segs +
      '<text x="80" y="80" text-anchor="middle" font-size="24" font-weight="600" fill="var(--text)" style="font-family:var(--f-display);letter-spacing:-0.02em" class="dv">' + num(total) + '</text><text x="80" y="99" text-anchor="middle" font-size="12" fill="var(--muted)" class="dl">observations</text></svg>' +
      "<ul>" + BUCKETS.map(function (b) {
        return '<li><button type="button" data-b="' + b + '"><i style="background:' + BVAR[b] + '"></i><span>' + BLABEL[b] + '</span><span class="n">' + num(counts[b]) + '</span><span class="p">' + pct(counts[b] / total) + "</span></button></li>";
      }).join("") + "</ul></div>";
    var dv = $(".dv", el), dl = $(".dl", el);
    function show(b) {
      $$("circle[data-b]", el).forEach(function (c) { c.setAttribute("stroke-opacity", !b || c.getAttribute("data-b") === b ? 1 : 0.25); });
      $$("button[data-b]", el).forEach(function (x) { x.classList.toggle("on", x.getAttribute("data-b") === b); });
      dv.textContent = b ? num(counts[b]) : num(total);
      dl.textContent = b ? BLABEL[b].toLowerCase() : "observations";
    }
    $$("[data-b]", el).forEach(function (n) {
      ["pointerenter", "focus", "click"].forEach(function (ev) { n.addEventListener(ev, function () { show(n.getAttribute("data-b")); }); });
    });
    el.addEventListener("pointerleave", function () { show(null); });
  }

  /* ---------- hover-trace bar chart (vertical, horizontal when narrow) ---------- */
  function barChart(el, cfg) {
    var fmt = cfg.fmt || function (v) { return dec(v); };
    var max = cfg.max || 1;
    var read = document.createElement("div");
    read.className = "chart-read";
    read.innerHTML = '<span class="l"></span><span class="v"></span>';
    var holder = document.createElement("div");
    el.appendChild(read); el.appendChild(holder);
    if (cfg.series.length > 1) {
      var lg = document.createElement("div"); lg.className = "legend";
      lg.innerHTML = cfg.series.map(function (s) { return '<span><i style="background:' + s.color + '"></i>' + esc(s.name) + "</span>"; }).join("");
      el.appendChild(lg);
    }
    if (cfg.note) { var n = document.createElement("p"); n.className = "hint"; n.textContent = cfg.note; el.appendChild(n); }
    var last = cfg.series.length - 1, def = { c: 0, s: last };
    cfg.series[last].values.forEach(function (v, i) { if (v > cfg.series[last].values[def.c]) def.c = i; });

    responsive(holder, function (w) {
      var horiz = w < 520, nC = cfg.categories.length, nS = cfg.series.length;
      var H, svg, bars = [], trace, traceLab, scale;
      if (!horiz) {
        H = cfg.height || 240;
        var pl = 44, pr = 10, pt = 12, pb = 40, pw = w - pl - pr, ph = H - pt - pb;
        scale = function (v) { return pt + ph * (1 - v / max); };
        svg = svgEl("svg", { class: "chart", width: w, height: H, viewBox: "0 0 " + w + " " + H, role: "group", "aria-label": cfg.title || "Bar chart" });
        [0, max / 2, max].forEach(function (t) {
          svg.appendChild(svgEl("line", { class: "axis", x1: pl, x2: w - pr, y1: scale(t), y2: scale(t) }));
          var tx = svgEl("text", { x: pl - 8, y: scale(t) + 4, "text-anchor": "end" }); tx.textContent = fmt(t); svg.appendChild(tx);
        });
        var gw = pw / nC, bw = Math.min(34, gw * 0.72 / nS);
        cfg.categories.forEach(function (c, ci) {
          var gx = pl + gw * ci + (gw - bw * nS - (nS - 1) * 3) / 2;
          cfg.series.forEach(function (s, si) {
            var v = s.values[ci], x = gx + si * (bw + 3);
            var rect = svgEl("rect", { x: x, y: scale(v), width: bw, height: Math.max(1, scale(0) - scale(v)), rx: 3, fill: s.color });
            var hit = svgEl("rect", { class: "hit", x: x - 2, y: pt, width: bw + 4, height: ph, tabindex: 0, role: "img", "aria-label": c + (nS > 1 ? ", " + s.name : "") + ": " + fmt(v) });
            svg.appendChild(rect); svg.appendChild(hit);
            bars.push({ c: ci, s: si, rect: rect, hit: hit });
          });
          var lab = svgEl("text", { x: pl + gw * ci + gw / 2, y: H - pb + 18, "text-anchor": "middle" });
          var words = c.split(" ");
          if (gw < 100 && words.length > 1) {
            var mid = Math.ceil(words.length / 2);
            [words.slice(0, mid).join(" "), words.slice(mid).join(" ")].forEach(function (line, li) {
              var ts = svgEl("tspan", { x: pl + gw * ci + gw / 2, dy: li ? 14 : 0 }); ts.textContent = line; lab.appendChild(ts);
            });
          } else lab.textContent = c;
          svg.appendChild(lab);
        });
        trace = svgEl("g", {});
        trace.appendChild(svgEl("line", { class: "trace", x1: pl, x2: w - pr, y1: 0, y2: 0 }));
        trace.appendChild(svgEl("rect", { x: 2, y: -10, width: 40, height: 20, rx: 6, fill: "var(--text)" }));
        traceLab = svgEl("text", { x: 22, y: 4, "text-anchor": "middle", style: "fill:var(--panel);font-family:var(--f-ui);font-size:11px;font-weight:600" });
        trace.appendChild(traceLab);
        svg.appendChild(trace);
      } else {
        var rowH = nS > 1 ? 36 : 28, lw = Math.min(130, w * 0.38);
        H = nC * rowH + 24;
        var pw2 = w - lw - 8;
        scale = function (v) { return lw + pw2 * v / max; };
        svg = svgEl("svg", { class: "chart", width: w, height: H, viewBox: "0 0 " + w + " " + H, role: "group", "aria-label": cfg.title || "Bar chart" });
        cfg.categories.forEach(function (c, ci) {
          var y0 = ci * rowH + 4;
          var lab = svgEl("text", { x: 0, y: y0 + rowH / 2 + 2 }); lab.textContent = c; svg.appendChild(lab);
          var bh = (rowH - 8) / nS;
          cfg.series.forEach(function (s, si) {
            var v = s.values[ci], y = y0 + 2 + si * bh;
            var rect = svgEl("rect", { x: lw + 4, y: y, width: Math.max(1, scale(v) - lw - 4), height: bh - 2, rx: 2, fill: s.color });
            var hit = svgEl("rect", { class: "hit", x: lw, y: y - 1, width: pw2, height: bh, tabindex: 0, role: "img", "aria-label": c + (nS > 1 ? ", " + s.name : "") + ": " + fmt(v) });
            svg.appendChild(rect); svg.appendChild(hit);
            bars.push({ c: ci, s: si, rect: rect, hit: hit });
          });
        });
        svg.appendChild(svgEl("line", { class: "axis", x1: lw + 4, x2: lw + 4, y1: 0, y2: H - 20 }));
        trace = svgEl("g", {});
        trace.appendChild(svgEl("line", { class: "trace", x1: 0, x2: 0, y1: 0, y2: H - 20 }));
        traceLab = svgEl("text", { x: 0, y: H - 4, "text-anchor": "middle", style: "fill:var(--text);font-family:var(--f-ui);font-size:11px;font-weight:600" });
        trace.appendChild(traceLab);
        svg.appendChild(trace);
      }
      trace.style.transition = reduceMotion ? "none" : "transform .28s cubic-bezier(.2,.8,.2,1)";
      function select(sel) {
        bars.forEach(function (b) { b.rect.setAttribute("fill-opacity", b.c === sel.c && b.s === sel.s ? 1 : 0.35); });
        var v = cfg.series[sel.s].values[sel.c];
        trace.setAttribute("transform", horiz ? "translate(" + Math.min(scale(v), w - 18).toFixed(1) + ",0)" : "translate(0," + scale(v).toFixed(1) + ")");
        traceLab.textContent = fmt(v);
        read.querySelector(".v").textContent = fmt(v);
        read.querySelector(".l").textContent = cfg.categories[sel.c] + (cfg.series.length > 1 ? ", " + cfg.series[sel.s].name : "");
      }
      bars.forEach(function (b) {
        b.hit.addEventListener("pointerenter", function () { select(b); });
        b.hit.addEventListener("focus", function () { select(b); });
      });
      svg.addEventListener("pointerleave", function () { select(def); });
      holder.innerHTML = ""; holder.appendChild(svg);
      select(def);
    });
  }

  /* ---------- line chart with crosshair ---------- */
  function lineChart(el, cfg) {
    var read = document.createElement("div"); read.className = "chart-read";
    read.innerHTML = '<span class="l day"></span><span class="l vals"></span>';
    var holder = document.createElement("div");
    el.appendChild(read); el.appendChild(holder);
    var lg = document.createElement("div"); lg.className = "legend";
    lg.innerHTML = cfg.series.map(function (s) { return '<span><svg width="22" height="10" aria-hidden="true"><line x1="0" x2="22" y1="5" y2="5" stroke="' + (s.dash ? "var(--text)" : "var(--accent)") + '" stroke-width="2" stroke-dasharray="' + (s.dash || "") + '"/></svg>' + esc(s.name) + "</span>"; }).join("");
    el.appendChild(lg);
    var n = cfg.x.length;
    var max = Math.max.apply(null, cfg.series.map(function (s) { return Math.max.apply(null, s.values); })) * 1.1;
    responsive(holder, function (w) {
      var H = 250, pl = 36, pr = w < 520 ? 12 : 96, pt = 10, pb = 28, pw = w - pl - pr, ph = H - pt - pb;
      var X = function (i) { return pl + pw * i / (n - 1); }, Y = function (v) { return pt + ph * (1 - v / max); };
      var svg = svgEl("svg", { class: "chart", width: w, height: H, viewBox: "0 0 " + w + " " + H, tabindex: 0, role: "img", "aria-label": cfg.title + ". Use the left and right arrow keys to read each day." });
      [0, Math.round(max / 2), Math.round(max)].forEach(function (t) {
        svg.appendChild(svgEl("line", { class: "axis", x1: pl, x2: pl + pw, y1: Y(t), y2: Y(t) }));
        var tx = svgEl("text", { x: pl - 6, y: Y(t) + 4, "text-anchor": "end" }); tx.textContent = t; svg.appendChild(tx);
      });
      [0, Math.floor(n / 2), n - 1].forEach(function (i) {
        var tx = svgEl("text", { x: X(i), y: H - 8, "text-anchor": i === 0 ? "start" : i === n - 1 ? "end" : "middle" }); tx.textContent = cfg.xfmt(cfg.x[i]); svg.appendChild(tx);
      });
      var dots = [];
      cfg.series.forEach(function (s, si) {
        var d = s.values.map(function (v, i) { return (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); }).join("");
        svg.appendChild(svgEl("path", { d: d, fill: "none", stroke: si === 0 ? "var(--accent)" : "var(--text)", "stroke-width": 1.8, "stroke-dasharray": s.dash || "" }));
        if (pr > 20) { var tl = svgEl("text", { x: X(n - 1) + 8, y: Y(s.values[n - 1]) + 4 }); tl.textContent = s.name; svg.appendChild(tl); }
        dots.push(svgEl("circle", { r: 4, fill: "var(--panel)", stroke: si === 0 ? "var(--accent)" : "var(--text)", "stroke-width": 2 }));
      });
      var cross = svgEl("line", { class: "trace", y1: pt, y2: pt + ph });
      svg.appendChild(cross); dots.forEach(function (d) { svg.appendChild(d); });
      var idx = n - 1;
      function at(i) {
        idx = Math.max(0, Math.min(n - 1, i));
        cross.setAttribute("x1", X(idx)); cross.setAttribute("x2", X(idx));
        cfg.series.forEach(function (s, si) { dots[si].setAttribute("cx", X(idx)); dots[si].setAttribute("cy", Y(s.values[idx])); });
        read.querySelector(".day").textContent = cfg.xfmt(cfg.x[idx], true);
        read.querySelector(".vals").textContent = cfg.series.map(function (s) { return s.name + " " + s.values[idx]; }).join(", ");
      }
      svg.addEventListener("pointermove", function (e) { var b = svg.getBoundingClientRect(); at(Math.round((e.clientX - b.left - pl) / pw * (n - 1))); });
      svg.addEventListener("keydown", function (e) { if (e.key === "ArrowLeft") { at(idx - 1); e.preventDefault(); } if (e.key === "ArrowRight") { at(idx + 1); e.preventDefault(); } });
      holder.innerHTML = ""; holder.appendChild(svg); at(idx);
    });
  }

  /* ---------- heatmap ---------- */
  function heatmap(el, cfg) {
    var read = document.createElement("div"); read.className = "chart-read"; read.innerHTML = '<span class="l">Hover or focus a cell</span><span class="v"></span>';
    var holder = document.createElement("div");
    el.appendChild(read); el.appendChild(holder);
    var max = 0; cfg.values.forEach(function (r) { r.forEach(function (v) { max = Math.max(max, v); }); });
    responsive(holder, function (w) {
      var lw = Math.min(170, w * 0.42), top = 24, nR = cfg.rows.length, nC = cfg.cols.length;
      var cw = (w - lw) / nC, ch = 28, H = top + nR * ch;
      var svg = svgEl("svg", { class: "chart", width: w, height: H, viewBox: "0 0 " + w + " " + H, role: "group", "aria-label": cfg.title });
      cfg.cols.forEach(function (c, ci) { var t = svgEl("text", { x: lw + cw * ci + cw / 2, y: 14, "text-anchor": "middle" }); t.textContent = c; svg.appendChild(t); });
      cfg.rows.forEach(function (rname, ri) {
        var t = svgEl("text", { x: 0, y: top + ri * ch + 18 }); t.textContent = rname.length > 20 && w < 520 ? rname.slice(0, 18) + "…" : rname; svg.appendChild(t);
        cfg.cols.forEach(function (c, ci) {
          var v = cfg.values[ri][ci];
          var cell = svgEl("rect", { x: lw + cw * ci + 1, y: top + ri * ch + 1, width: cw - 2, height: ch - 2, rx: 2, fill: "var(--heat)", "fill-opacity": (0.06 + 0.94 * v / max).toFixed(2), tabindex: 0, role: "img", "aria-label": rname + " at " + cfg.colNames[ci] + ": " + v + " detections", class: "hit-cell" });
          function show() {
            read.querySelector(".l").textContent = rname + " at " + cfg.colNames[ci];
            read.querySelector(".v").textContent = v;
            $$(".hit-cell", svg).forEach(function (x) { x.setAttribute("stroke", "none"); });
            cell.setAttribute("stroke", "var(--text)");
          }
          cell.addEventListener("pointerenter", show); cell.addEventListener("focus", show);
          svg.appendChild(cell);
        });
      });
      holder.innerHTML = ""; holder.appendChild(svg);
    });
  }

  /* ---------- scatter (embedding map) ---------- */
  var CL_SHAPE = { 1: "circle", 2: "triangle", 3: "square", 4: "diamond" };
  function shapePath(kind, x, y, s) {
    if (kind === "triangle") return "M" + x + " " + (y - s) + "L" + (x + s) + " " + (y + s * 0.8) + "L" + (x - s) + " " + (y + s * 0.8) + "Z";
    if (kind === "square") return "M" + (x - s * 0.8) + " " + (y - s * 0.8) + "h" + s * 1.6 + "v" + s * 1.6 + "h" + -s * 1.6 + "Z";
    if (kind === "diamond") return "M" + x + " " + (y - s) + "L" + (x + s) + " " + y + "L" + x + " " + (y + s) + "L" + (x - s) + " " + y + "Z";
    return "M" + (x - s) + " " + y + "a" + s + " " + s + " 0 1 0 " + 2 * s + " 0a" + s + " " + s + " 0 1 0 " + -2 * s + " 0";
  }
  function umapPoints() {
    var r = rng("umap"), pts = [];
    function blob(cx, cy, sd, n, bucket, cl) { for (var i = 0; i < n; i++) pts.push({ x: cx + gauss(r) * sd, y: cy + gauss(r) * sd, b: bucket, c: cl }); }
    blob(0.3, 0.38, 0.07, 110, "known", -1); blob(0.58, 0.45, 0.06, 90, "known", -1); blob(0.62, 0.6, 0.05, 40, "uncertain", -1);
    blob(0.42, 0.52, 0.07, 35, "uncertain", -1); blob(0.9, 0.86, 0.035, 40, "noise", -1);
    D.clusters.forEach(function (c) { blob(c.umap_x, c.umap_y, 0.025, Math.min(c.n, 24), "possibly_new", c.cluster_id); });
    blob(0.5, 0.85, 0.1, 25, "possibly_new", -1);
    return pts;
  }
  function scatter(el, cfg) {
    var pts = umapPoints(), holder = document.createElement("div"), mode = cfg.mode || "bucket", lastW = 0;
    el.appendChild(holder);
    function draw(w) {
      var H = Math.max(260, Math.min(420, w * 0.72)), p = 16;
      var X = function (v) { return p + (w - 2 * p) * Math.max(0, Math.min(1, v)); }, Y = function (v) { return p + 20 + (H - 2 * p - 20) * (1 - Math.max(0, Math.min(1, v))); };
      var s = "";
      pts.forEach(function (q) {
        if (mode === "bucket") s += '<circle cx="' + X(q.x).toFixed(1) + '" cy="' + Y(q.y).toFixed(1) + '" r="3.2" fill="' + BVAR[q.b] + '" fill-opacity=".85"/>';
        else if (q.c > 0) s += '<path d="' + shapePath(CL_SHAPE[q.c], X(q.x), Y(q.y), 4.6) + '" fill="var(--text)" fill-opacity="' + (cfg.selected === q.c ? 1 : 0.45) + '"/>';
        else s += '<circle cx="' + X(q.x).toFixed(1) + '" cy="' + Y(q.y).toFixed(1) + '" r="2" fill="var(--faint)" fill-opacity=".5"/>';
      });
      D.clusters.forEach(function (c) {
        var on = cfg.selected === c.cluster_id;
        s += '<g class="cl-hit" data-c="' + c.cluster_id + '" style="cursor:pointer"><circle cx="' + X(c.umap_x) + '" cy="' + Y(c.umap_y) + '" r="' + (on ? 34 : 28) + '" fill="transparent" stroke="var(--text)" stroke-opacity="' + (on ? 0.9 : 0.3) + '" stroke-dasharray="' + (on ? "" : "3 4") + '"/>' +
          '<text x="' + X(c.umap_x) + '" y="' + (Y(c.umap_y) - (on ? 40 : 34)) + '" text-anchor="middle" style="fill:var(--text);font-size:12px">Cluster ' + c.cluster_id + "</text></g>";
      });
      holder.innerHTML = '<svg class="chart" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + " " + H + '" role="img" aria-label="Embedding map of ' + pts.length + ' mock observations. Possibly-new calls form 4 clusters. Pick a cluster in the inspector to read it.">' +
        '<rect width="100%" height="100%" fill="var(--panel-2)" rx="8"/>' + s + "</svg>";
      $$(".cl-hit", holder).forEach(function (g) { g.addEventListener("click", function () { if (cfg.onPick) cfg.onPick(+g.getAttribute("data-c")); }); });
    }
    responsive(holder, function (w) { lastW = w; draw(w); });
    return {
      setMode: function (m) { mode = m; draw(lastW); },
      select: function (c) { cfg.selected = c; if (lastW) draw(lastW); }
    };
  }

  /* ---------- Nilgiris schematic map ---------- */
  function nilgirisMap(el, obs) {
    var outline = [[76.40, 11.20], [76.50, 11.12], [76.68, 11.17], [76.88, 11.25], [76.93, 11.38], [76.85, 11.50], [76.70, 11.55], [76.55, 11.52], [76.45, 11.42], [76.38, 11.30]];
    var read = document.createElement("div"); read.className = "chart-read";
    read.innerHTML = '<span class="l">5 stations, hover or focus one</span><span class="v"></span>';
    var holder = document.createElement("div");
    var leg = document.createElement("div"); leg.className = "legend";
    leg.innerHTML = BUCKETS.map(function (b) { return '<span><i style="background:' + BVAR[b] + '"></i>' + BLABEL[b] + "</span>"; }).join("");
    var note = document.createElement("p"); note.className = "map-note";
    note.textContent = "Schematic map, not to scale. Tiger, leopard, dhole and Nilgiri tahr points are rounded to 0.1 degrees.";
    el.appendChild(read); el.appendChild(holder); el.appendChild(leg); el.appendChild(note);
    responsive(holder, function (w) {
      var H = Math.max(240, Math.min(360, w * 0.62));
      var P = function (lon, lat) { return [((lon - 76.33) / 0.68 * (w - 20) + 10), ((11.68 - lat) / 0.62 * (H - 20) + 10)]; };
      var s = '<polygon points="' + outline.map(function (p) { return P(p[0], p[1]).join(","); }).join(" ") + '" fill="var(--panel-2)" stroke="var(--edge)" stroke-opacity=".6"/>';
      var dd = P(76.73, 11.40);
      for (var k = 1; k <= 5; k++) s += '<ellipse class="deco" cx="' + dd[0] + '" cy="' + dd[1] + '" rx="' + k * w * 0.045 + '" ry="' + k * H * 0.05 + '" fill="none" stroke="var(--contour)"/>';
      var r = rng("map");
      obs.forEach(function (o) {
        var st = SITES[o.site_id]; if (!st) return;
        var j = o.sensitive ? 0 : 0.035;
        var q = P(st.lon + (r() - 0.5) * j * 2, st.lat + (r() - 0.5) * j * 2);
        s += '<circle cx="' + q[0].toFixed(1) + '" cy="' + q[1].toFixed(1) + '" r="3.5" fill="' + BVAR[o.bucket] + '" fill-opacity=".9"/>';
      });
      D.sites.forEach(function (st) {
        var q = P(st.lon, st.lat), n = obs.filter(function (o) { return o.site_id === st.id; }).length;
        var label = st.name.split(",")[0], anchorEnd = q[0] > w - 120;
        s += '<g class="site" tabindex="0" role="img" aria-label="' + esc(st.name) + ", " + st.elev + " m, " + n + ' mock observations" data-s="' + st.id + '" style="cursor:pointer">' +
          '<circle cx="' + q[0] + '" cy="' + q[1] + '" r="22" fill="transparent"/><circle cx="' + q[0] + '" cy="' + q[1] + '" r="7" fill="none" stroke="var(--text)" stroke-width="1.5"/>' +
          '<text x="' + (anchorEnd ? q[0] - 11 : q[0] + 11) + '" y="' + (q[1] - 9) + '" text-anchor="' + (anchorEnd ? "end" : "start") + '" style="fill:var(--text);font-size:12px">' + esc(label) + "</text></g>";
      });
      holder.innerHTML = '<svg class="chart" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + " " + H + '" role="group" aria-label="Map of the five stations in the Nilgiris">' + s + "</svg>";
      $$(".site", holder).forEach(function (g) {
        function show() {
          var st = SITES[g.getAttribute("data-s")];
          var n = obs.filter(function (o) { return o.site_id === st.id; }).length;
          read.querySelector(".l").textContent = st.name + ", " + num(st.elev) + " m";
          read.querySelector(".v").textContent = n + " obs";
        }
        g.addEventListener("pointerenter", show); g.addEventListener("focus", show);
      });
    });
  }

  /* ---------- specimen tag ---------- */
  function specimenTag(o) {
    if (!o) return '<article class="tag" data-wire="Specimen tag"><p class="empty">Pick an observation to read its tag.</p></article>';
    var st = SITES[o.site_id] || {};
    var chips = badge(o.bucket);
    if (o.conflict) chips += ' <span class="chip alert">' + icon("triangle-alert") + 'Audio and image disagree</span>';
    if (o.plausibility === "implausible") chips += ' <span class="chip alert">' + icon("triangle-alert") + 'Unusual here</span>';
    if (o.plausibility === "rare_edge") chips += ' <span class="chip">Edge of range</span>';
    if (o.cluster_id > 0) chips += ' <span class="chip">Cluster ' + o.cluster_id + "</span>";
    var media = "";
    if (o.modality !== "image") media += spectro(o.call || "chorus", o.obs_id, { label: "Spectrogram of " + o.obs_id });
    if (o.modality !== "audio") media += cameraFrame(o, true);
    var set = o.conformal_set.length ? o.conformal_set.map(function (s) { return '<i class="sci">' + esc(s) + "</i>"; }).join(", ") : "Empty: no known species fits";
    var top5 = (o.alts || []).length ? '<h4>Top 5 guesses</h4><div class="barlist">' + o.alts.map(function (a, i) {
      return '<div class="r' + (i === 0 ? " top" : "") + '"><span class="t">' + esc(a[0]) + '</span><span class="n">' + pct(a[1]) + '</span><span class="b"><span style="width:' + (a[1] * 100).toFixed(0) + '%"></span></span></div>';
    }).join("") + "</div>" : "";
    var modal = "";
    if (o.modality === "fused") modal = '<div class="perf"></div><dl><dt>Audio says</dt><dd><i class="sci">' + esc(o.audio_label) + "</i>, " + pct(o.audio_conf) + '</dd><dt>Image says</dt><dd><i class="sci">' + esc(o.image_label) + "</i>, " + pct(o.image_conf) + "</dd></dl>";
    return '<article class="tag" data-wire="Specimen tag">' +
      '<div class="tag-id"><span>' + esc(o.obs_id) + "</span>" + modality(o) + "</div>" +
      "<h3>" + esc(displayName(o)) + '</h3><span class="sci">' + esc(o.pred_label || (o.bucket === "noise" ? "Rejected before identification" : "No known species fits")) + "</span>" +
      '<div class="chips" style="margin-top:12px">' + chips + "</div>" +
      '<div class="media">' + media + "</div>" +
      '<div class="perf"></div><dl>' +
      "<dt>Confidence</dt><dd>" + pct(o.confidence) + "</dd>" +
      "<dt>90% set</dt><dd>" + set + "</dd>" +
      "<dt>Site</dt><dd>" + esc(st.name || "No site") + "</dd>" +
      '<dt>Location</dt><dd><span class="mono">' + esc(coords(o)) + "</span></dd>" +
      "<dt>Time</dt><dd>" + esc(fmtTime(o.timestamp)) + "</dd>" +
      "<dt>Unfamiliar</dt><dd>" + dec(o.ood_score) + " σ</dd>" +
      "<dt>Noise score</dt><dd>" + dec(o.noise_score) + "</dd>" +
      "<dt>Fits the place</dt><dd>" + dec(o.geo_prior) + " geo prior</dd>" +
      "</dl>" + modal +
      (top5 ? '<div class="perf"></div>' + top5 : "") +
      (o.explanation ? '<div class="perf"></div><h4>Canopy Analyst</h4><p class="explain">' + esc(o.explanation) + "</p>" : "") +
      (o.neighbors.length ? '<p class="small muted" style="margin-top:10px">Nearest known: <span class="mono">' + o.neighbors.map(esc).join(", ") + "</span></p>" : "") +
      "</article>";
  }

  /* ---------- filter chips ---------- */
  function bucketChips(el, active, onChange) {
    el.innerHTML = BUCKETS.map(function (b) {
      return '<button type="button" class="fchip" aria-pressed="' + (active.indexOf(b) >= 0) + '" data-b="' + b + '"><i style="background:' + BVAR[b] + '"></i>' + BLABEL[b] + "</button>";
    }).join("");
    $$(".fchip", el).forEach(function (c) {
      c.addEventListener("click", function () {
        c.setAttribute("aria-pressed", c.getAttribute("aria-pressed") !== "true");
        onChange($$(".fchip", el).filter(function (x) { return x.getAttribute("aria-pressed") === "true"; }).map(function (x) { return x.getAttribute("data-b"); }));
      });
    });
  }
  function siteOptions(sel) {
    sel.innerHTML = '<option value="">All sites</option>' + D.sites.map(function (s) { return '<option value="' + s.id + '">' + esc(s.name) + "</option>"; }).join("");
  }

  /* ---------- trends data ---------- */
  function trendSeries() {
    var r = rng("trends"), days = [], end = new Date("2026-12-18T00:00:00");
    for (var i = 41; i >= 0; i--) { var d = new Date(end); d.setDate(end.getDate() - i); days.push(d); }
    function series(base, slope, wk, noise) { return days.map(function (d, i) { return Math.max(0, Math.round(base + slope * i + wk * Math.sin(i / 7 * Math.PI * 2) + gauss(r) * noise)); }); }
    return { x: days, birds: series(62, 0.35, 6, 5), mammals: series(19, 0.05, 3, 3), amphibians: series(16, -0.28, 2, 2.5) };
  }
  var HEAT_SPECIES = [
    ["Nilgiri laughingthrush", 2200], ["Nilgiri flycatcher", 2000], ["Nilgiri pipit", 2300], ["Indian blackbird", 1900], ["Malabar whistling thrush", 1200],
    ["Red-whiskered bulbul", 1000], ["Malabar grey hornbill", 1000], ["Indian peafowl", 900], ["Gaur", 1100], ["Sambar", 1500], ["Nilgiri tahr", 2100]
  ];

  /* ================= pages ================= */
  var init = {};

  init.index = function () {
    $("#screen-list").innerHTML = PAGES.filter(function (p) { return p.purpose; }).map(function (p) {
      return '<li><a class="t" href="' + p.file + '">' + esc(p.label) + '</a><p class="muted">' + esc(p.purpose) + '</p><span class="links"><a href="' + p.file + '">Hi-fi mock</a><a href="' + p.file + '?wire">Wireframe</a><span class="mono muted" style="align-self:center">' + p.file + "</span></span></li>";
    }).join("");
  };

  init.home = function () {
    var t = D.totals, ts = trendSeries();
    tiles($("#tiles"), [
      { k: "Observations", v: num(t.observations), s: t.conflicts + " audio and image conflicts", spark: ts.birds.map(function (v, i) { return v + ts.mammals[i] + ts.amphibians[i]; }) },
      { k: "Species detected", v: t.species, s: "of 370 in the Nilgiris knowledge table" },
      { k: "Mean confidence", v: "81.4%", s: "calibrated, noise left out" },
      { k: "Unknown clusters", v: t.clusters, s: "groups of possibly new calls" }
    ]);
    donut($("#donut"), t.buckets);
    nilgirisMap($("#map"), D.observations);
    var m = D.metrics;
    barChart($("#eval"), {
      title: "Detection model scores",
      categories: ["Known top-1", "Known top-5", "Open-set AUROC", "Noise AUROC", "90% set coverage", "Cluster DBCV", "Fused accuracy"],
      series: [{ name: "Score", color: "var(--accent)", values: [m.known_top1, m.known_top5, m.open_set_auroc, m.noise_auroc, m.conformal_coverage, m.dbcv, m.fused] }],
      note: "Coverage target is 90%. DBCV runs from -1 to 1. Fused accuracy is a mock value."
    });
    var A = D.analyst;
    barChart($("#analyst-mini"), {
      title: "Explanation scores, base model and Canopy Analyst",
      categories: A.keys,
      series: [{ name: A.base.name, color: "var(--faint)", values: A.base.values }, { name: A.tuned.name, color: "var(--accent)", values: A.tuned.values }],
      note: "Canopy Analyst bars are targets until the adapted model is evaluated."
    });
  };

  init.species = function () {
    var state = { buckets: BUCKETS.slice(), site: "", modality: "", min: 0, q: "", sel: null };
    var tbody = $("#rows"), count = $("#count"), tag = $("#tag");
    bucketChips($("#bucket-chips"), state.buckets, function (b) { state.buckets = b; render(); });
    siteOptions($("#f-site"));
    $("#f-site").addEventListener("change", function () { state.site = this.value; render(); });
    $("#f-mod").addEventListener("change", function () { state.modality = this.value; render(); });
    $("#f-min").addEventListener("input", function () { state.min = +this.value / 100; $("#f-min-v").textContent = this.value + "%"; render(); });
    $("#f-q").addEventListener("input", function () { state.q = this.value.trim().toLowerCase(); render(); });
    function pick(id, scroll) {
      state.sel = id;
      tag.innerHTML = specimenTag(OBS[id]);
      $$("tr[data-id]", tbody).forEach(function (tr) { tr.classList.toggle("sel", tr.getAttribute("data-id") === id); });
      if (scroll && window.innerWidth < 1100) tag.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    }
    function render() {
      var rows = D.observations.filter(function (o) {
        if (state.buckets.indexOf(o.bucket) < 0) return false;
        if (state.site && o.site_id !== state.site) return false;
        if (state.modality && o.modality !== state.modality) return false;
        if (o.bucket !== "noise" && o.confidence < state.min) return false;
        if (state.q && (displayName(o) + " " + (o.pred_label || "") + " " + o.obs_id).toLowerCase().indexOf(state.q) < 0) return false;
        return true;
      }).sort(function (a, b) { return b.priority - a.priority; });
      count.textContent = "Showing " + rows.length + " of " + D.observations.length + " mock observations, highest priority first.";
      if (!rows.length) { tbody.innerHTML = '<tr><td colspan="7" class="muted">No observations match these filters. Clear a filter to see more.</td></tr>'; return; }
      tbody.innerHTML = rows.map(function (o) {
        return '<tr class="clickable' + (o.obs_id === state.sel ? " sel" : "") + '" data-id="' + o.obs_id + '">' +
          '<td><span class="prio"><span class="bar"><span style="width:' + (o.priority * 100).toFixed(0) + '%"></span></span><span>' + dec(o.priority) + "</span></span></td>" +
          '<td><button type="button" class="rowbtn" aria-label="Open specimen tag for ' + esc(displayName(o) + ", " + o.obs_id) + '"><b>' + esc(displayName(o)) + "</b>" + (o.pred_label ? '<span class="sci small">' + esc(o.pred_label) + "</span>" : '<span class="mono small muted">' + esc(o.obs_id) + "</span>") + "</button></td>" +
          "<td>" + badge(o.bucket) + "</td>" +
          '<td class="num">' + (o.bucket === "noise" ? "-" : pct(o.confidence)) + "</td>" +
          '<td class="hide-sm">' + esc((SITES[o.site_id] || {}).name || "") + "</td>" +
          '<td class="hide-sm">' + modality(o) + "</td>" +
          '<td class="hide-sm">' + esc(fmtTime(o.timestamp)) + "</td></tr>";
      }).join("");
      $$("tr[data-id]", tbody).forEach(function (tr) { tr.addEventListener("click", function () { pick(tr.getAttribute("data-id"), true); }); });
      if (!state.sel || !rows.some(function (o) { return o.obs_id === state.sel; })) pick(rows[0].obs_id, false);
    }
    render();
  };

  init.acoustic = function () {
    tiles($("#tiles"), [
      { k: "Audio clips", v: "3,640", s: "5-second windows from 5 recorders" },
      { k: "Rejected as noise", v: "512", s: "rain, wind, engines, chainsaws" },
      { k: "Noise AUROC", v: dec(D.metrics.noise_auroc, 4), s: "noise against real calls" },
      { k: "Possibly new", v: "371", s: "no known species fits", parts: [["known", 2380], ["uncertain", 377], ["possibly_new", 371], ["noise", 512]] }
    ]);
    var cmp = $("#compare"), range = $("#compare-range");
    cmp.innerHTML = spectro("whistle", "stress-clip", { label: "Clean clip: Nilgiri flycatcher song" }) +
      '<div class="after">' + spectro(["whistle", "saw"], "stress-clip", { label: "Same clip with a chainsaw at -5 dB" }) + "</div>" +
      '<span class="lab l">Clean: Known, 91%</span><span class="lab r">Chainsaw at -5 dB: Uncertain, 55%</span><div class="handle" aria-hidden="true"></div>';
    var after = $(".after", cmp), handle = $(".handle", cmp), drag = false;
    function setPos(p) { p = Math.max(0, Math.min(100, p)); after.style.clipPath = "inset(0 0 0 " + p + "%)"; handle.style.left = p + "%"; range.value = Math.round(p); }
    function move(e) { var b = cmp.getBoundingClientRect(); setPos((e.clientX - b.left) / b.width * 100); }
    range.addEventListener("input", function () { setPos(+this.value); });
    cmp.addEventListener("pointerdown", function (e) { drag = true; cmp.setPointerCapture(e.pointerId); move(e); });
    cmp.addEventListener("pointermove", function (e) { if (drag) move(e); });
    cmp.addEventListener("pointerup", function () { drag = false; });
    setPos(50);
    $("#stress").innerHTML = D.stress.map(function (s) {
      return "<tr><td>" + esc(s.case) + '</td><td class="hide-sm muted">' + esc(s.expect) + "</td><td>" + badge(s.bucket) + '</td><td class="num">' + (s.bucket === "noise" ? "-" : pct(s.conf)) + "</td></tr>";
    }).join("");
    responsive($("#strip"), function (w) {
      var r = rng("strip"), rowH = 44, lw = 104, H = BUCKETS.length * rowH + 26, pw = w - lw - 12, s = "";
      var X = function (v) { return lw + pw * v; };
      var shape = { known: [0.08, 0.06], uncertain: [0.2, 0.1], possibly_new: [0.22, 0.12], noise: [0.88, 0.07] };
      BUCKETS.forEach(function (b, i) {
        var y = i * rowH + 26;
        s += '<text x="0" y="' + (y + 4) + '">' + BLABEL[b] + "</text>";
        for (var k = 0; k < 70; k++) { var v = Math.max(0, Math.min(1, shape[b][0] + gauss(r) * shape[b][1])); s += '<circle cx="' + X(v).toFixed(1) + '" cy="' + (y + (r() - 0.5) * 22).toFixed(1) + '" r="2.6" fill="' + BVAR[b] + '" fill-opacity=".8"/>'; }
      });
      s += '<line class="trace" x1="' + X(0.5) + '" x2="' + X(0.5) + '" y1="4" y2="' + (H - 22) + '"/><text x="' + (X(0.5) + 6) + '" y="12" style="fill:var(--text)">Noise cut-off 0.5</text>';
      [0, 0.5, 1].forEach(function (t) { s += '<text x="' + X(t) + '" y="' + (H - 4) + '" text-anchor="' + (t === 0 ? "start" : t === 1 ? "end" : "middle") + '">' + t + "</text>"; });
      $("#strip").innerHTML = '<svg class="chart" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + " " + H + '" role="img" aria-label="Noise score by bucket. Noise clips sit near 0.9, real calls near 0.1, with a cut-off at 0.5.">' + s + "</svg>";
    });
    var audio = D.observations.filter(function (o) { return o.modality !== "image"; });
    var g = { buckets: ["known", "uncertain", "possibly_new"], sort: "priority" };
    bucketChips($("#gal-chips"), g.buckets, function (b) { g.buckets = b; gal(); });
    $("#gal-sort").addEventListener("change", function () { g.sort = this.value; gal(); });
    function gal() {
      var list = audio.filter(function (o) { return g.buckets.indexOf(o.bucket) >= 0; })
        .sort(function (a, b) { return g.sort === "confidence" ? b.confidence - a.confidence : g.sort === "ood" ? b.ood_score - a.ood_score : b.priority - a.priority; }).slice(0, 9);
      $("#gallery").innerHTML = list.length ? list.map(function (o) {
        return '<article class="card"><div class="meta"><span class="name">' + esc(displayName(o)) + "</span>" + badge(o.bucket) + "</div>" + spectro(o.call || "chorus", o.obs_id, { label: "Spectrogram of " + o.obs_id }) +
          '<div class="meta"><span class="id">' + esc(o.obs_id) + '</span><span class="small muted">' + (o.bucket === "noise" ? "" : pct(o.confidence) + ", ") + dec(o.ood_score) + " σ</span></div></article>";
      }).join("") : '<p class="muted">No clips match these buckets.</p>';
    }
    gal();
    $("#noise-cards").innerHTML = D.observations.filter(function (o) { return o.bucket === "noise" && o.modality === "audio"; }).map(function (o) {
      return '<article class="card"><div class="meta"><span class="name">' + esc(o.noise_kind) + "</span></div>" + spectro(o.call, o.obs_id, { label: "Spectrogram of rejected noise " + o.obs_id }) +
        '<div class="meta"><span class="id">' + esc(o.obs_id) + '</span><span class="small muted">noise ' + dec(o.noise_score) + "</span></div></article>";
    }).join("");
  };

  init.camera = function () {
    tiles($("#tiles"), [
      { k: "Frames", v: "1,172", s: "8 camera stations" },
      { k: "With an animal", v: "884", s: "19 species" },
      { k: "Blank frames set aside", v: "288", s: "wind, grass, sun flare" },
      { k: "Image-only accuracy", v: pct(D.metrics.image_only), s: "fused with audio: " + pct(D.metrics.fused) }
    ]);
    var frames = D.observations.filter(function (o) { return o.modality !== "audio"; });
    var st = { view: "grid", site: "", box: true, buckets: BUCKETS.slice(), sel: null };
    bucketChips($("#cam-chips"), st.buckets, function (b) { st.buckets = b; render(); });
    siteOptions($("#cam-site"));
    $("#cam-site").addEventListener("change", function () { st.site = this.value; render(); });
    $("#cam-box").addEventListener("change", function () { st.box = this.checked; render(); });
    $$("#cam-view button").forEach(function (b) {
      b.addEventListener("click", function () {
        $$("#cam-view button").forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
        st.view = b.getAttribute("data-v"); render();
      });
    });
    function pick(id, scroll) {
      st.sel = id; $("#tag").innerHTML = specimenTag(OBS[id]);
      $$("[data-id]", $("#frames")).forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-id") === id); });
      if (scroll && window.innerWidth < 1100) $("#tag").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
    }
    function card(o, extra) {
      return '<button type="button" class="card framebtn" data-id="' + o.obs_id + '" aria-pressed="false" aria-label="Open specimen tag for ' + esc(o.bucket === "noise" ? "blank frame " + o.obs_id : displayName(o) + ", " + o.obs_id) + '">' +
        cameraFrame(o, st.box) + '<span class="meta"><span class="name">' + esc(o.bucket === "noise" ? "No animal" : displayName(o)) + "</span>" + badge(o.bucket) + '</span><span class="meta"><span class="id">' + esc(o.obs_id) + '</span><span class="small muted">' + esc(extra || fmtTime(o.timestamp)) + "</span></span></button>";
    }
    function render() {
      var list = frames.filter(function (o) { return st.buckets.indexOf(o.bucket) >= 0 && (!st.site || o.site_id === st.site); });
      var box = $("#frames");
      if (!list.length) { box.innerHTML = '<p class="muted">No frames match these filters.</p>'; return; }
      if (st.view === "grid") {
        box.className = "grid g-4";
        box.innerHTML = list.map(function (o) { return card(o); }).join("");
      } else {
        box.className = "grid g-3";
        var r = rng("burst");
        box.innerHTML = list.map(function (o) {
          var n = 3 + Math.floor(r() * 6), secs = 10 + Math.floor(r() * 50);
          return '<div class="stack-wrap"><div class="stack">' + card(o, n + " frames in " + secs + " s") + "</div></div>";
        }).join("");
      }
      $$("[data-id]", box).forEach(function (c) { c.addEventListener("click", function () { pick(c.getAttribute("data-id"), true); }); });
      pick(st.sel && list.some(function (o) { return o.obs_id === st.sel; }) ? st.sel : list[0].obs_id, false);
    }
    render();
  };

  init.clusters = function () {
    tiles($("#tiles"), [
      { k: "Unknown clusters", v: D.clusters.length, s: "from 418 possibly-new calls" },
      { k: "Calls in a cluster", v: D.clusters.reduce(function (a, c) { return a + c.n; }, 0), s: "the rest stay single" },
      { k: "Best separation", v: dec(Math.max.apply(null, D.clusters.map(function (c) { return c.dbcv; }))), s: "DBCV, from -1 to 1" },
      { k: "Flagged as artefact", v: D.clusters.filter(function (c) { return c.artefact_flag; }).length, s: "one station only" }
    ]);
    var sel = $("#cl-select");
    sel.innerHTML = D.clusters.map(function (c) { return '<option value="' + c.cluster_id + '">Cluster ' + c.cluster_id + ", " + esc(c.top_guess) + "</option>"; }).join("");
    var bucketLegend = BUCKETS.map(function (k) { return '<span><i style="background:' + BVAR[k] + '"></i>' + BLABEL[k] + "</span>"; }).join("");
    var clusterLegend = D.clusters.map(function (c) { return '<span><svg width="12" height="12" aria-hidden="true"><path d="' + shapePath(CL_SHAPE[c.cluster_id], 6, 6, 5) + '" fill="var(--text)"/></svg>Cluster ' + c.cluster_id + "</span>"; }).join("") + '<span><i style="background:var(--faint)"></i>Not clustered</span>';
    var sc = scatter($("#umap"), { mode: "bucket", selected: 1, onPick: show });
    $("#umap-legend").innerHTML = bucketLegend;
    $$("#color-by button").forEach(function (b) {
      b.addEventListener("click", function () {
        $$("#color-by button").forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
        sc.setMode(b.getAttribute("data-m"));
        $("#umap-legend").innerHTML = b.getAttribute("data-m") === "bucket" ? bucketLegend : clusterLegend;
      });
    });
    sel.addEventListener("change", function () { show(+this.value); });
    function show(id) {
      var c = D.clusters.filter(function (x) { return x.cluster_id === id; })[0];
      sel.value = id; sc.select(id);
      var med = OBS[c.medoid_obs_id];
      var members = D.observations.filter(function (o) { return o.cluster_id === id; }).map(function (o) { return o.obs_id; });
      $("#inspector").innerHTML =
        '<article class="tag" data-wire="Cluster card"><div class="tag-id"><span>Cluster ' + id + "</span><span>" + c.n + " calls</span></div>" +
        "<h3>" + esc(c.top_guess) + '</h3><span class="sci">Closest known group, not an identification</span>' +
        '<div class="chips" style="margin-top:12px">' + badge("possibly_new") + (c.artefact_flag ? ' <span class="chip alert">' + icon("triangle-alert") + 'Likely artefact</span>' : "") + "</div>" +
        '<div class="media">' + spectro((med && med.call) || "chorus", c.medoid_obs_id, { label: "Spectrogram of the most typical call in cluster " + id }) + "</div>" +
        '<p class="small muted" style="margin-top:6px">Most typical call: <span class="mono">' + esc(c.medoid_obs_id) + "</span></p>" +
        '<div class="perf"></div><p class="explain">' + esc(c.summary) + "</p>" +
        '<div class="perf"></div><dl><dt>Calls</dt><dd>' + c.n + "</dd><dt>Sites</dt><dd>" + c.n_sites + "</dd><dt>Days</dt><dd>" + c.n_days + "</dd><dt>Separation</dt><dd>" + dec(c.dbcv) + " DBCV</dd></dl>" +
        (members.length ? '<p class="small muted" style="margin-top:10px">Members in this mock: <span class="mono">' + members.join(", ") + "</span></p>" : "") +
        "</article>";
      $$("#cl-rows tr").forEach(function (tr) { tr.classList.toggle("sel", +tr.getAttribute("data-c") === id); });
    }
    $("#cl-rows").innerHTML = D.clusters.map(function (c) {
      return '<tr class="clickable" data-c="' + c.cluster_id + '"><td><button type="button" class="rowbtn"><b>Cluster ' + c.cluster_id + '</b><span class="small muted">' + esc(c.top_guess) + '</span></button></td><td class="num">' + c.n + '</td><td class="num hide-sm">' + c.n_sites + '</td><td class="num hide-sm">' + c.n_days + '</td><td class="num">' + dec(c.dbcv) + "</td><td>" + (c.artefact_flag ? '<span class="chip alert">' + icon("triangle-alert") + 'Artefact</span>' : '<span class="muted">No</span>') + "</td></tr>";
    }).join("");
    $$("#cl-rows tr").forEach(function (tr) { tr.addEventListener("click", function () { show(+tr.getAttribute("data-c")); }); });
    show(1);
  };

  init.trends = function () {
    var ts = trendSeries();
    var unusual = D.observations.filter(function (o) { return o.plausibility !== "plausible" && o.bucket !== "noise" && o.pred_label; });
    tiles($("#tiles"), [
      { k: "Detections, 6 weeks", v: num(ts.birds.concat(ts.mammals, ts.amphibians).reduce(function (a, b) { return a + b; }, 0)), s: "birds, mammals and frogs", spark: ts.birds },
      { k: "Species", v: D.totals.species, s: "known or uncertain" },
      { k: "Active sites", v: D.sites.length, s: "960 m to 2,450 m" },
      { k: "Unusual here", v: unusual.length, s: "confident but out of place" }
    ]);
    var fmtD = function (d, long) { return d.toLocaleDateString("en-GB", long ? { weekday: "short", day: "numeric", month: "short" } : { day: "numeric", month: "short" }); };
    lineChart($("#line"), {
      title: "Detections per day by species group", x: ts.x, xfmt: fmtD,
      series: [{ name: "Birds", values: ts.birds }, { name: "Mammals", values: ts.mammals, dash: "6 4" }, { name: "Amphibians", values: ts.amphibians, dash: "2 4" }]
    });
    var r = rng("heat");
    heatmap($("#heat"), {
      title: "Detections by species and site",
      rows: HEAT_SPECIES.map(function (s) { return s[0]; }),
      cols: D.sites.map(function (s) { return s.id.slice(0, 3); }),
      colNames: D.sites.map(function (s) { return s.name; }),
      values: HEAT_SPECIES.map(function (sp) { return D.sites.map(function (s) { var d = (s.elev - sp[1]) / 650; return Math.round(80 * Math.exp(-d * d) * (0.5 + r() * 0.6)); }); })
    });
    $("#unusual").innerHTML = unusual.map(function (o) {
      return '<li><div class="top"><b>' + esc(o.pred_common) + "</b>" + (o.plausibility === "implausible" ? '<span class="chip alert">' + icon("triangle-alert") + 'Out of range</span>' : '<span class="chip">Edge of range</span>') + "</div>" +
        '<span class="small"><span class="sci">' + esc(o.pred_label) + "</span>, " + esc(SITES[o.site_id].name) + " at " + num(SITES[o.site_id].elev) + " m</span>" +
        '<span class="small muted">Model ' + pct(o.confidence) + ", place fit " + dec(o.geo_prior) + ", unusual " + dec(o.unusual_score) + "</span></li>";
    }).join("");
  };

  init.investigate = function () {
    var queue = D.observations.filter(function (o) { return o.bucket !== "noise"; }).sort(function (a, b) { return b.priority - a.priority; });
    var decisions = {}, feed = [], st = { reasons: [], max: 6 };
    var VERB = { confirm: "Confirmed", "new": "Marked as new", noise: "Marked as noise" };
    function reasons(o) {
      var r = [];
      if (o.conflict) r.push(["conflict", '<span class="chip alert">' + icon("triangle-alert") + 'Audio and image disagree</span>']);
      if (o.ood_score >= 1.5) r.push(["ood", '<span class="chip">Unfamiliar ' + dec(o.ood_score) + " σ</span>"]);
      if (o.unusual_score >= 0.45) r.push(["unusual", '<span class="chip alert">' + icon("triangle-alert") + 'Unusual here ' + dec(o.unusual_score) + "</span>"]);
      if (o.cluster_id > 0) r.push(["cluster", '<span class="chip">In cluster ' + o.cluster_id + "</span>"]);
      if (o.bucket === "uncertain") r.push(["set", '<span class="chip">' + o.conformal_set.length + " species in the 90% set</span>"]);
      return r;
    }
    function kpis() {
      tiles($("#tiles"), [
        { k: "In queue", v: queue.length, s: "noise left out", parts: BUCKETS.map(function (b) { return [b, queue.filter(function (o) { return o.bucket === b; }).length]; }) },
        { k: "Conflicts", v: queue.filter(function (o) { return o.conflict; }).length, s: "audio and image disagree" },
        { k: "In an unknown cluster", v: queue.filter(function (o) { return o.cluster_id > 0; }).length, s: "possibly new, grouped" },
        { k: "Reviewed", v: Object.keys(decisions).length, s: "labels saved in this session" }
      ]);
    }
    $$("#reason-chips .fchip").forEach(function (c) {
      c.addEventListener("click", function () {
        c.setAttribute("aria-pressed", c.getAttribute("aria-pressed") !== "true");
        st.reasons = $$("#reason-chips .fchip").filter(function (x) { return x.getAttribute("aria-pressed") === "true"; }).map(function (x) { return x.getAttribute("data-r"); });
        render();
      });
    });
    $("#q-max").addEventListener("change", function () { st.max = +this.value; render(); });
    function act(o, kind) {
      if (decisions[o.obs_id]) return;
      decisions[o.obs_id] = kind;
      var entry = { id: o.obs_id, name: displayName(o), kind: kind, saved: false };
      feed.unshift(entry);
      render(); kpis(); renderFeed();
      // the label is only written once the Undo window ends
      var t = setTimeout(function () { entry.saved = true; renderFeed(); }, 5000);
      toast(VERB[kind] + ": " + displayName(o) + ", " + o.obs_id, function () {
        clearTimeout(t); delete decisions[o.obs_id]; feed.splice(feed.indexOf(entry), 1); render(); kpis(); renderFeed();
      });
    }
    function render() {
      var list = queue.filter(function (o) { var rs = reasons(o).map(function (r) { return r[0]; }); return st.reasons.every(function (r) { return rs.indexOf(r) >= 0; }); }).slice(0, st.max);
      var box = $("#queue");
      if (!list.length) { box.innerHTML = '<p class="muted">Nothing matches these signals. Clear a filter to see the full queue.</p>'; return; }
      box.innerHTML = list.map(function (o) {
        var d = decisions[o.obs_id], dis = d ? " disabled" : "";
        return '<article class="qcard' + (d ? " done" : "") + '" data-wire="Review card" data-id="' + o.obs_id + '">' +
          '<div><div class="rank">' + (queue.indexOf(o) + 1) + '</div><div class="pr">Priority<b>' + dec(o.priority) + "</b></div></div>" +
          '<div><div class="chips" style="margin-bottom:8px">' + badge(o.bucket) + '<span class="chip mono">' + esc(o.obs_id) + "</span></div>" +
          "<h3>" + esc(displayName(o)) + '</h3><span class="sci">' + esc(o.pred_label || "No known species fits") + "</span>" +
          '<div class="reasons">' + reasons(o).map(function (r) { return r[1]; }).join("") + "</div>" +
          (o.explanation ? '<p class="explain">' + esc(o.explanation) + "</p>" : "") +
          '<p class="small muted" style="margin-top:8px">' + esc(SITES[o.site_id].name) + ", " + esc(fmtTime(o.timestamp)) + ", " + esc(o.modality) + "</p></div>" +
          '<div class="acts"><button type="button" class="btn primary" data-a="confirm"' + (o.pred_label && !d ? "" : " disabled") + ">" + icon("check") + "Confirm species</button>" +
          '<button type="button" class="btn" data-a="new"' + dis + '>' + icon("circle-plus") + 'Mark as new</button><button type="button" class="btn" data-a="noise"' + dis + ">" + icon("volume-x") + "Mark as noise</button>" +
          '<span class="state">' + (d ? VERB[d] : "") + "</span></div></article>";
      }).join("");
      $$(".qcard", box).forEach(function (card) {
        var o = OBS[card.getAttribute("data-id")];
        $$("[data-a]", card).forEach(function (b) { b.addEventListener("click", function () { act(o, b.getAttribute("data-a")); }); });
      });
    }
    function renderFeed() {
      $("#feed").innerHTML = feed.length ? feed.map(function (e) {
        return '<tr><td class="mono">' + esc(e.id) + "</td><td>" + esc(e.name) + "</td><td>" + VERB[e.kind] + '</td><td class="muted">' + (e.saved ? "Saved to feedback.csv" : "Saving when Undo closes") + "</td></tr>";
      }).join("") : '<tr><td colspan="4" class="muted">Nothing recorded yet. The buttons above add a row here.</td></tr>';
    }
    kpis(); render(); renderFeed();
  };

  init.analyst = function () {
    var A = D.analyst;
    tiles($("#tiles"), [
      { k: "Evidence cards scored", v: A.base.n, s: "the same cards for both models" },
      { k: "Plain words, base model", v: dec(A.base.values[3]), s: "reads like a log line" },
      { k: "Plain words, Analyst", v: dec(A.tuned.values[3]), s: "target, not yet measured" },
      { k: "Faithful to evidence", v: "1.00", s: "base model, no invented facts" }
    ]);
    barChart($("#analyst-chart"), {
      title: "Explanation scores, base model and Canopy Analyst",
      categories: A.keys, height: 280,
      series: [{ name: A.base.name, color: "var(--faint)", values: A.base.values }, { name: A.tuned.name, color: "var(--accent)", values: A.tuned.values }],
      note: "Base model scores are from the first evaluation run on 160 evidence cards. Canopy Analyst bars are targets until the adapted model is evaluated."
    });
    $("#ex-tag").innerHTML = specimenTag(OBS[A.example.obs_id]);
    $("#ex-base").textContent = A.example.base;
    $("#ex-tuned").textContent = A.example.tuned;
  };

  /* ---------- boot ---------- */
  document.body.classList.toggle("wire", wire);
  initShell();
  decorateHeads();
  var page = document.body.getAttribute("data-page");
  if (init[page]) init[page]();
})();
