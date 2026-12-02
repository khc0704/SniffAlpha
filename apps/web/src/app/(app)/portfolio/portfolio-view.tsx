"use client";

import { useState, type FormEvent } from "react";
import { errorMessage } from "@/lib/api";
import { DASH, fmtDateTime, fmtNum, fmtPct, fmtPrice } from "@/lib/format";
import { useDeletePosition, useMe, usePositions, useSavePosition, type PositionInput } from "@/lib/queries";
import type { Position } from "@/lib/types";
import {
  Button,
  Caption,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  Panel,
  Select,
  SkeletonRows,
  StatTile,
} from "@/components/ui/primitives";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";

type Draft = { symbol: string; side: "long" | "short"; weight_pct: string; entry_price: string; leverage: string; note: string };

const EMPTY: Draft = { symbol: "", side: "long", weight_pct: "", entry_price: "", leverage: "", note: "" };

function toDraft(p: Position): Draft {
  return {
    symbol: p.symbol,
    side: p.side,
    weight_pct: String(p.weight_pct),
    entry_price: p.entry_price == null ? "" : String(p.entry_price),
    leverage: p.leverage == null ? "" : String(p.leverage),
    note: p.note ?? "",
  };
}

function parse(d: Draft): { body?: PositionInput; errors: Partial<Record<keyof Draft, string>> } {
  const errors: Partial<Record<keyof Draft, string>> = {};
  const symbol = d.symbol.trim().toUpperCase();
  if (!/^[A-Z0-9]{2,20}$/.test(symbol)) errors.symbol = "請輸入交易對，例如 BTCUSDT";
  const weight = Number(d.weight_pct);
  if (d.weight_pct.trim() === "" || !Number.isFinite(weight) || weight < 0 || weight > 1000) errors.weight_pct = "權重需為 0–1000 的數字（%）";
  const entry = d.entry_price.trim() === "" ? null : Number(d.entry_price);
  if (entry !== null && (!Number.isFinite(entry) || entry <= 0)) errors.entry_price = "進場價需為正數";
  const lev = d.leverage.trim() === "" ? null : Number(d.leverage);
  if (lev !== null && (!Number.isFinite(lev) || lev <= 0 || lev > 200)) errors.leverage = "槓桿需為 0–200 的數字";
  if (Object.keys(errors).length) return { errors };
  return {
    errors,
    body: { symbol, side: d.side, weight_pct: weight, entry_price: entry, leverage: lev, note: d.note.trim() || null },
  };
}

function PositionForm({
  initial,
  editing,
  onDone,
}: {
  initial: Draft;
  editing?: Position;
  onDone: () => void;
}) {
  const [d, setD] = useState<Draft>(initial);
  const [errors, setErrors] = useState<Partial<Record<keyof Draft, string>>>({});
  const save = useSavePosition();
  const toast = useToast();
  const set = (k: keyof Draft) => (e: { target: { value: string } }) => setD((x) => ({ ...x, [k]: e.target.value }));

  function submit(e: FormEvent) {
    e.preventDefault();
    const { body, errors: errs } = parse(d);
    setErrors(errs);
    if (!body) return;
    save.mutate(
      { id: editing?.id, body },
      {
        onSuccess: () => {
          toast.push({ kind: "success", title: editing ? `已更新 ${body.symbol}` : `已新增 ${body.symbol}` });
          onDone();
        },
        onError: (err) => toast.push({ kind: "error", title: "儲存失敗", body: errorMessage(err) }),
      },
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-md" noValidate>
      <div className="grid grid-cols-2 gap-md">
        <Field label="交易對 SYMBOL" htmlFor="pos-symbol" error={errors.symbol}>
          <Input id="pos-symbol" value={d.symbol} onChange={(e) => setD((x) => ({ ...x, symbol: e.target.value.toUpperCase() }))} invalid={!!errors.symbol} placeholder="BTCUSDT" spellCheck={false} />
        </Field>
        <Field label="方向 SIDE" htmlFor="pos-side">
          <Select id="pos-side" value={d.side} onChange={set("side")}>
            <option value="long">LONG 多單</option>
            <option value="short">SHORT 空單</option>
          </Select>
        </Field>
        <Field label="權重 WEIGHT %" htmlFor="pos-weight" error={errors.weight_pct}>
          <Input id="pos-weight" inputMode="decimal" value={d.weight_pct} onChange={set("weight_pct")} invalid={!!errors.weight_pct} placeholder="12.5" />
        </Field>
        <Field label="槓桿 LEVERAGE" htmlFor="pos-lev" error={errors.leverage}>
          <Input id="pos-lev" inputMode="decimal" value={d.leverage} onChange={set("leverage")} invalid={!!errors.leverage} placeholder="選填" />
        </Field>
        <Field label="進場價 ENTRY" htmlFor="pos-entry" error={errors.entry_price}>
          <Input id="pos-entry" inputMode="decimal" value={d.entry_price} onChange={set("entry_price")} invalid={!!errors.entry_price} placeholder="選填" />
        </Field>
        <Field label="備註 NOTE" htmlFor="pos-note">
          <Input id="pos-note" value={d.note} onChange={set("note")} placeholder="選填" className="font-body" />
        </Field>
      </div>
      <Caption>只記錄比例（佔組合 %），不記錄數量；送進 LLM 時預設脫敏。</Caption>
      <div className="flex justify-end gap-sm">
        <Button variant="ghost" onClick={onDone}>
          CANCEL 取消
        </Button>
        <Button type="submit" variant="primary" loading={save.isPending}>
          SAVE 儲存
        </Button>
      </div>
    </form>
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
  const gross = positions.reduce((s, p) => s + Math.abs(p.weight_pct), 0);
  const net = positions.reduce((s, p) => s + (p.side === "long" ? p.weight_pct : -p.weight_pct), 0);
  const longs = positions.filter((p) => p.side === "long").length;

  return (
    <>
      <PageHeader
        title="PORTFOLIO"
        subtitle={canWrite ? "手動持倉（全公司共用一份）" : "手動持倉（全公司共用一份）· 研究員為唯讀"}
        actions={
          canWrite ? (
            <Button variant="primary" onClick={() => setEditor({ open: true })}>
              + ADD <span className="zh">新增持倉</span>
            </Button>
          ) : (
            <span className="t-data-sm text-ink-muted">[READ ONLY]</span>
          )
        }
      />
      <div className="mb-lg grid grid-cols-2 gap-md md:gap-lg xl:grid-cols-4">
        <StatTile label="POSITIONS 持倉數" loading={q.isPending} value={fmtNum(positions.length, 0)} foot={<span>{longs} LONG · {positions.length - longs} SHORT</span>} />
        <StatTile label="GROSS 總曝險" loading={q.isPending} value={fmtPct(gross, 1)} deltaLabel="權重絕對值總和" />
        <StatTile
          label="NET 淨曝險"
          loading={q.isPending}
          value={
            <span className={net > 0 ? "text-market-up" : net < 0 ? "text-market-down" : ""}>
              {net > 0 ? "▲ +" : net < 0 ? "▼ " : ""}
              {fmtPct(net, 1)}
            </span>
          }
          deltaLabel="多 − 空"
        />
        <StatTile label="UPDATED 更新" loading={q.isPending} value={<span className="text-[18px]">{positions.length ? fmtDateTime(positions.map((p) => p.updated_at).sort().at(-1)).slice(5) : DASH}</span>} deltaLabel="TPE" />
      </div>

      <Panel title="POSITIONS 持倉" bodyClassName="p-lg max-md:px-0">
        {q.isPending ? (
          <SkeletonRows rows={4} cols={6} />
        ) : q.isError ? (
          <ErrorState message="無法取得持倉。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : positions.length === 0 ? (
          <EmptyState
            message="尚無持倉"
            action={
              canWrite ? (
                <Button onClick={() => setEditor({ open: true })}>
                  + ADD <span className="zh">新增第一筆</span>
                </Button>
              ) : undefined
            }
          />
        ) : (
          <div className="-mx-lg overflow-x-auto max-md:mx-0">
            <table className="data-table">
              <caption className="sr-only">持倉列表</caption>
              <thead>
                <tr>
                  <th scope="col" className="pl-lg">交易對</th>
                  <th scope="col">方向</th>
                  <th scope="col" className="num">權重 %</th>
                  <th scope="col" className="num max-md:hidden">進場價</th>
                  <th scope="col" className="num max-md:hidden">槓桿</th>
                  <th scope="col" className="max-md:hidden">備註</th>
                  <th scope="col" className="max-md:hidden">更新 TPE</th>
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
                    <td className="pl-lg">{p.symbol}</td>
                    <td>
                      <span className={p.side === "long" ? "text-market-up" : "text-market-down"}>
                        {p.side === "long" ? "▲ LONG" : "▼ SHORT"}
                      </span>
                    </td>
                    <td className="num" aria-label={`權重 ${p.weight_pct}%`}>{fmtNum(p.weight_pct, 2)}</td>
                    <td className="num max-md:hidden" aria-label="進場價 USDT">{fmtPrice(p.entry_price)}</td>
                    <td className="num max-md:hidden">{p.leverage == null ? DASH : `${fmtNum(p.leverage, 1)}x`}</td>
                    <td className="t-body-sm wrap max-w-[240px] text-ink-muted max-md:hidden">{p.note ?? DASH}</td>
                    <td className="t-data-sm text-ink-muted max-md:hidden">{fmtDateTime(p.updated_at)}</td>
                    {canWrite && (
                      <td className="num pr-lg">
                        <div className="flex justify-end gap-xs">
                          <Button size="sm" variant="ghost" onClick={() => setEditor({ open: true, editing: p })} aria-label={`編輯 ${p.symbol}`}>
                            EDIT
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setToDelete(p)} aria-label={`刪除 ${p.symbol}`} className="hover:!text-semantic-danger">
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
        )}
      </Panel>

      <Dialog
        open={editor.open}
        onOpenChange={(open) => setEditor((s) => ({ ...s, open }))}
        title={editor.editing ? `編輯持倉 ${editor.editing.symbol}` : "新增持倉"}
      >
        {editor.open && (
          <PositionForm
            key={editor.editing?.id ?? "new"}
            initial={editor.editing ? toDraft(editor.editing) : EMPTY}
            editing={editor.editing}
            onDone={() => setEditor({ open: false })}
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
