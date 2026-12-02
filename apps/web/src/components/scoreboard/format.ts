import { DASH } from "@/lib/format";
import { MIN_SAMPLE, type Horizon } from "./types";

export const HORIZON_LABEL: Record<Horizon, { en: string; zh: string }> = {
  intraday: { en: "INTRADAY", zh: "日內" },
  swing: { en: "SWING", zh: "波段" },
  position: { en: "POSITION", zh: "中長線" },
};

export function fmtRate(rate: number | null | undefined): string {
  if (rate === null || rate === undefined || !Number.isFinite(rate)) return DASH;
  return `${(rate * 100).toFixed(1)}%`;
}

export function isLowSample(denominator: number) {
  return denominator < MIN_SAMPLE;
}

export function remainingHours(createdAt: string, horizonHours: number, asOf: string): number | null {
  const created = Date.parse(createdAt);
  const now = Date.parse(asOf);
  if (Number.isNaN(created) || Number.isNaN(now)) return null;
  return Math.max(0, (created + horizonHours * 3_600_000 - now) / 3_600_000);
}

export function fmtRemaining(hours: number | null): string {
  if (hours === null) return DASH;
  if (hours < 1) return "剩 <1 小時";
  if (hours < 48) return `剩 ${Math.floor(hours)} 小時`;
  const days = Math.floor(hours / 24);
  const rest = Math.floor(hours - days * 24);
  return rest ? `剩 ${days} 天 ${rest} 小時` : `剩 ${days} 天`;
}
