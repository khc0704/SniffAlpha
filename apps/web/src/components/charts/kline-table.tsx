import { Change, Zh } from "@/components/ui/primitives";
import { fmtCompactUsd, fmtDateTime, fmtPrice } from "@/lib/format";
import type { Kline } from "@/lib/types";

export const KLINE_TABLE_ROWS = 20;

export function KlineTable({ data, id }: { data: Kline[]; id?: string }) {
  const rows = [...data].sort((a, b) => b.t - a.t).slice(0, KLINE_TABLE_ROWS);
  return (
    <div
      id={id}
      className="relative overflow-x-auto"
      tabIndex={0}
      role="region"
      aria-label="K 線表格，可水平捲動"
    >
      <table className="data-table">
        <caption className="sr-only">
          最近 {rows.length} 根 K
          線，台北時間，新到舊；漲跌為收盤相對開盤，成交量以幣計
        </caption>
        <thead>
          <tr>
            <th scope="col">
              <Zh>時間 TPE</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>開 O</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>高 H</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>低 L</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>收 C</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>漲跌 CHG</Zh>
            </th>
            <th scope="col" className="num">
              <Zh>量 VOL</Zh>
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
