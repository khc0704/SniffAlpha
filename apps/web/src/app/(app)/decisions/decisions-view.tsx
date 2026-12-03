"use client";

import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { errorMessage } from "@/lib/api";
import { fmtDateTime, fmtPrice } from "@/lib/format";
import { useDecisions } from "@/lib/queries";
import type { Decision, DecisionStatus } from "@/lib/types";
import {
  Button,
  Change,
  EmptyState,
  ErrorState,
  Input,
  PageHeader,
  Panel,
  Select,
  SkeletonRows,
  TickerChip,
  Zh,
} from "@/components/ui/primitives";
import { useCurrentUser } from "@/components/shell/app-shell";
import { DecisionDrawer } from "@/components/decisions/decision-drawer";
import {
  ActionBadge,
  canLogDecision,
  DecisionStatusBadge,
  HitMark,
  isReviewDue,
  ReviewDueBadge,
  STATUS_LABEL,
  STATUSES,
  useTodayTpe,
} from "@/components/decisions/decision-meta";
import { LogDecisionButton } from "@/components/decisions/log-decision";

const DOT: Record<DecisionStatus, string> = {
  open: "bg-primary",
  closed: "bg-ink-muted",
  invalidated: "bg-semantic-danger",
};

function dotClass(d: Decision, today: string | null) {
  return isReviewDue(d, today) ? "bg-accent-yellow" : DOT[d.status];
}

function StatusCell({ d, today, wrap = false }: { d: Decision; today: string | null; wrap?: boolean }) {
  return (
    <span className={clsx("flex items-center gap-xs", wrap && "flex-wrap")}>
      <DecisionStatusBadge status={d.status} />
      {isReviewDue(d, today) && <ReviewDueBadge />}
    </span>
  );
}

function DecisionTable({ rows, today, onOpen }: { rows: Decision[]; today: string | null; onOpen: (id: number) => void }) {
  return (
    <div className="-mx-lg overflow-x-auto max-md:hidden">
      <table className="data-table">
        <caption className="sr-only">決策列表</caption>
        <thead>
          <tr>
            <th scope="col" className="pl-xl"><Zh>時間 TPE</Zh></th>
            <th scope="col"><Zh>交易對</Zh></th>
            <th scope="col"><Zh>動作</Zh></th>
            <th scope="col"><Zh>論點 THESIS</Zh></th>
            <th scope="col" className="num"><Zh>決策時價格</Zh></th>
            <th scope="col" className="num"><Zh>決策後漲跌</Zh></th>
            <th scope="col" className="text-center"><Zh>結果</Zh></th>
            <th scope="col"><Zh>狀態</Zh></th>
            <th scope="col" className="pr-lg max-xl:hidden"><Zh>建立者</Zh></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((d) => (
            <tr key={d.id} className="cursor-pointer" onClick={() => onOpen(d.id)}>
              <td className="relative pl-xl">
                <span aria-hidden className="absolute top-0 bottom-0 left-[19px] w-px bg-hairline-strong" />
                <span aria-hidden className={clsx("absolute top-1/2 left-[16px] h-[7px] w-[7px] -translate-y-1/2", dotClass(d, today))} />
                <span className="t-data-sm pl-sm text-ink-muted">{fmtDateTime(d.created_at)}</span>
              </td>
              <td onClick={(e) => e.stopPropagation()}>
                <TickerChip symbol={d.symbol} href={`/coins/${d.symbol}`} />
              </td>
              <td>
                <ActionBadge action={d.action} />
              </td>
              <td className="w-full max-w-0 min-w-[160px]">
                <button
                  type="button"
                  className="t-body-sm block w-full truncate text-left text-ink hover:text-primary"
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpen(d.id);
                  }}
                  aria-label={`開啟決策 #${d.id}：${d.thesis.slice(0, 40)}`}
                >
                  {d.thesis}
                </button>
              </td>
              <td className="num">{fmtPrice(d.price_at_decision)}</td>
              <td className="num">
                <Change value={d.ret_since_pct} />
              </td>
              <td className="text-center" title={d.report_id == null ? "未連結報告" : "連結報告的方向命中"}>
                <HitMark hit={d.report_outcome?.hit} />
              </td>
              <td>
                <StatusCell d={d} today={today} />
              </td>
              <td className="t-data-sm pr-lg text-ink-muted max-xl:hidden">{d.created_by?.username}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DecisionCards({ rows, today, onOpen }: { rows: Decision[]; today: string | null; onOpen: (id: number) => void }) {
  return (
    <ol className="flex flex-col md:hidden" aria-label="決策列表">
      {rows.map((d) => (
        <li key={d.id} className="relative border-b border-hairline pl-xl">
          <span aria-hidden className="absolute top-0 bottom-0 left-[11px] w-px bg-hairline-strong" />
          <span aria-hidden className={clsx("absolute top-[22px] left-[8px] h-[7px] w-[7px]", dotClass(d, today))} />
          <button type="button" className="flex w-full flex-col gap-xs py-md pr-md text-left" onClick={() => onOpen(d.id)}>
            <span className="flex flex-wrap items-center gap-xs">
              <span className="ticker-chip">{d.symbol}</span>
              <ActionBadge action={d.action} />
              <StatusCell d={d} today={today} wrap />
              {d.report_outcome && (
                <span className="t-data-sm ml-auto flex items-center gap-xxs text-ink-muted">
                  結果 <HitMark hit={d.report_outcome.hit} />
                </span>
              )}
            </span>
            <span className="t-body-sm line-clamp-2 text-ink">{d.thesis}</span>
            <span className="t-data-sm flex flex-wrap items-center gap-x-md text-ink-muted">
              <span>{fmtDateTime(d.created_at)}</span>
              <span>{d.created_by?.username}</span>
              <span className="ml-auto">
                <span className="mr-xs">{fmtPrice(d.price_at_decision)}</span>
                <Change value={d.ret_since_pct} />
              </span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

export function DecisionsView() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const user = useCurrentUser();
  const today = useTodayTpe();
  const symbol = (params.get("symbol") ?? "").toUpperCase();
  const statusParam = params.get("status");
  const status = STATUSES.includes(statusParam as DecisionStatus) ? (statusParam as DecisionStatus) : undefined;
  const mine = params.get("mine") === "1";
  const openId = Number(params.get("id")) || null;
  const reportId = Number(params.get("report")) || undefined;
  const [symbolDraft, setSymbolDraft] = useState(symbol);
  const [syncedSymbol, setSyncedSymbol] = useState(symbol);
  if (symbol !== syncedSymbol) {
    setSyncedSymbol(symbol);
    setSymbolDraft(symbol);
  }
  const q = useDecisions({ symbol: symbol || undefined, status, mine, reportId });
  const filtered = Boolean(symbol || status || mine || reportId);
  const writable = canLogDecision(user);

  function setParams(next: Record<string, string | null>) {
    const p = new URLSearchParams(params.toString());
    for (const [k, v] of Object.entries(next)) {
      if (v) p.set(k, v);
      else p.delete(k);
    }
    const qs = p.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }
  const openDrawer = (id: number) => setParams({ id: String(id) });

  const rows = q.data ?? [];
  const openCount = rows.filter((d) => d.status === "open").length;
  const dueCount = rows.filter((d) => isReviewDue(d, today)).length;

  return (
    <>
      <PageHeader
        title="DECISIONS"
        subtitle="決策紀錄 · 寫下當下的判斷與依據，到期回來檢討"
        actions={
          writable ? (
            <LogDecisionButton variant="primary" onCreated={(d) => openDrawer(d.id)} />
          ) : (
            <span className="badge badge-tag" title="研究員可以閱讀決策紀錄，但不能新增或更新">
              READ ONLY <span className="zh">唯讀</span>
            </span>
          )
        }
      />
      {reportId && (
        <div className="mb-md flex flex-wrap items-center gap-sm">
          <span className="t-label text-ink-muted">FILTER</span>
          <span className="inline-flex items-center gap-xs rounded-xs border border-primary-dim bg-surface-1 py-xxs pr-xxs pl-sm">
            <Link href={`/reports/${reportId}`} className="t-data-sm text-primary no-underline hover:underline">
              REPORT #{reportId}
            </Link>
            <button
              type="button"
              className="t-data-sm flex h-6 w-6 items-center justify-center text-ink-muted hover:text-ink"
              aria-label={`清除報告 #${reportId} 篩選`}
              onClick={() => setParams({ report: null, id: null })}
            >
              ×
            </button>
          </span>
          <span className="t-caption text-ink-muted">只顯示連結此報告的決策</span>
        </div>
      )}
      <Panel
        title="DECISION LOG 決策列表"
        actions={
          <form
            className="flex flex-wrap items-center gap-sm"
            onSubmit={(e) => {
              e.preventDefault();
              setParams({ symbol: symbolDraft.trim().toUpperCase() || null, id: null });
            }}
          >
            <label className="sr-only" htmlFor="dec-filter-status">狀態</label>
            <Select
              id="dec-filter-status"
              className="w-[160px]"
              value={status ?? ""}
              onChange={(e) => setParams({ status: e.target.value || null, id: null })}
            >
              <option value="">ALL STATUS 全部</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {STATUS_LABEL[s].en} {STATUS_LABEL[s].zh}
                </option>
              ))}
            </Select>
            <label className="sr-only" htmlFor="dec-filter-symbol">交易對</label>
            <Input
              id="dec-filter-symbol"
              className="w-[140px]"
              placeholder="SYMBOL"
              value={symbolDraft}
              onChange={(e) => setSymbolDraft(e.target.value.toUpperCase())}
              spellCheck={false}
            />
            <Button type="submit" size="sm" variant="ghost">
              FILTER
            </Button>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              aria-pressed={mine}
              onClick={() => setParams({ mine: mine ? null : "1", id: null })}
            >
              MINE <span className="zh">只看我的</span>
            </Button>
            {filtered && (
              <Button type="button" size="sm" variant="ghost" onClick={() => router.replace(pathname, { scroll: false })}>
                CLEAR
              </Button>
            )}
          </form>
        }
        bodyClassName="p-lg max-md:px-0"
      >
        {q.isPending ? (
          <SkeletonRows rows={6} cols={6} />
        ) : q.isError ? (
          <ErrorState message="無法取得決策紀錄。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : rows.length === 0 ? (
          <EmptyState
            message={filtered ? "沒有符合條件的決策" : "尚無決策紀錄"}
            action={
              filtered ? (
                <Button variant="ghost" onClick={() => router.replace(pathname, { scroll: false })}>
                  CLEAR FILTERS <span className="zh">清除篩選</span>
                </Button>
              ) : (
                <Link href="/reports" className="btn btn-secondary">
                  GO TO REPORTS <span className="zh">從報告記錄決策</span>
                </Link>
              )
            }
          />
        ) : (
          <>
            <p className="t-data-sm mb-md flex flex-wrap gap-x-lg text-ink-muted max-md:px-lg">
              <span>
                <span className="text-ink">{rows.length}</span> ENTRIES
              </span>
              <span>
                <span className="text-primary">{openCount}</span> OPEN
              </span>
              <span>
                <span className={dueCount > 0 ? "text-accent-yellow" : "text-ink"}>{dueCount}</span> REVIEW DUE
              </span>
            </p>
            <DecisionTable rows={rows} today={today} onOpen={openDrawer} />
            <DecisionCards rows={rows} today={today} onOpen={openDrawer} />
          </>
        )}
      </Panel>
      <DecisionDrawer id={openId} initial={rows.find((d) => d.id === openId)} onClose={() => setParams({ id: null })} />
    </>
  );
}
