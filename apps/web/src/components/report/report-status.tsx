import clsx from "clsx";
import type { ReportStatus } from "@/lib/types";

const MAP: Record<ReportStatus, { text: string; cls: string }> = {
  queued: { text: "[QUEUED]", cls: "text-accent-yellow" },
  running: { text: "[RUNNING]", cls: "text-accent-magenta" },
  completed: { text: "[DONE]", cls: "text-semantic-success" },
  failed: { text: "[FAILED]", cls: "text-semantic-danger" },
};

export function ReportStatusTag({ status, className }: { status: ReportStatus; className?: string }) {
  const m = MAP[status] ?? { text: `[${String(status).toUpperCase()}]`, cls: "text-ink-muted" };
  return <span className={clsx("t-data-sm whitespace-nowrap", m.cls, className)}>{m.text}</span>;
}

export const REPORT_TYPE_LABEL: Record<string, string> = {
  coin_deep_dive: "單幣深度報告",
  daily_brief: "每日晨報",
};

export const HORIZON_LABEL: Record<string, string> = {
  intraday: "INTRADAY 日內",
  swing: "SWING 數日至兩週",
  position: "POSITION 數週以上",
};
