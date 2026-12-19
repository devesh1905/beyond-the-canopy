import { BUCKET_VAR } from "@/lib/buckets";
import type { Observation } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Spectrogram } from "./spectrogram";

const AUDIO = /\.(wav|ogg|mp3|flac)(\?|$)/i;
const IMAGE = /\.(png|jpe?g|webp)(\?|$)/i;

export const isAudio = (url?: string | null) => !!url && AUDIO.test(url);
export const isImage = (url?: string | null) => !!url && IMAGE.test(url);

export function parseBoxes(raw: Observation["bboxes"]): number[][] {
  let v: unknown = raw;
  if (typeof v === "string") {
    try {
      v = JSON.parse(v);
    } catch {
      return [];
    }
  }
  if (!Array.isArray(v)) return [];
  if (v.length === 4 && v.every((n) => typeof n === "number")) return [v as number[]];
  return v.filter((b): b is number[] => Array.isArray(b) && b.length === 4 && b.every((n) => typeof n === "number"));
}

/** A camera frame with its detector boxes drawn over it (normalised [x1, y1, x2, y2]). */
export function FrameWithBoxes({
  obs,
  showBoxes = true,
  className,
  priority = false,
}: {
  obs: Observation;
  showBoxes?: boolean;
  className?: string;
  priority?: boolean;
}) {
  if (!isImage(obs.media_url)) return null;
  const boxes = showBoxes ? parseBoxes(obs.bboxes).filter((b) => Math.max(...b) <= 1.05) : [];
  const name = obs.pred_common || obs.pred_label || "an empty frame";
  return (
    <div className={cn("relative overflow-hidden rounded-tag bg-well", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={obs.media_url ?? undefined}
        alt={`Camera-trap frame ${obs.obs_id}, predicted ${name}`}
        loading={priority ? "eager" : "lazy"}
        className="block h-auto w-full"
      />
      {boxes.map((b, i) => (
        <span
          key={i}
          aria-hidden
          className="absolute rounded-[2px] border-2"
          style={{
            left: `${b[0] * 100}%`,
            top: `${b[1] * 100}%`,
            width: `${(b[2] - b[0]) * 100}%`,
            height: `${(b[3] - b[1]) * 100}%`,
            borderColor: BUCKET_VAR[obs.bucket],
          }}
        />
      ))}
    </div>
  );
}

export function AudioClip({ url, label }: { url: string; label: string }) {
  return (
    <audio controls preload="none" src={url} aria-label={`Play ${label}`} className="h-11 w-full">
      <a href={url}>Download {label}</a>
    </audio>
  );
}

/** Whatever media an observation has: spectrogram and player for audio, the frame for images. */
export function ObservationMedia({ obs, compact = false }: { obs: Observation; compact?: boolean }) {
  const name = obs.pred_common || obs.pred_label || obs.obs_id;
  if (isImage(obs.media_url)) return <FrameWithBoxes obs={obs} />;
  if (isAudio(obs.media_url) || obs.spectrogram_url) {
    return (
      <div className="flex flex-col gap-2">
        <Spectrogram audioUrl={isAudio(obs.media_url) ? obs.media_url : null} imageUrl={obs.spectrogram_url} label={name} />
        {isAudio(obs.media_url) ? <AudioClip url={obs.media_url!} label={name} /> : null}
      </div>
    );
  }
  return (
    <p className={cn("rounded-tag border border-dashed border-edge px-3 text-[13px] text-muted", compact ? "py-3" : "py-6 text-center")}>
      No media exported for this observation.
    </p>
  );
}
