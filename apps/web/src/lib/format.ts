// Number / time formatting. All numeric output is meant to be rendered in a `t-data*` (mono + tnum) element.

export const DASH = "—";
const MINUS = "−"; // typographic minus, DESIGN.md: `+` / `−`

function isNum(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** Price with sensible precision: large prices 2dp, small prices up to 6 significant digits. */
export function fmtPrice(v: number | null | undefined): string {
  if (!isNum(v)) return DASH;
  const abs = Math.abs(v);
  let maxFrac: number;
  if (abs >= 1000) maxFrac = 2;
  else if (abs >= 1) maxFrac = 4;
  else if (abs === 0) maxFrac = 2;
  else maxFrac = Math.min(10, Math.max(4, 5 - Math.floor(Math.log10(abs))));
  return v.toLocaleString("en-US", {
    minimumFractionDigits: abs >= 1000 ? 2 : Math.min(2, maxFrac),
    maximumFractionDigits: maxFrac,
  });
}

/** Plain number with fixed decimals and thousands separators. */
export function fmtNum(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return DASH;
  return v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace("-", MINUS);
}

/** Signed percent, e.g. `+2.41%` / `−0.35%`. */
export function fmtSignedPct(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return DASH;
  const sign = v > 0 ? "+" : v < 0 ? MINUS : "";
  return `${sign}${Math.abs(v).toFixed(digits)}%`;
}

/** Percent without forced sign. */
export function fmtPct(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return DASH;
  return `${v < 0 ? MINUS : ""}${Math.abs(v).toFixed(digits)}%`;
}

/** Compact currency: $1.23B, $4.50T. */
export function fmtCompactUsd(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return DASH;
  const abs = Math.abs(v);
  const sign = v < 0 ? MINUS : "";
  const units: [number, string][] = [
    [1e12, "T"],
    [1e9, "B"],
    [1e6, "M"],
    [1e3, "K"],
  ];
  for (const [n, u] of units) {
    if (abs >= n) return `${sign}$${(abs / n).toFixed(digits)}${u}`;
  }
  return `${sign}$${abs.toFixed(digits)}`;
}

export type Trend = "up" | "down" | "flat";

export function trendOf(v: number | null | undefined): Trend {
  if (!isNum(v) || v === 0) return "flat";
  return v > 0 ? "up" : "down";
}

export function trendArrow(t: Trend): string {
  return t === "up" ? "▲" : t === "down" ? "▼" : "◆";
}

/** Evidence value with its unit (CONTRACTS §3.5 units). */
export function fmtEvidenceValue(value: number | string | null, unit: string): string {
  if (value === null || value === undefined || value === "") return DASH;
  if (typeof value === "string") return value;
  switch (unit) {
    case "%":
      return fmtPct(value, Math.abs(value) < 0.1 ? 4 : 2);
    case "USDT":
      return fmtPrice(value);
    case "USD":
      return Math.abs(value) >= 1e6 ? fmtCompactUsd(value) : `$${fmtNum(value, 2)}`;
    case "ratio":
      return fmtNum(value, Math.abs(value) < 10 ? 3 : 2);
    case "index":
    case "z":
      return fmtNum(value, 2);
    case "count":
      return fmtNum(value, 0);
    default:
      return String(value);
  }
}

/** Unit suffix to show next to a formatted value (when not already implied by the format). */
export function unitSuffix(unit: string): string {
  if (unit === "%" || unit === "USD" || unit === "text" || unit === "date") return "";
  return unit;
}

const TZ_TPE = "Asia/Taipei";

export function fmtDateTime(iso: string | null | undefined, tz: "utc" | "tpe" = "tpe"): string {
  if (!iso) return DASH;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return DASH;
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz === "utc" ? "UTC" : TZ_TPE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(d);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  const hour = get("hour") === "24" ? "00" : get("hour");
  return `${get("year")}-${get("month")}-${get("day")} ${hour}:${get("minute")}`;
}

export function fmtClock(d: Date, tz: "utc" | "tpe"): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: tz === "utc" ? "UTC" : TZ_TPE,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(d);
}

/** "3 分鐘前" style relative time. */
export function fmtAgo(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return DASH;
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return DASH;
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 60) return `${s} 秒前`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m} 分鐘前`;
  const h = Math.round(m / 60);
  if (h < 48) return `${h} 小時前`;
  return `${Math.round(h / 24)} 天前`;
}
