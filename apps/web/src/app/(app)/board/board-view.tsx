"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo } from "react";
import { errorMessage } from "@/lib/api";
import { DASH, fmtAgo, fmtCompactUsd, fmtDateTime, fmtNum, fmtPct, fmtPrice } from "@/lib/format";
import { useBoard, useOverview, useRemoveWatch, useWatchlist } from "@/lib/queries";
import type { BoardRow } from "@/lib/types";
import {
  Button,
  Caption,
  Change,
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  SkeletonRows,
  StatTile,
  StatusLight,
  Zh,
} from "@/components/ui/primitives";

import { useToast } from "@/components/ui/toast";
import { FlashCell } from "@/components/board/flash-cell";
import { InstrumentSearch } from "@/components/board/instrument-search";
import { RadarPanel } from "@/components/radar/radar-panel";
import { useGenerateReport } from "@/components/report/use-generate-report";

const STALE_MS = 3 * 60_000;

function OverviewTiles() {
  const q = useOverview();
  const o = q.data;
  const loading = q.isPending;
  if (q.isError) {
    return (
      <Panel title="MARKET OVERVIEW" className="mb-lg">
        <ErrorState compact message="無法取得市場總覽。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
      </Panel>
    );
  }
  return (
    <section aria-label="市場總覽" className="mb-lg">
      <div className="grid grid-cols-2 gap-md md:gap-lg xl:grid-cols-4">
        <StatTile
          label="FEAR & GREED 恐懼貪婪"
          loading={loading}
          value={o?.fear_greed ? o.fear_greed.value : DASH}
          ariaValue={o?.fear_greed ? `恐懼貪婪指數 ${o.fear_greed.value}，${o.fear_greed.label}` : undefined}
          foot={o?.fear_greed && <span className="text-ink">[{o.fear_greed.label.toUpperCase()}]</span>}
        />
        <StatTile
          label="BTC DOMINANCE 市占"
          loading={loading}
          value={fmtPct(o?.btc_dominance_pct, 2)}
          deltaLabel="coingecko"
        />
        <StatTile
          label="TOTAL MCAP 總市值"
          loading={loading}
          value={fmtCompactUsd(o?.total_mcap_usd)}
          delta={o?.total_mcap_change_24h_pct ?? null}
          deltaLabel="24H"
        />
        <StatTile
          label="STABLECOINS 穩定幣"
          loading={loading}
          value={fmtCompactUsd(o?.stablecoin_mcap_usd)}
          deltaLabel="defillama"
        />
      </div>
      <Caption className="mt-sm">
        資料時間 {fmtDateTime(o?.as_of)} TPE · 來源 alternative.me / CoinGecko / DefiLlama
      </Caption>
    </section>
  );
}

function rowHealth(r: BoardRow, now: number) {
  if (!r.updated_at) return "stale" as const;
  return now - new Date(r.updated_at).getTime() > STALE_MS ? ("stale" as const) : ("live" as const);
}

function WatchTable() {
  const router = useRouter();
  const board = useBoard();
  const watchlist = useWatchlist();
  const remove = useRemoveWatch();
  const toast = useToast();
  const gen = useGenerateReport();

  const idBySymbol = useMemo(() => new Map((watchlist.data ?? []).map((w) => [w.symbol, w.id])), [watchlist.data]);
  const watched = useMemo(() => new Set((watchlist.data ?? []).map((w) => w.symbol)), [watchlist.data]);

  const rows = board.data ?? [];
  const latest = rows.reduce<string | null>((acc, r) => (r.updated_at && (!acc || r.updated_at > acc) ? r.updated_at : acc), null);
  const now = board.dataUpdatedAt;

  const health = board.isError ? "error" : latest ? rowHealth({ updated_at: latest } as BoardRow, now) : "stale";

  function onRemove(symbol: string) {
    const id = idBySymbol.get(symbol);
    if (id === undefined) return;
    remove.mutate(id, {
      onSuccess: () => toast.push({ kind: "success", title: `已移除 ${symbol}` }),
      onError: (err) => toast.push({ kind: "error", title: `無法移除 ${symbol}`, body: errorMessage(err) }),
    });
  }

  return (
    <Panel
      title={
        <div className="flex flex-wrap items-center gap-md">
          <h2 className="t-label text-ink-muted">
            <span className="text-primary-dim">{"//"}</span> WATCHLIST <span className="zh">觀察清單</span>
          </h2>
          <span className="t-data-sm">
            <StatusLight health={board.isPending ? "unknown" : health} label={board.isPending ? "…" : undefined} />
          </span>
          <span className="t-data-sm text-ink-muted">POLL 10s</span>
        </div>
      }
      actions={<InstrumentSearch watched={watched} />}
      bodyClassName="p-lg max-md:px-0 max-md:pb-sm"
    >
      {board.isPending ? (
        <div className="max-md:px-lg">
          <SkeletonRows rows={5} cols={6} />
        </div>
      ) : board.isError ? (
        <ErrorState message="無法取得看板資料。" detail={errorMessage(board.error)} onRetry={() => board.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState message="觀察清單是空的，從右上角搜尋加入交易對" />
      ) : (
        <div className="-mx-lg overflow-x-auto max-md:mx-0">
          <table className="data-table">
            <caption className="sr-only">觀察清單即時看板</caption>
            <thead>
              <tr>
                <th scope="col" className="pl-lg"><Zh>交易對 SYMBOL</Zh></th>
                <th scope="col" className="num"><Zh>最新價 LAST</Zh></th>
                <th scope="col" className="num">24H</th>
                <th scope="col" className="num max-xl:hidden"><Zh>24H 高 / 低</Zh></th>
                <th scope="col" className="num max-md:hidden"><Zh>成交額 VOL</Zh></th>
                <th scope="col" className="num max-md:hidden"><Zh>資金費率 FUND</Zh></th>
                <th scope="col" className="num max-md:hidden"><Zh>未平倉 OI</Zh></th>
                <th scope="col" className="num pr-lg max-md:hidden">
                  <span className="sr-only">操作</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr
                  key={r.symbol}
                  className="cursor-pointer"
                  onClick={(e) => {
                    if ((e.target as HTMLElement).closest("button,a")) return;
                    router.push(`/coins/${r.symbol}`);
                  }}
                >
                  <td className="pl-lg">
                    <Link href={`/coins/${r.symbol}`} className="text-ink no-underline hover:text-primary">
                      {r.base}
                      <span className="text-ink-muted">/{r.symbol.slice(r.base.length) || "USDT"}</span>
                    </Link>
                  </td>
                  <FlashCell value={r.last_price} ariaLabel={`最新價 ${fmtPrice(r.last_price)} USDT`}>
                    {fmtPrice(r.last_price)}
                  </FlashCell>
                  <td className="num" aria-label={`24 小時漲跌 ${fmtNum(r.change_24h_pct)}%`}>
                    <Change value={r.change_24h_pct} />
                  </td>
                  <td className="num max-xl:hidden" aria-label="24 小時高低（USDT）">
                    <span className="text-ink">{fmtPrice(r.high_24h)}</span>
                    <span className="text-ink-muted"> / {fmtPrice(r.low_24h)}</span>
                  </td>
                  <td className="num max-md:hidden" aria-label={`24 小時成交額 ${fmtCompactUsd(r.quote_volume_24h)}`}>
                    {fmtCompactUsd(r.quote_volume_24h)}
                  </td>
                  <td
                    className="num max-md:hidden"
                    aria-label={r.funding_rate_pct === null ? "資金費率無資料" : `資金費率 ${fmtPct(r.funding_rate_pct, 4)} 當期`}
                  >
                    {r.funding_rate_pct === null ? (
                      <span className="text-ink-muted">{DASH}</span>
                    ) : (
                      <span className={r.funding_rate_pct > 0 ? "text-market-up" : r.funding_rate_pct < 0 ? "text-market-down" : ""}>
                        {r.funding_rate_pct > 0 ? "+" : ""}
                        {fmtPct(r.funding_rate_pct, 4)}
                      </span>
                    )}
                  </td>
                  <td className="num max-md:hidden" aria-label={`未平倉量 ${fmtCompactUsd(r.open_interest_usd)}`}>
                    {fmtCompactUsd(r.open_interest_usd)}
                  </td>
                  <td className="num pr-lg max-md:hidden">
                    <div className="flex justify-end gap-xs">
                      <Button
                        size="sm"
                        variant="ghost"
                        loading={gen.isPending("coin_deep_dive", r.symbol)}
                        disabled={gen.anyPending}
                        onClick={() => gen.generate("coin_deep_dive", r.symbol)}
                        aria-label={`產生 ${r.symbol} 深度報告`}
                      >
                        REPORT
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => onRemove(r.symbol)}
                        disabled={remove.isPending || !idBySymbol.has(r.symbol)}
                        aria-label={`從觀察清單移除 ${r.symbol}`}
                      >
                        ✕
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!board.isPending && !board.isError && rows.length > 0 && (
        <Caption className="mt-md max-md:px-lg">
          資料時間 {fmtDateTime(latest)} TPE（{fmtAgo(latest, now)}）· 來源 Binance 現貨、OKX 永續（資金費率為當期結算週期、OI 以 USD 計）
        </Caption>
      )}
    </Panel>
  );
}

export function BoardView() {
  const gen = useGenerateReport();
  return (
    <>
      <PageHeader
        title="MARKET BOARD"
        subtitle="觀察清單即時看板 · 點擊任一列開啟單幣頁"
        actions={
          <Button
            variant="primary"
            loading={gen.isPending("daily_brief")}
            disabled={gen.anyPending}
            onClick={() => gen.generate("daily_brief")}
          >
            DAILY BRIEF <span className="zh">產生每日晨報</span>
          </Button>
        }
      />
      <OverviewTiles />
      <RadarPanel className="mb-lg" />
      <WatchTable />
    </>
  );
}
