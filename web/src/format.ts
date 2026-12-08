/** Number formats. The claims checker re-implements these independently in Python. */
export type Fmt = "int" | "d1" | "d2" | "d3" | "pct0" | "pct1" | "aed" | "aedk" | "str" | "aedkabs" | "d1abs";

function num(x: number, places: number): string {
  const body = new Intl.NumberFormat("en-US", { minimumFractionDigits: places, maximumFractionDigits: places }).format(Math.abs(x));
  return (x < 0 && /[1-9]/.test(body) ? "−" : "") + body;
}

export function format(value: number | string, fmt: Fmt): string {
  if (fmt === "str") return String(value);
  // magnitude only, for sentences that say "costs ... more" or "fewer": the sign is in the words
  if (fmt === "aedkabs") return format(Math.abs(Number(value)), "aedk");
  if (fmt === "d1abs") return format(Math.abs(Number(value)), "d1");
  const x = Number(value);
  if (fmt === "int") return num(x, 0);
  if (fmt === "d1" || fmt === "d2" || fmt === "d3") return num(x, Number(fmt[1]));
  if (fmt === "pct0" || fmt === "pct1") return num(Number((x * 100).toPrecision(12)), Number(fmt[3])) + "%";
  const v = Math.abs(x);
  const sign = x < 0 && v >= 0.5 ? "−" : "";
  if (fmt === "aedk" && v >= 999_500) return `${sign}AED ${num(v / 1_000_000, 1)}m`;
  if (fmt === "aedk" && v >= 1000) return `${sign}AED ${num(v / 1000, 0)}k`;
  return `${sign}AED ${num(v, 0)}`;
}
