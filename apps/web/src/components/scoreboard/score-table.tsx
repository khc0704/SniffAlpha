"use client";

import * as Tooltip from "@radix-ui/react-tooltip";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { DASH, fmtDateTime, fmtNum, fmtPrice } from "@/lib/format";
import { Change, ConfidenceBadge, DirectionBadge } from "@/components/ui/primitives";
import { HORIZON_LABEL, fmtRemaining, maturityOf, remainingHours } from "./format";
import type { ScoreItem } from "./types";

function HitMark({ hit }: { hit: boolean | null }) {
  if (hit === true)
    return (
      <span className="t-data text-market-up" aria-label="命中">
        ✓
      </span>
    );
  if (hit === false)
    return (
      <span className="t-data text-market-down" aria-label="未命中">
        ✕
      </span>
    );
  return (
    <span className="t-data text-ink-faint" aria-label="不計分">
      {DASH}
    </span>
  );
}

const PENDING_NOTE = "到期 K 線尚未收盤或抓取失敗，暫用現價";
const FROZEN_NOTE = "報告後漲跌與命中以到期定格價（包含到期時間那根 1h K 線的收盤價）計算";

function FrozenTag() {
  return <span className="t-data-sm text-primary">[FROZEN]</span>;
}

function PendingTag() {
  return (
    <Tooltip.Root delayDuration={120}>
      <Tooltip.Trigger asChild>
        <button
          type="button"
          className="t-data-sm cursor-help text-accent-yellow underline decoration-dotted underline-offset-2"
        >
          [PENDING]
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="top"
          sideOffset={6}
          collisionPadding={12}
          className="t-body-sm z-50 max-w-[320px] rounded-sm border border-hairline-strong bg-surface-3 px-md py-sm text-ink shadow-[var(--shadow-level-3)]"
        >
          {PENDING_NOTE}
          <Tooltip.Arrow className="fill-[var(--color-hairline-strong)]" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

function PendingText() {
  return (
    <span className="t-data-sm text-accent-yellow" title={PENDING_NOTE}>
      [PENDING]<span className="sr-only">：{PENDING_NOTE}</span>
    </span>
  );
}

function StatusCell({ item, asOf }: { item: ScoreItem; asOf: string }) {
  const due = maturityOf(item);
  if (!due) return <span className="t-data-sm text-ink-muted">{DASH}</span>;
  return (
    <span className="flex flex-col gap-xxs py-xs leading-tight">
      {item.matured ? (
        <span className="flex items-baseline gap-sm">
          <span className="t-data-sm text-ink">MATURED</span>
          {item.frozen ? <FrozenTag /> : <PendingTag />}
        </span>
      ) : (
        <span className="flex items-baseline gap-sm">
          <span className="t-data-sm text-accent-yellow">PROVISIONAL</span>
          <span className="t-caption text-ink-muted">{fmtRemaining(remainingHours(due, asOf))}</span>
        </span>
      )}
      <span className="t-caption text-ink-muted">到期 {fmtDateTime(due)} TPE</span>
    </span>
  );
}

function MobileStatus({ item }: { item: ScoreItem }) {
  const due = maturityOf(item);
  if (!due) return <span className="t-data-sm text-ink-muted">{DASH}</span>;
  if (item.matured) return item.frozen ? <FrozenTag /> : <PendingText />;
  return (
    <span className="flex items-baseline gap-sm">
      <span className="t-data-sm text-accent-yellow">PROVISIONAL</span>
      <span className="t-caption text-ink-muted">到期 {fmtDateTime(due).slice(5)}</span>
    </span>
  );
}

function PriceCell({ item }: { item: ScoreItem }) {
  if (!item.frozen) return <>{fmtPrice(item.price_now)}</>;
  return (
    <span className="flex flex-col items-end gap-xxs py-xs leading-tight">
      <span>
        <span className="t-caption text-ink-muted">定格價 </span>
        {fmtPrice(item.price_at_maturity)}
      </span>
      <span className="t-data-sm text-ink-muted">
        <span className="t-caption">現價 </span>
        {fmtPrice(item.price_now)}
      </span>
    </span>
  );
}

function priceLabel(item: ScoreItem) {
  return item.frozen
    ? `定格價 ${fmtPrice(item.price_at_maturity)} USDT，現價 ${fmtPrice(item.price_now)} USDT`
    : `現價 ${fmtPrice(item.price_now)} USDT`;
}

function Legend({ items }: { items: ScoreItem[] }) {
  if (!items.some((it) => it.matured)) return null;
  return (
    <p className="t-caption mt-md flex flex-col gap-xxs text-ink-muted md:flex-row md:flex-wrap md:gap-x-lg">
      <span>
        <span className="t-data-sm text-primary">[FROZEN]</span> {FROZEN_NOTE}
      </span>
      <span>
        <span className="t-data-sm text-accent-yellow">[PENDING]</span> {PENDING_NOTE}
      </span>
    </p>
  );
}

function HorizonCell({ horizon }: { horizon: ScoreItem["horizon"] }) {
  if (!horizon) return <span className="text-ink-muted">{DASH}</span>;
  const h = HORIZON_LABEL[horizon];
  return (
    <span className="whitespace-nowrap">
      <span className="t-data-sm text-ink">{h.en}</span> <span className="t-body-sm text-ink-muted">{h.zh}</span>
    </span>
  );
}

function MockTag() {
  return <span className="t-data-sm text-accent-magenta">[MOCK]</span>;
}

const reportHref = (it: ScoreItem) => `/reports/${it.report_id}`;
const decisionsHref = (it: ScoreItem) => `/decisions?report=${it.report_id}`;
const decisionCount = (it: ScoreItem) => it.decision_count ?? 0;

function DecisionsLink({ item }: { item: ScoreItem }) {
  const n = decisionCount(item);
  if (n <= 0) return null;
  return (
    <Link
      href={decisionsHref(item)}
      className="badge badge-tag hover:border-primary-dim hover:text-primary"
      aria-label={`查看連結報告 #${item.report_id} 的 ${n} 筆決策`}
      onClick={(e) => e.stopPropagation()}
    >
      DECISIONS {n}
    </Link>
  );
}

function DesktopTable({ items, asOf }: { items: ScoreItem[]; asOf: string }) {
  const router = useRouter();
  return (
    <div className="relative -mx-lg overflow-x-auto max-md:hidden">
      <table className="data-table">
        <caption className="sr-only">各報告的方向判斷與事後漲跌（新到舊）</caption>
        <thead>
          <tr>
            <th scope="col" className="pl-lg">交易對 SYMBOL</th>
            <th scope="col">方向 DIR</th>
            <th scope="col">信心 CONF</th>
            <th scope="col" className="max-xl:hidden">時間尺度 HORIZON</th>
            <th scope="col" className="num">報告時價格</th>
            <th scope="col" className="num">現價／定格價</th>
            <th scope="col" className="num">報告後 RET</th>
            <th scope="col">狀態 STATUS</th>
            <th scope="col" className="pr-lg text-center">命中</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it) => (
            <tr
              key={it.report_id}
              className="cursor-pointer"
              onClick={(e) => {
                if ((e.target as HTMLElement).closest("a,button")) return;
                router.push(reportHref(it));
              }}
            >
              <td className="pl-lg">
                <span className="flex flex-col gap-xxs py-xs">
                  <span className="flex items-center gap-sm">
                    <Link href={reportHref(it)} className="ticker-chip hover:border-primary-dim hover:text-primary">
                      {it.symbol}
                      <span className="sr-only">：開啟報告 #{it.report_id}</span>
                    </Link>
                    {it.is_mock && <MockTag />}
                    <DecisionsLink item={it} />
                  </span>
                  <span className="t-caption text-ink-muted">
                    #{it.report_id} · {fmtDateTime(it.created_at)} TPE
                  </span>
                </span>
              </td>
              <td>{it.direction ? <DirectionBadge direction={it.direction} /> : <span className="text-ink-muted">{DASH}</span>}</td>
              <td>{it.confidence ? <ConfidenceBadge confidence={it.confidence} /> : <span className="text-ink-muted">{DASH}</span>}</td>
              <td className="max-xl:hidden">
                <HorizonCell horizon={it.horizon} />
              </td>
              <td className="num" aria-label={`報告時價格 ${fmtPrice(it.price_at_report)} USDT`}>
                {fmtPrice(it.price_at_report)}
              </td>
              <td className="num" aria-label={priceLabel(it)}>
                <PriceCell item={it} />
              </td>
              <td
                className="num"
                aria-label={it.ret_since_pct === null ? "報告後漲跌無資料" : `報告後漲跌 ${fmtNum(it.ret_since_pct, 2)}%`}
              >
                <Change value={it.ret_since_pct} />
              </td>
              <td>
                <StatusCell item={it} asOf={asOf} />
              </td>
              <td className="pr-lg text-center">
                <HitMark hit={it.hit} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MobileList({ items }: { items: ScoreItem[] }) {
  return (
    <ul className="-mx-lg border-t border-hairline md:hidden" aria-label="各報告的方向判斷與事後漲跌（新到舊）">
      {items.map((it) => (
        <li key={it.report_id} className="border-b border-hairline">
          <Link
            href={reportHref(it)}
            className="flex min-h-11 flex-col gap-xs px-lg py-sm text-ink no-underline active:bg-surface-2"
            aria-label={`開啟報告 #${it.report_id} ${it.symbol}${decisionCount(it) > 0 ? `，${decisionCount(it)} 筆決策` : ""}`}
          >
            <span className="flex items-center gap-sm">
              <span className="ticker-chip">{it.symbol}</span>
              {it.is_mock && <MockTag />}
              <span className="ml-auto flex items-center gap-sm">
                {it.direction ? <DirectionBadge direction={it.direction} /> : null}
                {it.confidence ? <ConfidenceBadge confidence={it.confidence} /> : null}
                <span className="w-4 text-center">
                  <HitMark hit={it.hit} />
                </span>
              </span>
            </span>
            <span className="flex flex-wrap items-baseline gap-x-md gap-y-xxs">
              <span className="t-data">
                <Change value={it.ret_since_pct} />
              </span>
              {it.frozen && (
                <span className="t-caption text-ink-muted">
                  定格價 <span className="t-data-sm text-ink">{fmtPrice(it.price_at_maturity)}</span>
                </span>
              )}
              <span className="ml-auto">
                <MobileStatus item={it} />
              </span>
            </span>
            {decisionCount(it) > 0 && <span className="t-data-sm text-ink-muted">DECISIONS {decisionCount(it)}</span>}
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ScoreTable({ items, asOf }: { items: ScoreItem[]; asOf: string }) {
  return (
    <>
      <DesktopTable items={items} asOf={asOf} />
      <MobileList items={items} />
      <Legend items={items} />
    </>
  );
}
