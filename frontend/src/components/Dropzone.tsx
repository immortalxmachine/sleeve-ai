import { useRef, useState, type DragEvent } from "react";
import { ImageUp } from "lucide-react";
import { ACCEPTED_EXT, ACCEPTED_TYPES } from "../utils/classes";

export function Dropzone({ onFile, disabled, compact = false }: {
  onFile: (file: File) => void; disabled?: boolean; compact?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const handleDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    if (disabled) return;
    const file = e.dataTransfer.files?.[0];
    if (file) onFile(file);
  };

  return (
    <div
      role="button"
      tabIndex={disabled ? -1 : 0}
      aria-label="Upload a garment image"
      aria-disabled={disabled}
      onClick={() => !disabled && input.current?.click()}
      onKeyDown={(e) => { if ((e.key === "Enter" || e.key === " ") && !disabled) { e.preventDefault(); input.current?.click(); } }}
      onDragOver={(e) => { e.preventDefault(); if (!disabled) setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={handleDrop}
      className={`group flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed text-center transition-colors
        ${compact ? "px-5 py-7" : "px-6 py-14"}
        ${over ? "border-accent bg-accent-soft" : "border-line-strong bg-paper hover:border-ink-2/40 hover:bg-sunken/60"}
        ${disabled ? "pointer-events-none opacity-60" : ""}`}
    >
      <div className={`mb-3 flex size-10 items-center justify-center rounded-full border bg-surface transition-colors
        ${over ? "border-accent text-accent" : "border-line text-ink-2 group-hover:text-ink"}`}>
        <ImageUp className="size-[18px]" aria-hidden />
      </div>
      <p className="text-sm font-medium text-ink">
        {over ? "Drop to upload" : <>Drag a garment photo here, or <span className="text-accent underline underline-offset-2">browse files</span></>}
      </p>
      <p className="mt-1 text-xs text-muted">JPG, JPEG, PNG or WEBP · up to 10 MB</p>
      <input
        ref={input}
        type="file"
        accept={[...ACCEPTED_TYPES, ...ACCEPTED_EXT].join(",")}
        className="sr-only"
        data-testid="file-input"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }}
      />
    </div>
  );
}
