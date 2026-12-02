"use client";

import clsx from "clsx";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { DASH, fmtDateTime, fmtNum, fmtPrice } from "@/lib/format";
import { Change, ConfidenceBadge, DirectionBadge } from "@/components/ui/primitives";
import { HORIZON_LABEL, fmtRemaining, remainingHours } from "./format";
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

function MaturityTag({ item, asOf, inline = false }: { item: ScoreItem; asOf: string; inline?: boolean }) {
  if (item.horizon_hours === null) return <span className="t-data-sm text-ink-muted">{DASH}</span>;
  if (item.matured) return <span className="t-data-sm text-ink">MATURED</span>;
  return (
    <span className={clsx("flex leading-tight", inline ? "items-baseline gap-sm" : "flex-col")}>
      <span className="t-data-sm text-accent-yellow">PROVISIONAL</span>
      <span className="t-caption text-ink-muted">{fmtRemaining(remainingHours(item.created_at, item.horizon_hours, asOf))}</span>
    </span>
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
            <th scope="col" className="num">現價 NOW</th>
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
              <td className="num" aria-label={`現價 ${fmtPrice(it.price_now)} USDT`}>
                {fmtPrice(it.price_now)}
              </td>
              <td
                className="num"
                aria-label={it.ret_since_pct === null ? "報告後漲跌無資料" : `報告後漲跌 ${fmtNum(it.ret_since_pct, 2)}%`}
              >
                <Change value={it.ret_since_pct} />
              </td>
              <td>
                <MaturityTag item={it} asOf={asOf} />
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

function MobileList({ items, asOf }: { items: ScoreItem[]; asOf: string }) {
  return (
    <ul className="-mx-lg border-t border-hairline md:hidden" aria-label="各報告的方向判斷與事後漲跌（新到舊）">
      {items.map((it) => (
        <li key={it.report_id} className="border-b border-hairline">
          <Link
            href={reportHref(it)}
            className="flex min-h-11 flex-col gap-xs px-lg py-sm text-ink no-underline active:bg-surface-2"
            aria-label={`開啟報告 #${it.report_id} ${it.symbol}`}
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
            <span className="flex items-baseline gap-md">
              <span className="t-data">
                <Change value={it.ret_since_pct} />
              </span>
              <span className="ml-auto">
                <MaturityTag item={it} asOf={asOf} inline />
              </span>
            </span>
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
      <MobileList items={items} asOf={asOf} />
    </>
  );
}
