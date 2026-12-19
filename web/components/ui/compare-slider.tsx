"use client";

import { useId, useState, type ReactNode } from "react";

/**
 * Before/after compare slider (after the Aceternity compare component):
 * two layers, the right one clipped at the handle. The handle is a native
 * range input, so it works with keys, touch and screen readers.
 */
export function CompareSlider({
  before,
  after,
  beforeLabel,
  afterLabel,
  label,
}: {
  before: ReactNode;
  after: ReactNode;
  beforeLabel: string;
  afterLabel: string;
  label: string;
}) {
  const [pos, setPos] = useState(50);
  const id = useId();
  return (
    <div>
      <div className="relative overflow-hidden rounded-tag border border-rule has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-accent">
        <div>{before}</div>
        <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${pos}%)` }} aria-hidden>
          {after}
        </div>
        <div aria-hidden className="pointer-events-none absolute inset-y-0 w-0.5 -translate-x-1/2 bg-well-ink" style={{ left: `${pos}%` }}>
          <span className="absolute left-1/2 top-1/2 flex h-9 w-5 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-well bg-well-ink">
            <span className="h-4 w-px bg-well" />
          </span>
        </div>
        <span className="pointer-events-none absolute left-2 top-2 rounded-tag bg-scrim px-2 py-0.5 text-[13px] text-well-ink">{beforeLabel}</span>
        <span className="pointer-events-none absolute right-2 top-2 rounded-tag bg-scrim px-2 py-0.5 text-[13px] text-well-ink">{afterLabel}</span>
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <input
          id={id}
          type="range"
          min={0}
          max={100}
          value={pos}
          onChange={(e) => setPos(Number(e.target.value))}
          aria-valuetext={`${pos}% ${beforeLabel}, ${100 - pos}% ${afterLabel}`}
          className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
        />
      </div>
      <p className="mt-2 text-[13px] text-muted">Drag the line, or focus it and use the arrow keys.</p>
    </div>
  );
}
