"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

/**
 * A spectrogram drawn in the browser from the clip itself (short-time FFT on
 * the decoded audio), for clips the pipeline exported without a PNG.
 * It renders when it scrolls into view and only once per URL.
 */

// Ground to lichen, the same ramp as the heat tokens.
const RAMP: [number, number, number][] = [
  [11, 21, 18],
  [36, 64, 47],
  [63, 106, 67],
  [127, 163, 90],
  [197, 225, 122],
  [236, 246, 206],
];

function colour(t: number): [number, number, number] {
  const x = Math.min(0.9999, Math.max(0, t)) * (RAMP.length - 1);
  const i = Math.floor(x);
  const f = x - i;
  const a = RAMP[i];
  const b = RAMP[i + 1];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}

function fft(re: Float32Array, im: Float32Array) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      [re[i], re[j]] = [re[j], re[i]];
      [im[i], im[j]] = [im[j], im[i]];
    }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const ang = (-2 * Math.PI) / len;
    const wr = Math.cos(ang);
    const wi = Math.sin(ang);
    for (let i = 0; i < n; i += len) {
      let cr = 1;
      let ci = 0;
      for (let k = 0; k < len / 2; k++) {
        const ar = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci;
        const ai = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr;
        re[i + k + len / 2] = re[i + k] - ar;
        im[i + k + len / 2] = im[i + k] - ai;
        re[i + k] += ar;
        im[i + k] += ai;
        const t = cr * wr - ci * wi;
        ci = cr * wi + ci * wr;
        cr = t;
      }
    }
  }
}

const cache = new Map<string, Promise<ImageData>>();

/** Columns x rows of colour, up to maxHz, in dB normalised to the clip. */
export function renderSpectrogram(url: string, cols = 360, rows = 128, maxHz = 12000): Promise<ImageData> {
  const key = `${url}|${cols}|${rows}|${maxHz}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const job = (async () => {
    const buf = await (await fetch(url)).arrayBuffer();
    const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new Ctx();
    const audio = await ctx.decodeAudioData(buf);
    void ctx.close();
    const data = audio.getChannelData(0);
    const N = 1024;
    const binHz = audio.sampleRate / N;
    const topBin = Math.min(N / 2, Math.floor(maxHz / binHz));
    const hop = Math.max(1, Math.floor((data.length - N) / cols));
    const mags = new Float32Array(cols * rows);
    const re = new Float32Array(N);
    const im = new Float32Array(N);
    let lo = Infinity;
    let hi = -Infinity;
    for (let c = 0; c < cols; c++) {
      const start = c * hop;
      for (let i = 0; i < N; i++) {
        const w = 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (N - 1));
        re[i] = (data[start + i] ?? 0) * w;
        im[i] = 0;
      }
      fft(re, im);
      for (let r = 0; r < rows; r++) {
        const b0 = Math.floor((r / rows) * topBin);
        const b1 = Math.max(b0 + 1, Math.floor(((r + 1) / rows) * topBin));
        let p = 0;
        for (let b = b0; b < b1; b++) p += re[b] * re[b] + im[b] * im[b];
        const db = 10 * Math.log10(p / (b1 - b0) + 1e-10);
        mags[c * rows + r] = db;
        if (db > hi) hi = db;
        if (db < lo) lo = db;
      }
    }
    const floor = Math.max(lo, hi - 70);
    const img = new ImageData(cols, rows);
    for (let c = 0; c < cols; c++) {
      for (let r = 0; r < rows; r++) {
        const t = (mags[c * rows + r] - floor) / (hi - floor || 1);
        const [R, G, B] = colour(t * t);
        const o = ((rows - 1 - r) * cols + c) * 4;
        img.data[o] = R;
        img.data[o + 1] = G;
        img.data[o + 2] = B;
        img.data[o + 3] = 255;
      }
    }
    return img;
  })();
  cache.set(key, job);
  job.catch(() => cache.delete(key));
  return job;
}

export function Spectrogram({
  audioUrl,
  imageUrl,
  label,
  className,
}: {
  audioUrl?: string | null;
  imageUrl?: string | null;
  label: string;
  className?: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<"idle" | "drawing" | "done" | "error">("idle");

  useEffect(() => {
    if (imageUrl || !audioUrl) return;
    const canvas = ref.current;
    if (!canvas) return;
    let cancelled = false;
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      io.disconnect();
      setState("drawing");
      renderSpectrogram(audioUrl)
        .then((img) => {
          if (cancelled) return;
          canvas.width = img.width;
          canvas.height = img.height;
          canvas.getContext("2d")?.putImageData(img, 0, 0);
          setState("done");
        })
        .catch(() => !cancelled && setState("error"));
    });
    io.observe(canvas);
    return () => {
      cancelled = true;
      io.disconnect();
    };
  }, [audioUrl, imageUrl]);

  if (imageUrl) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img src={imageUrl} alt={`Spectrogram of ${label}`} loading="lazy" className={cn("block w-full rounded-tag bg-well", className)} />
    );
  }
  if (!audioUrl) return null;
  return (
    <div className={cn("relative aspect-[3/1] w-full overflow-hidden rounded-tag bg-well", className)}>
      <canvas ref={ref} role="img" aria-label={`Spectrogram of ${label}, 0 to 12 kHz, computed in the browser`} className="block size-full" />
      {state !== "done" ? (
        <span className="absolute inset-0 flex items-center justify-center text-[13px] text-muted">
          {state === "error" ? "Could not decode this clip" : "Drawing spectrogram"}
        </span>
      ) : null}
    </div>
  );
}
