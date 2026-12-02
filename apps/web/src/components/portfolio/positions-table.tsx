"use client";

import clsx from "clsx";
import { DASH, fmtDateTime, fmtNum, fmtPrice } from "@/lib/format";
import type { Position } from "@/lib/types";
import { Button, TickerChip } from "@/components/ui/primitives";

export function SideTag({ side }: { side: Position["side"] }) {
  return (
    <span className={clsx("t-data whitespace-nowrap", side === "long" ? "text-market-up" : "text-market-down")}>
      <span aria-hidden>{side === "long" ? "▲" : "▼"} </span>
      {side === "long" ? "LONG" : "SHORT"}
      <span className="sr-only">{side === "long" ? "多單" : "空單"}</span>
    </span>
  );
}

function En({ children }: { children: string }) {
  return <span className="max-md:hidden"> {children}</span>;
}

export function PositionsTable({
  positions,
  canWrite,
  onEdit,
  onDelete,
}: {
  positions: Position[];
  canWrite: boolean;
  onEdit: (p: Position) => void;
  onDelete: (p: Position) => void;
}) {
  return (
    <div className="relative -mx-lg overflow-x-auto">
      <table className="data-table">
        <caption className="sr-only">持倉列表（權重依大到小）</caption>
        <thead>
          <tr>
            <th scope="col" className="pl-lg">
              交易對<En>SYMBOL</En>
            </th>
            <th scope="col">
              方向<En>SIDE</En>
            </th>
            <th scope="col" className="num">
              權重<En>WEIGHT</En>
            </th>
            <th scope="col" className="num max-md:hidden">槓桿 LEV</th>
            <th scope="col" className="num max-md:hidden">進場均價 AVG ENTRY</th>
            <th scope="col" className="max-xl:hidden">備註 NOTE</th>
            <th scope="col" className={clsx("max-md:hidden", !canWrite && "pr-lg")}>更新 UPDATED</th>
            {canWrite && (
              <th scope="col" className="num pr-lg">
                <span className="sr-only">操作</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {positions.map((p) => (
            <tr key={p.id}>
              <td className="pl-lg">
                <TickerChip symbol={p.symbol} href={`/coins/${p.symbol}`} />
              </td>
              <td>
                <SideTag side={p.side} />
              </td>
              <td className={clsx("num", !canWrite && "max-md:pr-lg")} aria-label={`權重 ${fmtNum(p.weight_pct, 2)}%`}>
                {fmtNum(p.weight_pct, 2)}
                <span className="text-ink-muted">%</span>
              </td>
              <td className="num max-md:hidden" aria-label={p.leverage == null ? "槓桿未填" : `槓桿 ${fmtNum(p.leverage, 1)} 倍`}>
                {p.leverage == null ? <span className="text-ink-muted">{DASH}</span> : `${fmtNum(p.leverage, 1)}×`}
              </td>
              <td className="num max-md:hidden" aria-label={p.entry_price == null ? "進場均價未填" : `進場均價 ${fmtPrice(p.entry_price)} USDT`}>
                {p.entry_price == null ? <span className="text-ink-muted">{DASH}</span> : fmtPrice(p.entry_price)}
              </td>
              <td className="t-body-sm wrap max-w-[280px] py-xs text-ink-muted max-xl:hidden">
                <span className="line-clamp-2" title={p.note ?? undefined}>
                  {p.note || DASH}
                </span>
              </td>
              <td className={clsx("t-data-sm text-ink-muted max-md:hidden", !canWrite && "pr-lg")}>
                {fmtDateTime(p.updated_at)}
              </td>
              {canWrite && (
                <td className="num pr-lg">
                  <div className="flex justify-end gap-xs">
                    <Button size="sm" variant="ghost" onClick={() => onEdit(p)} aria-label={`編輯 ${p.symbol}`}>
                      EDIT
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => onDelete(p)}
                      aria-label={`刪除 ${p.symbol}`}
                      className="hover:!text-semantic-danger max-md:hidden"
                    >
                      DEL
                    </Button>
                  </div>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
