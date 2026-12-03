"use client";

import * as Tooltip from "@radix-ui/react-tooltip";
import clsx from "clsx";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { errorMessage } from "@/lib/api";
import { fmtClock, fmtEvidenceValue, unitSuffix } from "@/lib/format";
import { useRadar } from "@/lib/queries";
import type { Direction, Radar, RadarEvent, RadarEvidence, RadarSeverity } from "@/lib/types";
import { ErrorState, Panel, Skeleton, TrendGlyph } from "@/components/ui/primitives";

const SEVERITY: Record<RadarSeverity, { label: string; color: string; zh: string }> = {
  high: { label: "HIGH", color: "text-semantic-danger", zh: "高" },
  medium: { label: "MED", color: "text-accent-yellow", zh: "中" },
  low: { label: "LOW", color: "text-ink-muted", zh: "低" },
};

const HINT: Record<Direction, { text: string; trend: "up" | "down" | "flat"; color: string }> = {
  bullish: { text: "偏多", trend: "up", color: "text-market-up" },
  bearish: { text: "偏空", trend: "down", color: "text-market-down" },
  neutral: { text: "中性", trend: "flat", color: "text-ink-muted" },
};

export const RADAR_DISCLAIMER = "雷達只標示異常，不是交易訊號。";

function SeverityBadge({ severity }: { severity: RadarSeverity }) {
  const s = SEVERITY[severity];
  return (
    <span className={clsx("badge w-[52px] justify-center bg-transparent", s.color)} title={`嚴重度：${s.zh}`}>
      {s.label}
    </span>
  );
}

function HintBadge({ hint }: { hint: Direction | null }) {
  if (!hint) return null;
  const h = HINT[hint];
  return (
    <span
      className={clsx("badge bg-transparent px-xs py-0 text-[11px] leading-[16px]", h.color)}
      title="這類異常通常意味的風險方向，不是交易建議"
    >
      <TrendGlyph trend={h.trend} />
      <span className="zh">風險方向：{h.text}</span>
    </span>
  );
}

function evidenceValueText(e: RadarEvidence) {
  const suffix = unitSuffix(e.unit);
  return `${fmtEvidenceValue(e.value, e.unit)}${suffix ? ` ${suffix}` : ""}`;
}

function EvidenceDetail({ e }: { e: RadarEvidence }) {
  return (
    <div className="flex flex-col gap-xxs">
      <span className="t-data-sm text-primary">{e.id}</span>
      <span className="t-body-sm text-ink">{e.label}</span>
      <span className={clsx(typeof e.value === "string" ? "t-body-sm" : "t-data", "break-words text-ink")}>{evidenceValueText(e)}</span>
    </div>
  );
}

function RadarEvidenceChip({
  e,
  expanded,
  controls,
  onToggle,
}: {
  e: RadarEvidence;
  expanded: boolean;
  controls: string;
  onToggle: () => void;
}) {
  return (
    <Tooltip.Root delayDuration={120}>
      <Tooltip.Trigger asChild>
        <button
          type="button"
          className={clsx("evidence-chip cursor-pointer", expanded && "shadow-[inset_0_0_0_1px_var(--color-primary)]")}
          aria-expanded={expanded}
          aria-controls={controls}
          aria-label={`證據 ${e.id}：${e.label} ${evidenceValueText(e)}`}
          onClick={(ev) => {
            ev.stopPropagation();
            onToggle();
          }}
        >
          {e.id}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="top"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-w-[300px] rounded-sm border border-hairline-strong bg-surface-3 px-md py-sm shadow-[var(--shadow-level-3)]"
        >
          <EvidenceDetail e={e} />
          <Tooltip.Arrow className="fill-[var(--color-hairline-strong)]" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

function Persistence({ event }: { event: RadarEvent }) {
  if (!event.first_seen_at) return null;
  const first = new Date(event.first_seen_at);
  if (Number.isNaN(first.getTime())) return null;
  const diffMs = new Date(event.observed_at).getTime() - first.getTime();
  return (
    <p className="t-data-sm text-ink-muted">
      <span className="zh">首次</span> {fmtClock(first, "tpe").slice(0, 5)} TPE
      {diffMs > 3_600_000 && (
        <>
          {" · "}
          <span className="zh">持續</span> <span className="text-ink">{Math.floor(diffMs / 3_600_000)}h</span>
        </>
      )}
    </p>
  );
}

function EventRow({ event, linkable }: { event: RadarEvent; linkable: boolean }) {
  const router = useRouter();
  const href = linkable && event.symbol ? `/coins/${event.symbol}` : null;
  const [openId, setOpenId] = useState<string | null>(null);
  const detailId = useId();
  const shown = event.evidence.find((e) => e.id === openId);
  return (
    <li
      className={clsx(
        "grid grid-cols-[auto_1fr] gap-x-md gap-y-xs border-b border-hairline px-lg py-md last:border-b-0 md:grid-cols-[52px_110px_minmax(0,1fr)_auto] md:items-start",
        href && "cursor-pointer transition-colors hover:bg-surface-2",
      )}
      onClick={href ? () => router.push(href) : undefined}
    >
      <span className="md:pt-[2px]">
        <SeverityBadge severity={event.severity} />
      </span>
      <span className="flex items-center gap-sm md:pt-[1px]">
        {event.symbol ? (
          <span className="ticker-chip">{event.symbol}</span>
        ) : (
          <span className="ticker-chip text-ink-muted">MARKET</span>
        )}
        <span className="md:hidden">
          <HintBadge hint={event.direction_hint} />
        </span>
      </span>
      <div className="col-span-2 flex min-w-0 flex-col gap-xxs md:col-span-1">
        {href ? (
          <Link href={href} className="t-body text-ink no-underline hover:text-primary" onClick={(e) => e.stopPropagation()}>
            {event.title}
          </Link>
        ) : (
          <span className="t-body text-ink">{event.title}</span>
        )}
        <p className="t-body-sm break-words text-ink-muted">{event.detail}</p>
        <Persistence event={event} />
      </div>
      <div className="col-span-2 flex flex-wrap items-center gap-xs md:col-span-1 md:max-w-[340px] md:justify-end md:pt-[3px]">
        <span className="max-md:hidden">
          <HintBadge hint={event.direction_hint} />
        </span>
        {event.evidence.map((e) => (
          <RadarEvidenceChip
            key={e.id}
            e={e}
            expanded={openId === e.id}
            controls={detailId}
            onToggle={() => setOpenId((cur) => (cur === e.id ? null : e.id))}
          />
        ))}
        {shown && (
          <div
            id={detailId}
            role="region"
            aria-label={`證據 ${shown.id}`}
            className="basis-full cursor-auto rounded-xs border border-hairline-strong bg-surface-2 px-sm py-xs text-left"
            onClick={(ev) => ev.stopPropagation()}
          >
            <EvidenceDetail e={shown} />
          </div>
        )}
      </div>
    </li>
  );
}

function ErrorLines({ errors }: { errors: Radar["errors"] }) {
  if (errors.length === 0) return null;
  return (
    <ul className="t-data-sm flex flex-col gap-xxs pt-sm" aria-label="掃描失敗">
      {errors.map((e) => (
        <li key={e.symbol} className="break-words text-ink-muted">
          <span className="text-semantic-danger">[ERROR]</span> {e.symbol} — {e.message}
        </li>
      ))}
    </ul>
  );
}

export function RadarPanel({ symbol, className }: { symbol?: string; className?: string }) {
  const q = useRadar(symbol ? [symbol] : undefined);
  const coinScope = Boolean(symbol);
  const data = q.data;
  const hasHigh = data?.events.some((e) => e.severity === "high") ?? false;

  if (coinScope && (q.isPending || (data && data.events.length === 0 && data.errors.length === 0))) return null;

  const meta = data ? (
    <span className="t-data-sm text-ink-muted" title={data.scanned.join(", ")}>
      {q.isError && <span className="mr-sm text-accent-yellow" title="最近一次更新失敗，顯示上次結果">[STALE]</span>}
      SCANNED <span className="text-ink">{data.scanned.length}</span> · {fmtClock(new Date(data.as_of), "tpe")} TPE
    </span>
  ) : null;

  const failed = new Set(data?.errors.map((e) => e.symbol));
  const okCount = data ? data.scanned.filter((s) => !failed.has(s)).length : 0;
  const allFailed = data ? data.errors.length > 0 && okCount === 0 : false;

  return (
    <Panel
      title="RADAR 事件雷達"
      actions={meta}
      aria-label="事件雷達"
      className={clsx(hasHigh && "[--frame-border:var(--color-semantic-danger)]", className)}
    >
      {!data ? (
        q.isPending ? (
          <div className="flex flex-col gap-sm" aria-busy="true">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : (
          <ErrorState compact message="無法取得事件雷達。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        )
      ) : data.events.length > 0 ? (
        <ul className="-mx-lg flex flex-col border-y border-hairline" aria-label="雷達事件">
          {data.events.map((e) => (
            <EventRow key={e.id} event={e} linkable={!coinScope} />
          ))}
        </ul>
      ) : allFailed ? null : (
        <p className="t-label py-xs text-semantic-success">
          <span>{"//"}</span> ALL CLEAR —{" "}
          <span className="zh">
            {coinScope ? "此幣目前沒有異常訊號" : data.errors.length > 0 ? "其餘幣種目前沒有異常訊號" : "觀察清單目前沒有異常訊號"}
          </span>
        </p>
      )}
      {data && <ErrorLines errors={data.errors} />}
      <p className="t-caption pt-md text-ink-muted">{RADAR_DISCLAIMER}</p>
    </Panel>
  );
}
