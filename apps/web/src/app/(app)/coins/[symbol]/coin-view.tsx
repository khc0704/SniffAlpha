"use client";

import clsx from "clsx";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useId, useMemo, useState } from "react";
import { errorMessage } from "@/lib/api";
import { DASH, fmtCompactUsd, fmtDateTime, fmtPrice, fmtSignedPct, trendOf } from "@/lib/format";
import { useBoard, useCreateSnapshot, useKlines, useReports } from "@/lib/queries";
import type { KlineInterval, Snapshot } from "@/lib/types";
import type { ChartView } from "@/components/charts/kline-chart";
import {
  Button,
  Caption,
  ConfidenceBadge,
  DirectionBadge,
  EmptyState,
  ErrorState,
  Panel,
  Skeleton,
  StatTile,
  TickerChip,
  TREND_TEXT_COLOR,
} from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { EvidenceRows, groupEvidence, groupLabel } from "@/components/evidence/evidence";
import { LogDecisionButton } from "@/components/decisions/log-decision";
import { RadarPanel } from "@/components/radar/radar-panel";
import { useGenerateReport } from "@/components/report/use-generate-report";
import { ReportStatusTag } from "@/components/report/report-status";

const KlineChart = dynamic(() => import("@/components/charts/kline-chart").then((m) => m.KlineChart), {
  ssr: false,
  loading: () => <Skeleton className="h-[240px] w-full md:h-[420px]" />,
});

const INTERVALS: KlineInterval[] = ["15m", "1h", "4h", "1d"];

function useIsMobile() {
  const [mobile] = useState(() => typeof window !== "undefined" && window.matchMedia("(max-width: 767px)").matches);
  return mobile;
}

function HeaderTiles({ symbol }: { symbol: string }) {
  const board = useBoard();
  const k1h = useKlines(symbol, "1h");
  const row = board.data?.find((r) => r.symbol === symbol);

  const derived = useMemo(() => {
    const ks = [...(k1h.data ?? [])].sort((a, b) => a.t - b.t);
    if (ks.length < 2) return null;
    const last = ks[ks.length - 1];
    const window24 = ks.slice(-24);
    const open24 = window24[0].o;
    return {
      last: last.c,
      change: ((last.c - open24) / open24) * 100,
      high: Math.max(...window24.map((k) => k.h)),
      low: Math.min(...window24.map((k) => k.l)),
      t: new Date(last.t).toISOString(),
    };
  }, [k1h.data]);

  const loading = board.isPending && k1h.isPending;
  const last = row?.last_price ?? derived?.last ?? null;
  const change = row?.change_24h_pct ?? derived?.change ?? null;
  const high = row?.high_24h ?? derived?.high ?? null;
  const low = row?.low_24h ?? derived?.low ?? null;

  return (
    <section aria-label="數據磚" className="mb-lg">
      <div className="grid grid-cols-2 gap-md md:gap-lg xl:grid-cols-4">
        <StatTile label="LAST 最新價" loading={loading} value={fmtPrice(last)} delta={change} deltaLabel="24H" ariaValue={`最新價 ${fmtPrice(last)} USDT`} />
        <StatTile
          label="24H RANGE 高 / 低"
          loading={loading}
          value={<span className="text-[20px]">{fmtPrice(high)}</span>}
          foot={<span>LOW {fmtPrice(low)}</span>}
        />
        <StatTile
          label="FUNDING 資金費率"
          loading={board.isPending}
          value={
            row?.funding_rate_pct == null ? (
              DASH
            ) : (
              <span className={TREND_TEXT_COLOR[trendOf(row.funding_rate_pct, 4)]}>
                {fmtSignedPct(row.funding_rate_pct, 4)}
              </span>
            )
          }
          deltaLabel={row ? "OKX 永續 · 當期" : "不在觀察清單 · 建立快照查看"}
        />
        <StatTile
          label="OPEN INTEREST 未平倉"
          loading={board.isPending}
          value={fmtCompactUsd(row?.open_interest_usd)}
          deltaLabel={row ? "OKX 永續" : "—"}
        />
      </div>
      <Caption className="mt-sm">
        資料時間 {fmtDateTime(row?.updated_at ?? derived?.t)} TPE · 來源 {row ? row.sources.join(" / ") : "binance_spot（1h K 線推算）"}
      </Caption>
    </section>
  );
}

function ChartPanel({ symbol }: { symbol: string }) {
  const [interval, setInterval] = useState<KlineInterval>("1h");
  const [view, setView] = useState<ChartView>("chart");
  const tableId = useId();
  const q = useKlines(symbol, interval);
  const mobile = useIsMobile();
  const height = mobile ? 240 : 420;
  const tableView = view === "table";
  const hasData = Boolean(q.data && q.data.length > 0);
  return (
    <Panel
      title="PRICE CHART K 線"
      className="mb-lg"
      actions={
        <div className="flex flex-wrap items-center gap-xs">
          <div role="group" aria-label="K 線週期" className="flex gap-xs">
            {INTERVALS.map((iv) => (
              <Button key={iv} size="sm" variant="secondary" aria-pressed={iv === interval} onClick={() => setInterval(iv)}>
                {iv}
              </Button>
            ))}
          </div>
          <Button
            size="sm"
            variant="secondary"
            aria-pressed={tableView}
            aria-controls={tableView && hasData ? tableId : undefined}
            onClick={() => setView(tableView ? "chart" : "table")}
          >
            TABLE <span className="zh">表格</span>
          </Button>
        </div>
      }
    >
      {q.isPending ? (
        <div className="skeleton w-full" style={{ height }} aria-hidden />
      ) : q.isError ? (
        <ErrorState message="無法取得 K 線資料。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
      ) : q.data.length === 0 ? (
        <EmptyState message="沒有 K 線資料" />
      ) : (
        <KlineChart data={q.data} height={height} view={view} tableId={tableId} />
      )}
      <Caption className="mt-sm">來源 Binance 現貨 · {interval} · 最近 300 根 · 時間為台北時間（TPE）</Caption>
    </Panel>
  );
}

function SnapshotPanels({ snapshot }: { snapshot: Snapshot }) {
  const groups = groupEvidence(snapshot.evidence);
  return (
    <section aria-label="資料快照" className="mb-lg">
      <div className="mb-md flex flex-wrap items-center gap-md">
        <h2 className="t-label text-ink-muted">
          <span className="text-primary-dim">{"//"}</span> SNAPSHOT #{snapshot.id}
        </h2>
        <span className="t-data-sm text-ink-muted">
          {snapshot.evidence.length} EVIDENCE · {fmtDateTime(snapshot.created_at)} TPE
        </span>
      </div>
      {snapshot.errors.length > 0 && (
        <div className="mb-md flex flex-col gap-xxs rounded-xs border border-semantic-warning/60 bg-surface-1 px-md py-sm">
          {snapshot.errors.map((e, i) => (
            <p key={i} className="t-body-sm text-ink">
              <span className="t-data-sm mr-sm text-semantic-warning">[WARN]</span>
              <span className="t-data-sm text-ink-muted">{e.source}</span>：{e.message}
            </p>
          ))}
        </div>
      )}
      <div className="flex flex-col gap-lg">
        {groups.map(([g, items]) => (
          <Panel key={g} title={groupLabel(g)} actions={<span className="t-data-sm text-ink-muted">{items.length} ITEMS</span>}>
            <EvidenceRows items={items} columns />
          </Panel>
        ))}
      </div>
    </section>
  );
}

function RecentReports({ symbol }: { symbol: string }) {
  const q = useReports({ symbol, type: "coin_deep_dive", limit: 8 });
  return (
    <Panel title="RECENT REPORTS 近期報告" actions={<Link href={`/reports?symbol=${symbol}`} className="t-data-sm">ALL →</Link>}>
      {q.isPending ? (
        <Skeleton className="h-24 w-full" />
      ) : q.isError ? (
        <ErrorState compact message="無法取得報告列表。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
      ) : q.data.length === 0 ? (
        <EmptyState message="此幣尚無報告" />
      ) : (
        <ul className="flex flex-col">
          {q.data.map((r) => (
            <li key={r.id} className="border-b border-hairline last:border-b-0">
              <Link href={`/reports/${r.id}`} className="flex flex-col gap-xs py-sm text-ink no-underline hover:bg-surface-2 md:flex-row md:items-center md:gap-md md:px-sm">
                <span className="t-data-sm text-ink-muted">#{r.id}</span>
                <span className="t-body min-w-0 flex-1 truncate">{r.title ?? (r.status === "failed" ? "（生成失敗）" : "（生成中）")}</span>
                <span className="flex flex-wrap items-center gap-xs">
                  <DirectionBadge direction={r.direction} />
                  <ConfidenceBadge confidence={r.confidence} />
                  <ReportStatusTag status={r.status} />
                  <span className="t-data-sm text-ink-muted">{fmtDateTime(r.created_at)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

export function CoinView({ symbol }: { symbol: string }) {
  const sym = symbol.toUpperCase();
  const base = sym.endsWith("USDT") ? sym.slice(0, -4) : sym;
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const create = useCreateSnapshot();
  const toast = useToast();
  const gen = useGenerateReport();
  const recent = useReports({ symbol: sym, type: "coin_deep_dive", limit: 8 });
  const latest = recent.data?.find((r) => r.status === "completed");

  return (
    <>
      <div className="mb-xl flex flex-wrap items-end justify-between gap-lg">
        <div className="flex min-w-0 flex-col gap-xs">
          <Link href="/board" className="t-data-sm text-ink-muted no-underline hover:text-primary">
            ← BOARD
          </Link>
          <div className="flex flex-wrap items-center gap-md">
            <h1 className="t-display-lg text-ink max-md:text-[24px]">{base}</h1>
            <TickerChip symbol={sym} />
            <span className="t-data-sm text-ink-muted">BINANCE SPOT</span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-sm">
          <Button
            variant="secondary"
            loading={create.isPending}
            onClick={() =>
              create.mutate(
                { scope: "coin", symbol: sym },
                {
                  onSuccess: (s) => {
                    setSnapshot(s);
                    toast.push({ kind: "success", title: `快照 #${s.id} 已建立`, body: `${s.evidence.length} 筆證據` });
                  },
                  onError: (err) => toast.push({ kind: "error", title: "建立快照失敗", body: errorMessage(err) }),
                },
              )
            }
          >
            SNAPSHOT <span className="zh">建立資料快照</span>
          </Button>
          <LogDecisionButton
            symbol={sym}
            report={latest ? { id: latest.id, title: latest.title, direction: latest.direction } : null}
          />
          <Button
            variant="primary"
            loading={gen.isPending("coin_deep_dive", sym)}
            disabled={gen.anyPending}
            onClick={() => gen.generate("coin_deep_dive", sym)}
          >
            DEEP DIVE <span className="zh">產生深度報告</span>
          </Button>
        </div>
      </div>

      <HeaderTiles symbol={sym} />
      <RadarPanel symbol={sym} className="mb-lg" />
      <ChartPanel symbol={sym} />

      {snapshot ? (
        <SnapshotPanels snapshot={snapshot} />
      ) : (
        <Panel title="SNAPSHOT 資料快照" className="mb-lg">
          <div className={clsx("flex flex-col items-center gap-md py-lg text-center")}>
            <p className="t-label text-ink-muted">
              <span className="text-primary-dim">{"//"}</span> NO SNAPSHOT — <span className="zh">尚未建立快照</span>
            </p>
            <p className="t-body-sm max-w-[520px] text-ink-muted">
              快照會抓取價格結構、衍生品、跨市場、選擇權、市場情緒、新聞與持倉，產生帶編號的證據；報告只能引用快照中的證據。
            </p>
          </div>
        </Panel>
      )}

      <RecentReports symbol={sym} />
    </>
  );
}
