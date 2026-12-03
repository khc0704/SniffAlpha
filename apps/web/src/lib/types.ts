
export type Role = "admin" | "trader" | "researcher";

export interface User {
  id: number;
  username: string;
  display_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface SourceHealth {
  source: string;
  status: "ok" | "error" | "unknown";
  last_ok_at: string | null;
  last_error: string | null;
  latency_ms: number | null;
}

export interface Instrument {
  symbol: string;
  base: string;
  quote: string;
  venue: string;
  market: string;
  asset_class: string;
  status: string;
}

export interface WatchlistItem {
  id: number;
  symbol: string;
  base: string;
  note: string | null;
  added_at: string;
}

export interface BoardRow {
  symbol: string;
  base: string;
  last_price: number | null;
  change_24h_pct: number | null;
  high_24h: number | null;
  low_24h: number | null;
  quote_volume_24h: number | null;
  funding_rate_pct: number | null;
  open_interest_usd: number | null;
  updated_at: string | null;
  sources: string[];
}

export type KlineInterval = "15m" | "1h" | "4h" | "1d";

export interface Kline {
  t: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export interface MarketOverview {
  fear_greed: { value: number; label: string; as_of: string } | null;
  btc_dominance_pct: number | null;
  total_mcap_usd: number | null;
  total_mcap_change_24h_pct: number | null;
  stablecoin_mcap_usd: number | null;
  as_of: string | null;
}

export type EvidenceUnit = "USDT" | "USD" | "%" | "ratio" | "index" | "count" | "text" | "z" | "date";

export interface Evidence {
  id: string;
  group: string;
  label: string;
  value: number | string | null;
  unit: EvidenceUnit | string;
  source: string;
  as_of: string | null;
  observed_at: string | null;
  meta: Record<string, unknown>;
}

export interface Snapshot {
  id: number;
  scope: "coin" | "market";
  symbol: string | null;
  created_at: string;
  evidence: Evidence[];
  errors: { source: string; message: string }[];
}

export interface Position {
  id: number;
  symbol: string;
  side: "long" | "short";
  weight_pct: number;
  entry_price: number | null;
  leverage: number | null;
  note: string | null;
  updated_at: string;
}

export type ProviderName = "mock" | "gemini" | "anthropic" | "openai";

export interface LlmStatus {
  default_provider: ProviderName | string;
  providers: {
    provider: ProviderName | string;
    available: boolean;
    key_source: "user" | "org" | "env" | null;
    model: string;
  }[];
}

export interface LlmCredential {
  id: number;
  scope: "user" | "org";
  provider: ProviderName | string;
  key_last4: string;
  created_at: string;
  created_by: string;
}

export type ReportType = "coin_deep_dive" | "daily_brief";
export type ReportStatus = "queued" | "running" | "completed" | "failed";
export type Direction = "bullish" | "bearish" | "neutral";
export type Confidence = "low" | "medium" | "high";
export type Rating = "useful" | "not_useful" | "adopted";

export interface ReportSummary {
  id: number;
  type: ReportType;
  symbol: string | null;
  status: ReportStatus;
  title: string | null;
  direction: Direction | null;
  confidence: Confidence | null;
  provider: string;
  model: string;
  created_at: string;
  created_by: string | { id: number; username: string };
}

export interface ReportStep {
  name: string;
  kind: "snapshot" | "skill" | "synthesis" | "validation";
  status: "pending" | "running" | "ok" | "error" | "skipped";
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
}

export interface EvidenceRef {
  evidence_ids: string[];
}

export interface ReportOutput {
  title: string;
  summary: string;
  direction: Direction;
  confidence: Confidence;
  confidence_reason: string;
  horizon: "intraday" | "swing" | "position";
  key_evidence: ({ claim: string } & EvidenceRef)[];
  cross_validation: ({
    signal: string;
    direction: Direction;
    agrees: boolean | null;
    note: string;
  } & EvidenceRef)[];
  counter_arguments: ({ point: string } & EvidenceRef)[];
  scenarios: ({ name: string; trigger: string; implication: string } & EvidenceRef)[];
  invalidation: ({ condition: string } & EvidenceRef)[];
  portfolio_impact: { summary: string; items: { symbol: string; note: string }[] } | null;
  sections: ({ heading: string; body_md: string } & EvidenceRef)[];
  disclaimer: string;
}

export interface ReportValidation {
  passed: boolean;
  numbers_total: number;
  numbers_traced: number;
  untraced: string[];
  unknown_evidence_ids: string[];
  warnings?: { kind: "direction" | "news_number" | "wording" | (string & {}); token: string; message: string }[];
}

export interface Report {
  id: number;
  type: ReportType;
  symbol: string | null;
  status: ReportStatus;
  error: string | null;
  provider: string;
  model: string;
  is_mock: boolean;
  created_by: { id: number; username: string };
  created_at: string;
  completed_at: string | null;
  snapshot_id: number | null;
  agent: string;
  agent_version: string;
  skill_versions: Record<string, string>;
  steps: ReportStep[];
  output: ReportOutput | null;
  validation: ReportValidation | null;
  evidence: Evidence[];
  feedback: {
    useful: number;
    not_useful: number;
    adopted: number;
    mine: Rating | null;
  };
}

export type DecisionAction = "open_long" | "open_short" | "add" | "reduce" | "close" | "hold" | "stand_aside";
export type DecisionStatus = "open" | "closed" | "invalidated";

export interface DecisionInput {
  symbol: string;
  action: DecisionAction;
  report_id: number | null;
  thesis: string;
  invalidation: string | null;
  review_at: string | null;
  tags: string[];
}

export interface DecisionPatch {
  status?: DecisionStatus;
  outcome_note?: string | null;
  review_at?: string | null;
  invalidation?: string | null;
}

export interface ReportOutcome {
  direction: Direction;
  hit: boolean | null;
  ret_since_pct: number | null;
  frozen: boolean;
  matured: boolean;
}

export interface Decision {
  id: number;
  symbol: string;
  action: DecisionAction;
  report_id: number | null;
  report_title: string | null;
  report_direction: Direction | null;
  thesis: string;
  invalidation: string | null;
  review_at: string | null;
  tags: string[];
  price_at_decision: number | null;
  price_now: number | null;
  ret_since_pct: number | null;
  status: DecisionStatus;
  outcome_note: string | null;
  report_outcome?: ReportOutcome | null;
  created_by: { id: number; username: string };
  created_at: string;
  updated_at: string;
}

export type RadarSeverity = "high" | "medium" | "low";

export interface RadarEvidence {
  id: string;
  label: string;
  value: number | string | null;
  unit: string;
}

export interface RadarEvent {
  id: string;
  signal: string;
  title: string;
  symbol: string | null;
  severity: RadarSeverity;
  direction_hint: Direction | null;
  detail: string;
  evidence: RadarEvidence[];
  observed_at: string;
  first_seen_at?: string | null;
}

export interface Radar {
  as_of: string;
  scanned: string[];
  errors: { symbol: string; message: string }[];
  events: RadarEvent[];
}
