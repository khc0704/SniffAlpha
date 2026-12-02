"use client";

import * as Tooltip from "@radix-ui/react-tooltip";
import clsx from "clsx";
import type { ReactNode } from "react";
import { fmtDateTime, fmtEvidenceValue, unitSuffix } from "@/lib/format";
import type { Evidence } from "@/lib/types";

export const GROUP_LABEL: Record<string, string> = {
  price: "PRICE 價格結構",
  deriv: "DERIV 衍生品與槓桿",
  cross: "CROSS 跨市場",
  options: "OPTIONS 選擇權",
  market: "MARKET 市場情緒與總經",
  news: "NEWS 消息面",
  portfolio: "PORTFOLIO 持倉",
};

export const GROUP_ORDER = ["price", "deriv", "cross", "options", "market", "news", "portfolio"];

export function groupOf(e: Evidence): string {
  const group = e.group || e.id.split(".")[0];
  const [prefix, second] = e.id.split(".");
  if (second === group && !GROUP_ORDER.includes(prefix)) return `${prefix}.${group}`;
  return group;
}

export function groupLabel(key: string): string {
  const [a, b] = key.split(".");
  if (b) return `${a.toUpperCase()} · ${GROUP_LABEL[b] ?? b.toUpperCase()}`;
  return GROUP_LABEL[a] ?? a.toUpperCase();
}

function groupRank(key: string): number {
  const base = key.includes(".") ? key.split(".")[1] : key;
  const i = GROUP_ORDER.indexOf(base);
  return i === -1 ? 99 : i;
}

export function groupEvidence(evidence: Evidence[]): [string, Evidence[]][] {
  const map = new Map<string, Evidence[]>();
  for (const e of evidence) {
    const g = groupOf(e);
    if (!map.has(g)) map.set(g, []);
    map.get(g)!.push(e);
  }
  return [...map.entries()].sort((a, b) => groupRank(a[0]) - groupRank(b[0]) || a[0].localeCompare(b[0]));
}

export function evidenceDomId(id: string) {
  return `ev-${id.replace(/[^a-zA-Z0-9_-]/g, "_")}`;
}

function metaString(meta: Record<string, unknown>, key: string): string | null {
  const v = meta?.[key];
  return typeof v === "string" && v ? v : null;
}

export function EvidenceValue({ e }: { e: Evidence }) {
  if (e.group === "news" || e.id.includes("news.item_")) {
    const raw = metaString(e.meta, "url");
    const url = raw && /^https?:\/\//i.test(raw) ? raw : null;
    const title = typeof e.value === "string" ? e.value : String(e.value ?? "—");
    return url ? (
      <a href={url} target="_blank" rel="noopener noreferrer" className="t-body-sm break-words">
        {title}
        <span className="sr-only">（另開新視窗）</span> ↗
      </a>
    ) : (
      <span className="t-body-sm break-words text-ink">{title}</span>
    );
  }
  const suffix = unitSuffix(e.unit);
  return (
    <span className="t-data whitespace-nowrap text-ink">
      {fmtEvidenceValue(e.value, e.unit)}
      {suffix && typeof e.value === "number" && <span className="t-data-sm ml-xs text-ink-muted">{suffix}</span>}
    </span>
  );
}

export function EvidenceChip({
  id,
  evidence,
  onSelect,
}: {
  id: string;
  evidence?: Evidence;
  onSelect?: (id: string) => void;
}) {
  const chip = (
    <button
      type="button"
      className={clsx("evidence-chip", !evidence && "is-unknown")}
      onClick={() => onSelect?.(id)}
      aria-label={
        evidence
          ? `證據 ${id}：${evidence.label} ${fmtEvidenceValue(evidence.value, evidence.unit)} ${unitSuffix(evidence.unit)}`
          : `證據 ${id}（快照中找不到）`
      }
    >
      {id}
    </button>
  );
  return (
    <Tooltip.Root delayDuration={120}>
      <Tooltip.Trigger asChild>{chip}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="top"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-w-[320px] rounded-sm border border-hairline-strong bg-surface-3 px-md py-sm shadow-[var(--shadow-level-3)]"
        >
          {evidence ? (
            <div className="flex flex-col gap-xxs">
              <span className="t-data-sm text-primary">{evidence.id}</span>
              <span className="t-body-sm text-ink">{evidence.label}</span>
              <EvidenceValue e={evidence} />
              <span className="t-caption text-ink-muted">
                {evidence.source} · {fmtDateTime(evidence.as_of)} TPE
              </span>
            </div>
          ) : (
            <span className="t-body-sm text-semantic-warning">[UNKNOWN] 快照中沒有這個證據編號</span>
          )}
          <Tooltip.Arrow className="fill-[var(--color-hairline-strong)]" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

export function EvidenceChips({
  ids,
  index,
  onSelect,
  className,
}: {
  ids: string[] | undefined;
  index: Map<string, Evidence>;
  onSelect?: (id: string) => void;
  className?: string;
}) {
  if (!ids || ids.length === 0) return null;
  return (
    <span className={clsx("inline-flex flex-wrap gap-xs align-middle", className)}>
      {ids.map((id) => (
        <EvidenceChip key={id} id={id} evidence={index.get(id)} onSelect={onSelect} />
      ))}
    </span>
  );
}

export function TooltipProvider({ children }: { children: ReactNode }) {
  return <Tooltip.Provider delayDuration={120}>{children}</Tooltip.Provider>;
}

export function EvidenceRows({
  items,
  highlight,
  domIds = false,
  columns = false,
}: {
  items: Evidence[];
  highlight?: { id: string; n: number } | null;
  domIds?: boolean;
  columns?: boolean;
}) {
  return (
    <ul className={clsx(columns ? "gap-x-xl md:columns-2 xl:columns-3" : "flex flex-col")}>
      {items.map((e) => {
        const isNews = e.group === "news" || e.id.includes("news.item_");
        const published = isNews ? metaString(e.meta, "published_at") : null;
        const newsSource = isNews ? metaString(e.meta, "source") : null;
        const hl = highlight?.id === e.id;
        return (
          <li
            key={hl ? `${e.id}-${highlight?.n}` : e.id}
            id={domIds ? evidenceDomId(e.id) : undefined}
            className={clsx(
              "flex scroll-mt-[96px] break-inside-avoid flex-col gap-xxs border-b border-hairline px-xs py-sm",
              !columns && "last:border-b-0",
              hl && "evidence-highlight",
            )}
          >
            <div className="flex items-start justify-between gap-md">
              <div className="flex min-w-0 flex-col gap-xxs">
                <span className="t-data-sm break-all text-primary">{e.id}</span>
                <span className="t-body-sm text-ink-muted">{e.label}</span>
              </div>
              {!isNews && (
                <div className="flex-none text-right">
                  <EvidenceValue e={e} />
                </div>
              )}
            </div>
            {isNews && <EvidenceValue e={e} />}
            <span className="t-caption text-ink-muted">
              {newsSource ?? e.source} · {fmtDateTime(published ?? e.as_of)} TPE
            </span>
          </li>
        );
      })}
    </ul>
  );
}
