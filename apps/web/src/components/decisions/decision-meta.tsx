"use client";

import clsx from "clsx";
import { useSyncExternalStore } from "react";
import type { Decision, DecisionAction, DecisionStatus, ReportOutcome, User } from "@/lib/types";
import { TrendGlyph } from "@/components/ui/primitives";

export const ACTION_LABEL: Record<DecisionAction, { en: string; zh: string }> = {
  open_long: { en: "LONG", zh: "開多" },
  open_short: { en: "SHORT", zh: "開空" },
  add: { en: "ADD", zh: "加碼" },
  reduce: { en: "REDUCE", zh: "減碼" },
  close: { en: "CLOSE", zh: "平倉" },
  hold: { en: "HOLD", zh: "續抱" },
  stand_aside: { en: "STAND ASIDE", zh: "觀望" },
};
export const ACTIONS = Object.keys(ACTION_LABEL) as DecisionAction[];

export const STATUS_LABEL: Record<DecisionStatus, { en: string; zh: string; color: string }> = {
  open: { en: "OPEN", zh: "進行中", color: "text-primary" },
  closed: { en: "CLOSED", zh: "已結束", color: "text-ink-muted" },
  invalidated: { en: "INVALIDATED", zh: "已失效", color: "text-semantic-danger" },
};
export const STATUSES = Object.keys(STATUS_LABEL) as DecisionStatus[];

export const TAG_MAX = 8;
export const TAG_LEN_MAX = 24;
export const THESIS_MAX = 2000;

export function ActionBadge({ action }: { action: DecisionAction }) {
  if (action === "open_long" || action === "open_short") {
    const up = action === "open_long";
    return (
      <span className={clsx("badge", up ? "badge-bullish" : "badge-bearish")} title={ACTION_LABEL[action].zh}>
        <TrendGlyph trend={up ? "up" : "down"} />
        {ACTION_LABEL[action].en}
      </span>
    );
  }
  return (
    <span className="badge badge-tag" title={ACTION_LABEL[action].zh}>
      {ACTION_LABEL[action].en}
    </span>
  );
}

export function DecisionStatusBadge({ status }: { status: DecisionStatus }) {
  const s = STATUS_LABEL[status];
  return (
    <span className={clsx("badge bg-transparent", s.color)} title={s.zh}>
      {s.en}
    </span>
  );
}

export function ReviewDueBadge() {
  return (
    <span className="badge bg-transparent text-accent-yellow" title="檢討日已到，決策仍為 OPEN">
      REVIEW DUE
    </span>
  );
}

export function todayTpe(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

const noopSubscribe = () => () => {};

export function useTodayTpe(): string | null {
  return useSyncExternalStore(noopSubscribe, () => todayTpe(), () => null);
}

export function isReviewDue(d: Pick<Decision, "status" | "review_at">, today: string | null): boolean {
  return today != null && d.status === "open" && d.review_at != null && d.review_at <= today;
}

export function canLogDecision(user: User | undefined): boolean {
  return user?.role === "admin" || user?.role === "trader";
}

export function canEditDecision(user: User | undefined, d: Pick<Decision, "created_by">): boolean {
  if (!user) return false;
  return user.role === "admin" || (user.role !== "researcher" && d.created_by?.id === user.id);
}

export function parseTags(raw: string): string[] {
  const seen = new Set<string>();
  for (const t of raw.split(/[,，\s]+/)) {
    const v = t.trim().replace(/^#/, "");
    if (v) seen.add(v);
  }
  return [...seen];
}

export function HitMark({ hit, className }: { hit: boolean | null | undefined; className?: string }) {
  if (hit === true)
    return (
      <span className={clsx("t-data text-market-up", className)} title="命中">
        ✓<span className="sr-only">命中</span>
      </span>
    );
  if (hit === false)
    return (
      <span className={clsx("t-data text-market-down", className)} title="未命中">
        ✕<span className="sr-only">未命中</span>
      </span>
    );
  return (
    <span className={clsx("t-data text-ink-faint", className)} title="無法判定">
      —<span className="sr-only">無法判定</span>
    </span>
  );
}

export function OutcomeState({ outcome }: { outcome: ReportOutcome }) {
  if (outcome.frozen) return <span className="t-data-sm text-ink" title="已到期，價格已定格">[FROZEN]</span>;
  if (!outcome.matured) return <span className="t-data-sm text-accent-yellow" title="未到期，結果為暫時">PROVISIONAL</span>;
  return <span className="t-data-sm text-ink-muted" title="已到期，等待定格價格">[PENDING]</span>;
}
