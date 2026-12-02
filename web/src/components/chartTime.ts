// Shared bits for the campaign charts, which share one time axis.

/** "2026-03-02" as a local date (no timezone shift). */
export const day = (iso: string) => new Date(`${iso}T00:00:00`);

/** A local date back to "2026-03-02" (toISOString would shift it into UTC). */
export const isoDay = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export const shortDate = (d: Date) => d.toLocaleDateString("en-US", { month: "short", day: "numeric" });

/** Every day from the first to the last date given, so both charts line up. */
export function dayRange(isoDates: string[]): Date[] {
  if (isoDates.length === 0) return [];
  const sorted = [...isoDates].sort();
  const out: Date[] = [];
  for (let d = day(sorted[0]); d <= day(sorted[sorted.length - 1]); d = new Date(d.getTime() + 86_400_000)) {
    out.push(d);
  }
  return out;
}
