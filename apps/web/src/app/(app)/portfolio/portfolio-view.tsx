"use client";

import { useState } from "react";
import { errorMessage } from "@/lib/api";
import { DASH, fmtDateTime, fmtNum, fmtPct } from "@/lib/format";
import { useDeletePosition, useMe, usePositions } from "@/lib/queries";
import type { Position } from "@/lib/types";
import {
  Button,
  Caption,
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  SkeletonRows,
  StatTile,
} from "@/components/ui/primitives";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { PositionForm } from "@/components/portfolio/position-form";
import { PositionsTable } from "@/components/portfolio/positions-table";

const READ_ONLY = <span className="badge badge-tag">READ-ONLY</span>;

function summarize(positions: Position[]) {
  let gross = 0;
  let net = 0;
  let longs = 0;
  let latest: string | null = null;
  for (const p of positions) {
    gross += Math.abs(p.weight_pct);
    net += p.side === "long" ? p.weight_pct : -p.weight_pct;
    if (p.side === "long") longs += 1;
    if (!latest || p.updated_at > latest) latest = p.updated_at;
  }
  return { gross, net, longs, shorts: positions.length - longs, latest };
}

function NetExposure({ value }: { value: number }) {
  const cls = value > 0 ? "text-market-up" : value < 0 ? "text-market-down" : "text-ink";
  return (
    <span className={cls}>
      <span aria-hidden>{value > 0 ? "▲ " : value < 0 ? "▼ " : "◆ "}</span>
      {value > 0 ? "+" : ""}
      {fmtPct(value, 1)}
    </span>
  );
}

export function PortfolioView() {
  const me = useMe();
  const q = usePositions();
  const del = useDeletePosition();
  const toast = useToast();
  const canWrite = me.data?.role === "admin" || me.data?.role === "trader";
  const [editor, setEditor] = useState<{ open: boolean; editing?: Position }>({ open: false });
  const [toDelete, setToDelete] = useState<Position | null>(null);

  const positions = q.data ?? [];
  const s = summarize(positions);
  const loading = q.isPending;

  const openNew = () => setEditor({ open: true });

  return (
    <>
      <PageHeader
        title="PORTFOLIO"
        subtitle="手動持倉 · 全公司共用一份 · 只記錄佔組合比例"
        actions={
          me.isPending ? null : canWrite ? (
            <Button variant="primary" onClick={openNew}>
              + ADD <span className="zh">新增持倉</span>
            </Button>
          ) : (
            <span className="inline-flex items-center gap-sm">
              {READ_ONLY}
              <span className="t-body-sm text-ink-muted">研究員僅可檢視</span>
            </span>
          )
        }
      />

      <section aria-label="持倉摘要" className="mb-lg grid grid-cols-2 gap-md md:gap-lg xl:grid-cols-4">
        <StatTile
          label="POSITIONS 持倉數"
          loading={loading}
          value={fmtNum(positions.length, 0)}
          foot={
            loading ? undefined : (
              <>
                <span className="whitespace-nowrap text-market-up">▲ {s.longs} LONG</span>
                <span className="whitespace-nowrap text-market-down">▼ {s.shorts} SHORT</span>
              </>
            )
          }
        />
        <StatTile label="GROSS 總曝險" loading={loading} value={fmtPct(s.gross, 1)} deltaLabel="權重絕對值總和" />
        <StatTile label="NET 淨曝險" loading={loading} value={<NetExposure value={s.net} />} deltaLabel="多單 − 空單" />
        <StatTile
          label="UPDATED 最後更新"
          loading={loading}
          value={s.latest ? fmtDateTime(s.latest).slice(11) : DASH}
          deltaLabel={s.latest ? `${fmtDateTime(s.latest).slice(0, 10)} TPE` : "TPE"}
        />
      </section>

      <Panel
        title="POSITIONS 持倉明細"
      >
        {q.isPending ? (
          <SkeletonRows rows={4} cols={5} />
        ) : q.isError ? (
          <ErrorState message="無法取得持倉資料。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : positions.length === 0 ? (
          <EmptyState
            message={canWrite ? "尚無持倉，新增第一筆" : "尚無持倉"}
            action={
              canWrite ? (
                <Button onClick={openNew}>
                  + ADD <span className="zh">新增持倉</span>
                </Button>
              ) : undefined
            }
          />
        ) : (
          <PositionsTable
            positions={positions}
            canWrite={canWrite}
            onEdit={(p) => setEditor({ open: true, editing: p })}
            onDelete={setToDelete}
          />
        )}
        {positions.length > 0 && (
          <Caption className="mt-md">
            權重為佔組合比例（%），依大到小排序；報告的「對持倉的影響」區塊會引用這份資料。時間為台北時間。
          </Caption>
        )}
      </Panel>

      <Dialog
        open={editor.open}
        onOpenChange={(open) => setEditor((x) => ({ ...x, open }))}
        title={editor.editing ? `編輯持倉 ${editor.editing.symbol}` : "新增持倉"}
        description={editor.editing ? "修改後立即生效，之後產生的報告會使用新資料。" : "全公司共用；admin 與 trader 可編輯。"}
      >
        {editor.open && (
          <PositionForm
            key={editor.editing?.id ?? "new"}
            editing={editor.editing}
            onDone={() => setEditor({ open: false })}
            onDelete={(p) => {
              setEditor({ open: false });
              setToDelete(p);
            }}
          />
        )}
      </Dialog>

      <ConfirmDialog
        open={toDelete !== null}
        onOpenChange={(open) => !open && setToDelete(null)}
        title={`刪除 ${toDelete?.symbol ?? ""} 持倉？`}
        description="刪除後無法復原，之後產生的報告將不再包含這筆持倉。"
        confirmLabel="DELETE 刪除"
        loading={del.isPending}
        onConfirm={() =>
          toDelete &&
          del.mutate(toDelete.id, {
            onSuccess: () => {
              toast.push({ kind: "success", title: `已刪除 ${toDelete.symbol}` });
              setToDelete(null);
            },
            onError: (err) => toast.push({ kind: "error", title: "刪除失敗", body: errorMessage(err) }),
          })
        }
      />
    </>
  );
}
