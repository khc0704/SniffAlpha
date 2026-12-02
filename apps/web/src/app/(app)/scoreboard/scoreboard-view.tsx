"use client";

import clsx from "clsx";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { fmtDateTime, fmtNum } from "@/lib/format";
import { ButtonLink, EmptyState, ErrorState, PageHeader, Panel, SkeletonRows } from "@/components/ui/primitives";
import { BucketTables } from "@/components/scoreboard/bucket-tables";
import { FilterBar } from "@/components/scoreboard/filter-bar";
import { isLowSample } from "@/components/scoreboard/format";
import { ScoreTable } from "@/components/scoreboard/score-table";
import { SummaryTiles } from "@/components/scoreboard/summary-tiles";
import { DAY_OPTIONS, MIN_SAMPLE, type Days, type ScoreboardFilters } from "@/components/scoreboard/types";
import { useScoreboard } from "@/components/scoreboard/use-scoreboard";

const DEFAULT_DAYS: Days = 30;

function parseDays(raw: string | null): Days {
  const n = Number(raw);
  return (DAY_OPTIONS as readonly number[]).includes(n) ? (n as Days) : DEFAULT_DAYS;
}

function useFilters(): [ScoreboardFilters, (next: Partial<ScoreboardFilters>) => void] {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const filters = useMemo<ScoreboardFilters>(
    () => ({
      days: parseDays(params.get("days")),
      symbol: (params.get("symbol") ?? "").toUpperCase(),
      provider: params.get("provider") ?? "",
      includeMock: params.get("mock") !== "0",
    }),
    [params],
  );
  const latest = useRef(filters);
  useEffect(() => {
    latest.current = filters;
  }, [filters]);
  function update(next: Partial<ScoreboardFilters>) {
    const merged = { ...latest.current, ...next };
    latest.current = merged;
    const p = new URLSearchParams();
    if (merged.days !== DEFAULT_DAYS) p.set("days", String(merged.days));
    if (merged.symbol) p.set("symbol", merged.symbol);
    if (merged.provider) p.set("provider", merged.provider);
    if (!merged.includeMock) p.set("mock", "0");
    const qs = p.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }
  return [filters, update];
}

function LowSampleNote({ matured }: { matured: number }) {
  return (
    <p className="t-body-sm mb-lg flex flex-wrap items-baseline gap-x-sm text-ink-muted" role="note">
      <span className="t-data-sm text-accent-yellow">[LOW SAMPLE]</span>
      <span>
        已到期的方向性報告只有 <span className="t-data text-ink">{fmtNum(matured, 0)}</span> 筆（少於 {MIN_SAMPLE}
        筆），命中率僅供參考，不具統計意義。
      </span>
    </p>
  );
}

export function ScoreboardView() {
  const [filters, setFilters] = useFilters();
  const q = useScoreboard(filters);
  const data = q.data;
  const items = data?.items ?? [];
  const notReady = q.error instanceof ApiError && q.error.status === 404;
  const filtered = Boolean(filters.symbol || filters.provider || !filters.includeMock);

  return (
    <>
      <PageHeader
        title="SCOREBOARD"
        subtitle="命中只看方向與事後漲跌，不代表報酬或策略績效；樣本少時不具統計意義。"
        actions={
          data && (
            <span className="t-data-sm text-ink-muted">
              AS OF <span className="text-ink">{fmtDateTime(data.as_of)}</span> TPE
            </span>
          )
        }
      />

      <Panel title="FILTER 篩選" className="mb-lg">
        <FilterBar filters={filters} onChange={setFilters} />
      </Panel>

      {q.isError && !data ? (
        <Panel title="SIGNALS 報告明細">
          <ErrorState
            message={notReady ? "後端尚未提供記分板端點（/api/scoreboard）。" : "無法取得記分板資料。"}
            detail={errorMessage(q.error)}
            onRetry={() => q.refetch()}
          />
        </Panel>
      ) : (
        <>
          <SummaryTiles summary={data?.summary} items={items} loading={q.isPending} />
          {data && data.summary.directional > 0 && isLowSample(data.summary.matured) && (
            <LowSampleNote matured={data.summary.matured} />
          )}
          <BucketTables summary={data?.summary} loading={q.isPending} />
          <Panel
            title="SIGNALS 報告明細"
            actions={
              data && (
                <span className="t-data-sm text-ink-muted">
                  {fmtNum(items.length, 0)} 份 · {filters.days}D{q.isFetching && !q.isPending ? " · SYNC…" : ""}
                </span>
              )
            }
          >
            {q.isPending ? (
              <SkeletonRows rows={6} cols={6} />
            ) : items.length === 0 ? (
              <EmptyState
                message={filtered ? "此篩選條件下沒有已完成的深度報告" : `近 ${filters.days} 天沒有已完成的單幣深度報告`}
                action={
                  filtered ? (
                    <ButtonLink href="/scoreboard">
                      RESET <span className="zh">清除篩選</span>
                    </ButtonLink>
                  ) : (
                    <ButtonLink href="/board">
                      BOARD <span className="zh">到看板產生深度報告</span>
                    </ButtonLink>
                  )
                }
              />
            ) : (
              <div className={clsx(q.isPlaceholderData && "opacity-60")}>
                <ScoreTable items={items} asOf={data?.as_of ?? new Date().toISOString()} />
              </div>
            )}
            {q.isError && data && (
              <ErrorState compact message="更新失敗，顯示的是上一次的資料。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
            )}
          </Panel>
        </>
      )}
    </>
  );
}
