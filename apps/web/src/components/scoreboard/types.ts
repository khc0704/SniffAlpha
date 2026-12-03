import type { Confidence, Direction } from "@/lib/types";

export type Horizon = "intraday" | "swing" | "position";

export interface Bucket {
  directional: number;
  matured: number;
  hits: number;
  hit_rate: number | null;
}

export interface ScoreItem {
  report_id: number;
  symbol: string;
  created_at: string;
  provider: string;
  model: string;
  is_mock: boolean;
  direction: Direction | null;
  confidence: Confidence | null;
  horizon: Horizon | null;
  horizon_hours: number | null;
  price_at_report: number | null;
  price_now: number | null;
  ret_since_pct: number | null;
  matured: boolean;
  hit: boolean | null;
  maturity_at: string | null;
  price_at_maturity: number | null;
  frozen: boolean;
  decision_count: number;
}

export interface ScoreSummary {
  total: number;
  directional: number;
  matured: number;
  hits: number;
  hit_rate: number | null;
  provisional_hits: number;
  provisional_hit_rate: number | null;
  by_confidence: Record<Confidence, Bucket>;
  by_provider: Record<string, Bucket>;
}

export interface Scoreboard {
  as_of: string;
  summary: ScoreSummary;
  items: ScoreItem[];
}

export const DAY_OPTIONS = [7, 30, 90] as const;
export type Days = (typeof DAY_OPTIONS)[number];

export interface ScoreboardFilters {
  days: Days;
  symbol: string;
  provider: string;
  includeMock: boolean;
}

export const MIN_SAMPLE = 5;
