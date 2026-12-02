import { Change } from "@/components/ui/primitives";
import { fmtCompactUsd, fmtDateTime, fmtPrice } from "@/lib/format";
import type { Kline } from "@/lib/types";

export const KLINE_TABLE_ROWS = 20;

export function KlineTable({ data, id }: { data: Kline[]; id?: string }) {
  const rows = [...data].sort((a, b) => b.t - a.t).slice(0, KLINE_TABLE_ROWS);
  return (
    <div id={id} className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="K 線表格，可水平捲動">
      <table className="data-table">
        <caption className="sr-only">
          最近 {rows.length} 根 K 線，台北時間，新到舊；漲跌為收盤相對開盤，成交量以幣計
        </caption>
        <thead>
          <tr>
            <th scope="col">時間 TPE</th>
            <th scope="col" className="num">
              開 O
            </th>
            <th scope="col" className="num">
              高 H
            </th>
            <th scope="col" className="num">
              低 L
            </th>
            <th scope="col" className="num">
              收 C
            </th>
            <th scope="col" className="num">
              漲跌 CHG
            </th>
            <th scope="col" className="num">
              量 VOL
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((k) => (
            <tr key={k.t}>
              <td>{fmtDateTime(new Date(k.t).toISOString())}</td>
              <td className="num">{fmtPrice(k.o)}</td>
              <td className="num">{fmtPrice(k.h)}</td>
              <td className="num">{fmtPrice(k.l)}</td>
              <td className="num">{fmtPrice(k.c)}</td>
              <td className="num">
                <Change value={k.o ? ((k.c - k.o) / k.o) * 100 : null} />
              </td>
              <td className="num">{fmtCompactUsd(k.v).replace("$", "")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
