/**
 * Canopy contour: the quiet signature behind the Home title. A family of
 * hairlines traced through the real counts per confidence band, like contour
 * lines on a survey map. Draws in once with CSS, static under reduced motion.
 */

function smooth(points: [number, number][]) {
  if (points.length < 2) return "";
  let d = `M${points[0][0].toFixed(1)} ${points[0][1].toFixed(1)}`;
  for (let i = 0; i < points.length - 1; i++) {
    const [x0, y0] = points[Math.max(0, i - 1)];
    const [x1, y1] = points[i];
    const [x2, y2] = points[i + 1];
    const [x3, y3] = points[Math.min(points.length - 1, i + 2)];
    const c1x = x1 + (x2 - x0) / 6;
    const c1y = y1 + (y2 - y0) / 6;
    const c2x = x2 - (x3 - x1) / 6;
    const c2y = y2 - (y3 - y1) / 6;
    d += ` C${c1x.toFixed(1)} ${c1y.toFixed(1)} ${c2x.toFixed(1)} ${c2y.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }
  return d;
}

export function CanopySpectrum({ bands, labels }: { bands: number[]; labels: string[] }) {
  const max = Math.max(1, ...bands);
  const W = 900;
  const H = 300;
  const n = bands.length;
  const summary = bands.map((b, i) => `${labels[i]}: ${b}`).join("; ");
  const LINES = 7;
  const paths = Array.from({ length: LINES }, (_, k) => {
    const scale = 1 - k * 0.12;
    const pts: [number, number][] = bands.map((b, i) => {
      const x = (i / Math.max(1, n - 1)) * W;
      const h = Math.sqrt(b / max) * (H - 40) * scale;
      return [x, H - 12 - h];
    });
    return smooth([[0, H - 12], ...pts, [W, H - 12]]);
  });
  return (
    <svg
      role="img"
      aria-label={`Chart: observations by confidence band. ${summary}`}
      className="pointer-events-none absolute inset-x-0 bottom-0 h-full w-full"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
    >
      {paths.map((d, k) => (
        <path
          key={k}
          d={d}
          pathLength={1}
          className="contour-line"
          style={{ animationDelay: `${k * 90}ms` }}
          fill="none"
          stroke={k === 0 ? "var(--color-faint)" : "var(--color-contour)"}
          strokeOpacity={k === 0 ? 0.45 : 1}
          strokeWidth={1.25}
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}
