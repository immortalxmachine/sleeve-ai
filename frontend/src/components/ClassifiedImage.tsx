import { useState } from "react";
import { ImageOff } from "lucide-react";
import { classColor, classHex } from "../utils/classes";
import { pct, titleCase } from "../utils/format";

/**
 * Classification visualisation: the whole image receives one label, so we show a
 * label plate + frame in the class colour. No bounding boxes — the model returns none.
 */
export function ClassifiedImage({ src, alt, label, confidence, annotated = true, className = "" }: {
  src: string; alt: string; label: string | null; confidence: number | null; annotated?: boolean; className?: string;
}) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <div className={`flex aspect-square items-center justify-center rounded-md bg-sunken text-muted ${className}`}>
        <span className="flex items-center gap-2 text-sm"><ImageOff className="size-4" /> Image unavailable</span>
      </div>
    );
  }
  return (
    <figure
      className={`relative overflow-hidden rounded-md bg-sunken ${className}`}
      style={annotated && label ? { boxShadow: `inset 0 0 0 3px ${classColor(label)}` } : undefined}
    >
      <img src={src} alt={alt} onError={() => setFailed(true)} className="mx-auto block max-h-[520px] w-full object-contain" />
      {annotated && label && (
        <figcaption
          className="absolute left-3 top-3 flex items-center gap-2 rounded-[5px] px-2.5 py-1 text-[13px] font-semibold text-white shadow-sm"
          style={{ background: classColor(label) }}
        >
          {titleCase(label)}
          <span className="num font-medium opacity-85">{pct(confidence)}</span>
        </figcaption>
      )}
    </figure>
  );
}

/** Renders the annotated image to a canvas and downloads it as PNG. */
export async function downloadAnnotated(src: string, label: string | null, confidence: number | null, filename: string) {
  const img = new Image();
  img.src = src;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.drawImage(img, 0, 0);
  if (label) {
    const color = classHex(label);
    const scale = Math.max(canvas.width, canvas.height) / 800;
    const border = Math.max(4, 6 * scale);
    ctx.strokeStyle = color;
    ctx.lineWidth = border;
    ctx.strokeRect(border / 2, border / 2, canvas.width - border, canvas.height - border);
    const text = `${titleCase(label)}  ${pct(confidence)}`;
    ctx.font = `600 ${Math.round(22 * scale)}px Inter, system-ui, sans-serif`;
    const pad = 10 * scale;
    const w = ctx.measureText(text).width + pad * 2;
    const h = 34 * scale;
    ctx.fillStyle = color;
    ctx.fillRect(border + 8 * scale, border + 8 * scale, w, h);
    ctx.fillStyle = "#fff";
    ctx.textBaseline = "middle";
    ctx.fillText(text, border + 8 * scale + pad, border + 8 * scale + h / 2);
  }
  const a = document.createElement("a");
  a.href = canvas.toDataURL("image/png");
  a.download = filename;
  a.click();
}
