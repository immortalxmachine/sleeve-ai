import type { ClassScore } from "../types/api";
import { classColor } from "../utils/classes";
import { pct, titleCase } from "../utils/format";

/** Probability distribution across every class returned by the classifier. */
export function ConfidenceBars({ predictions, top, showIds = false, compact = false }: {
  predictions: ClassScore[]; top: string | null; showIds?: boolean; compact?: boolean;
}) {
  const sorted = [...predictions].sort((a, b) => b.confidence - a.confidence);
  return (
    <ul className={compact ? "space-y-2" : "space-y-3.5"} aria-label="Class probabilities">
      {sorted.map((p) => {
        const isTop = p.class_name === top;
        return (
          <li key={p.class_name}>
            <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
              <span className="flex items-center gap-2">
                <span className="size-2.5 rounded-[3px]" style={{ background: classColor(p.class_name) }} aria-hidden />
                <span className={isTop ? "font-semibold text-ink" : "text-ink-2"}>{titleCase(p.class_name)}</span>
                {showIds && p.class_id != null && <span className="font-mono text-[11px] text-faint">id {p.class_id}</span>}
              </span>
              <span className={`num ${isTop ? "font-semibold text-ink" : "text-muted"}`}>{pct(p.confidence)}</span>
            </div>
            <div className={`${compact ? "h-1.5" : "h-2"} overflow-hidden rounded-full bg-sunken`}>
              <div
                className="h-full rounded-full transition-[width] duration-500"
                style={{ width: `${Math.max(p.confidence * 100, 0.5)}%`, background: classColor(p.class_name), opacity: isTop ? 1 : 0.45 }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
