"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useReports } from "@/lib/queries";
import type { ReportSummary } from "@/lib/types";
import {
  Button,
  ConfidenceBadge,
  DirectionBadge,
  EmptyState,
  ErrorState,
  Input,
  PageHeader,
  Panel,
  Select,
  SkeletonRows,
  Zh,
} from "@/components/ui/primitives";

import { REPORT_TYPE_LABEL, ReportStatusTag } from "@/components/report/report-status";
import { useGenerateReport } from "@/components/report/use-generate-report";

function creator(r: ReportSummary) {
  return typeof r.created_by === "string" ? r.created_by : r.created_by?.username;
}

export function ReportsList() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const type = params.get("type") ?? "";
  const symbol = (params.get("symbol") ?? "").toUpperCase();
  const [symbolDraft, setSymbolDraft] = useState(symbol);
  const q = useReports({ type: type || undefined, symbol: symbol || undefined });
  const gen = useGenerateReport();

  const [syncedSymbol, setSyncedSymbol] = useState(symbol);
  if (symbol !== syncedSymbol) {
    setSyncedSymbol(symbol);
    setSymbolDraft(symbol);
  }

  function setFilter(next: { type?: string; symbol?: string }) {
    const p = new URLSearchParams(params.toString());
    for (const [k, v] of Object.entries(next)) {
      if (v) p.set(k, v);
      else p.delete(k);
    }
    const qs = p.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname);
  }

  return (
    <>
      <PageHeader
        title="REPORTS"
        subtitle="LLM 研究報告 · 新到舊"
        actions={
          <Button variant="primary" loading={gen.isPending("daily_brief")} disabled={gen.anyPending} onClick={() => gen.generate("daily_brief")}>
            DAILY BRIEF <span className="zh">產生每日晨報</span>
          </Button>
        }
      />
      <Panel
        title="REPORT LOG 報告列表"
        actions={
          <form
            className="flex flex-wrap items-center gap-sm"
            onSubmit={(e) => {
              e.preventDefault();
              setFilter({ symbol: symbolDraft.trim().toUpperCase() });
            }}
          >
            <label className="sr-only" htmlFor="filter-type">報告類型</label>
            <Select id="filter-type" className="w-[160px]" value={type} onChange={(e) => setFilter({ type: e.target.value })}>
              <option value="">ALL TYPES 全部</option>
              <option value="coin_deep_dive">單幣深度報告</option>
              <option value="daily_brief">每日晨報</option>
            </Select>
            <label className="sr-only" htmlFor="filter-symbol">交易對</label>
            <Input
              id="filter-symbol"
              className="w-[140px]"
              placeholder="SYMBOL"
              value={symbolDraft}
              onChange={(e) => setSymbolDraft(e.target.value.toUpperCase())}
              spellCheck={false}
            />
            <Button type="submit" size="sm" variant="ghost">
              FILTER
            </Button>
            {(type || symbol) && (
              <Button size="sm" variant="ghost" onClick={() => router.replace(pathname)}>
                CLEAR
              </Button>
            )}
          </form>
        }
        bodyClassName="p-lg max-md:px-0"
      >
        {q.isPending ? (
          <SkeletonRows rows={6} cols={5} />
        ) : q.isError ? (
          <ErrorState message="無法取得報告列表。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : q.data.length === 0 ? (
          <EmptyState
            message={type || symbol ? "沒有符合條件的報告" : "尚無報告"}
            action={
              <Link href="/board" className="btn btn-secondary">
                GO TO BOARD <span className="zh">前往看板</span>
              </Link>
            }
          />
        ) : (
          <div className="-mx-lg overflow-x-auto max-md:mx-0">
            <table className="data-table">
              <caption className="sr-only">報告列表</caption>
              <thead>
                <tr>
                  <th scope="col" className="pl-lg">#</th>
                  <th scope="col"><Zh>標題 TITLE</Zh></th>
                  <th scope="col" className="max-md:hidden"><Zh>類型</Zh></th>
                  <th scope="col"><Zh>方向</Zh></th>
                  <th scope="col" className="max-md:hidden"><Zh>信心</Zh></th>
                  <th scope="col" className="max-md:hidden"><Zh>狀態</Zh></th>
                  <th scope="col" className="max-md:hidden"><Zh>模型</Zh></th>
                  <th scope="col" className="pr-lg max-md:hidden"><Zh>時間 TPE</Zh></th>
                </tr>
              </thead>
              <tbody>
                {q.data.map((r) => (
                  <tr key={r.id} className="cursor-pointer" onClick={() => router.push(`/reports/${r.id}`)}>
                    <td className="pl-lg text-ink-muted">{r.id}</td>
                    <td className="wrap max-w-[520px]">
                      <Link href={`/reports/${r.id}`} className="t-body block py-sm text-ink no-underline hover:text-primary">
                        {r.title ?? <span className="text-ink-muted">（{r.status === "failed" ? "生成失敗" : "生成中"}）</span>}
                        <span className="t-data-sm block text-ink-muted">
                          {r.symbol ?? "MARKET"} · {creator(r)}
                        </span>
                      </Link>
                    </td>
                    <td className="t-body-sm max-md:hidden">{REPORT_TYPE_LABEL[r.type] ?? r.type}</td>
                    <td>
                      {r.direction ? (
                        <DirectionBadge direction={r.direction} />
                      ) : (
                        <>
                          <span className="text-ink-muted max-md:hidden">—</span>
                          <ReportStatusTag status={r.status} className="md:hidden" />
                        </>
                      )}
                    </td>
                    <td className="max-md:hidden">
                      <ConfidenceBadge confidence={r.confidence} />
                    </td>
                    <td className="max-md:hidden">
                      <ReportStatusTag status={r.status} />
                    </td>
                    <td className="t-data-sm text-ink-muted max-md:hidden">
                      {r.provider}/{r.model}
                    </td>
                    <td className="t-data-sm pr-lg text-ink-muted max-md:hidden">{fmtDateTime(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  );
}
