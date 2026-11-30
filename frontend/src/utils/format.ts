export const pct = (v: number | null | undefined, digits = 1) =>
  v == null ? "—" : `${(v * 100).toFixed(digits)}%`;

export const ms = (v: number | null | undefined) =>
  v == null ? "—" : v >= 1000 ? `${(v / 1000).toFixed(2)} s` : `${Math.round(v)} ms`;

export const titleCase = (s: string | null | undefined) =>
  !s ? "—" : s.charAt(0).toUpperCase() + s.slice(1);

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function relative(iso: string | null | undefined): string {
  if (!iso) return "—";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 45) return "just now";
  if (diff < 3600) return `${Math.round(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)} h ago`;
  return dateTime(iso);
}

export const bytes = (n: number) =>
  n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`;

/** Gap between the top class and the runner-up, in probability points. */
export function margin(preds: { confidence: number }[]): number | null {
  if (preds.length < 2) return null;
  const sorted = [...preds].sort((a, b) => b.confidence - a.confidence);
  return sorted[0].confidence - sorted[1].confidence;
}

/** "v3" for numeric Roboflow versions, the raw label otherwise (e.g. "local"). */
export const versionLabel = (v: string | null | undefined) =>
  !v ? "—" : /^\d+$/.test(v) ? `v${v}` : v;

/** "facebook/dinov2-base" -> "dinov2-base". */
export const shortName = (id: string | null | undefined) =>
  !id ? "—" : id.split("/").pop() || id;
