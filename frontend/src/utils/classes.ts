/** Stable annotation colours per class; unknown classes fall back to a neutral tone. */
const COLORS: Record<string, string> = {
  cap: "var(--color-cls-cap)",
  dolman: "var(--color-cls-dolman)",
  kimono: "var(--color-cls-kimono)",
};
const HEX: Record<string, string> = { cap: "#b4532a", dolman: "#3b5bdb", kimono: "#0f766e" };

export const classColor = (name: string | null | undefined) =>
  (name && COLORS[name.toLowerCase()]) || "var(--color-cls-other)";

export const classHex = (name: string | null | undefined) =>
  (name && HEX[name.toLowerCase()]) || "#6b6f76";

export const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const ACCEPTED_EXT = [".jpg", ".jpeg", ".png", ".webp"];
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

export function validateFile(file: File): string | null {
  const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ACCEPTED_TYPES.includes(file.type) && !ACCEPTED_EXT.includes(ext))
    return `“${file.name}” is not a supported image. Use JPG, JPEG, PNG or WEBP.`;
  if (file.size === 0) return "That file is empty.";
  if (file.size > MAX_UPLOAD_BYTES) return `That file is ${(file.size / 1048576).toFixed(1)} MB. The limit is 10 MB.`;
  return null;
}
