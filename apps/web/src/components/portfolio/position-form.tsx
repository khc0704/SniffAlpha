"use client";

import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { useSavePosition, type PositionInput } from "@/lib/queries";
import type { Position } from "@/lib/types";
import { Button, Caption, Field, Input, Select } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";

type Draft = {
  symbol: string;
  side: "long" | "short";
  weight_pct: string;
  entry_price: string;
  leverage: string;
  note: string;
};

type DraftErrors = Partial<Record<keyof Draft, string>>;

export const NOTE_MAX = 200;

const EMPTY: Draft = { symbol: "", side: "long", weight_pct: "", entry_price: "", leverage: "", note: "" };

function toDraft(p: Position | undefined): Draft {
  if (!p) return EMPTY;
  return {
    symbol: p.symbol,
    side: p.side,
    weight_pct: String(p.weight_pct),
    entry_price: p.entry_price == null ? "" : String(p.entry_price),
    leverage: p.leverage == null ? "" : String(p.leverage),
    note: p.note ?? "",
  };
}

function optionalNumber(raw: string): number | null | "invalid" {
  const t = raw.trim().replace(/,/g, "");
  if (t === "") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : "invalid";
}

export function normalizeSymbol(raw: string) {
  const s = raw.trim().toUpperCase().replace(/[-/\s]/g, "");
  return s && !s.endsWith("USDT") ? `${s}USDT` : s;
}

export function validatePosition(d: Draft): { body?: PositionInput; errors: DraftErrors } {
  const errors: DraftErrors = {};
  const symbol = normalizeSymbol(d.symbol);
  if (!symbol) errors.symbol = "請輸入交易對";
  else if (!/^[A-Z0-9]{1,16}USDT$/.test(symbol)) errors.symbol = "格式為 Binance 現貨 USDT 交易對，例如 BTCUSDT";

  const weight = optionalNumber(d.weight_pct);
  if (weight === null) errors.weight_pct = "請輸入權重（佔組合 %）";
  else if (weight === "invalid" || weight < 0 || weight > 1000) errors.weight_pct = "權重需為 0–1000 的數字";

  const entry = optionalNumber(d.entry_price);
  if (entry === "invalid" || (entry !== null && entry <= 0)) errors.entry_price = "均價需為大於 0 的數字";

  const lev = optionalNumber(d.leverage);
  if (lev === "invalid" || (lev !== null && (lev <= 0 || lev > 200))) errors.leverage = "槓桿需介於 0 與 200 之間";

  if (d.note.length > NOTE_MAX) errors.note = `備註最多 ${NOTE_MAX} 字`;

  if (Object.keys(errors).length) return { errors };
  return {
    errors,
    body: {
      symbol,
      side: d.side,
      weight_pct: weight as number,
      entry_price: entry as number | null,
      leverage: lev as number | null,
      note: d.note.trim() || null,
    },
  };
}

export function PositionForm({
  editing,
  onDone,
  onDelete,
}: {
  editing?: Position;
  onDone: () => void;
  onDelete?: (p: Position) => void;
}) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(editing));
  const [errors, setErrors] = useState<DraftErrors>({});
  const save = useSavePosition();
  const toast = useToast();

  const update = (k: keyof Draft, value: string) => {
    setDraft((x) => ({ ...x, [k]: value }));
    if (errors[k]) setErrors((x) => ({ ...x, [k]: undefined }));
  };

  const bind = (k: keyof Draft) => ({
    value: draft[k],
    onChange: (e: { target: { value: string } }) => update(k, e.target.value),
    invalid: !!errors[k],
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    const { body, errors: found } = validatePosition(draft);
    setErrors(found);
    if (!body) return;
    save.mutate(
      { id: editing?.id, body },
      {
        onSuccess: (p) => {
          toast.push({ kind: "success", title: editing ? `已更新 ${p.symbol}` : `已新增 ${p.symbol}` });
          onDone();
        },
        onError: (err) => {
          if (err instanceof ApiError && err.code === "unknown_symbol") setErrors({ symbol: err.detail });
          else toast.push({ kind: "error", title: "儲存失敗", body: errorMessage(err) });
        },
      },
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-md" noValidate>
      <div className="grid grid-cols-1 gap-md md:grid-cols-2">
        <Field label="交易對 SYMBOL" htmlFor="pos-symbol" error={errors.symbol} hint="輸入 BTC 會自動補成 BTCUSDT">
          <Input
            id="pos-symbol"
            {...bind("symbol")}
            onChange={(e) => update("symbol", e.target.value.toUpperCase())}
            onBlur={() => setDraft((x) => ({ ...x, symbol: normalizeSymbol(x.symbol) }))}
            placeholder="BTCUSDT"
            autoComplete="off"
            spellCheck={false}
            autoFocus={!editing}
          />
        </Field>
        <Field label="方向 SIDE" htmlFor="pos-side">
          <Select
            id="pos-side"
            value={draft.side}
            onChange={(e) => setDraft((x) => ({ ...x, side: e.target.value as Draft["side"] }))}
          >
            <option value="long">▲ LONG 多單</option>
            <option value="short">▼ SHORT 空單</option>
          </Select>
        </Field>
        <Field label="權重 WEIGHT %" htmlFor="pos-weight" error={errors.weight_pct} hint="佔組合比例，例如 12.5">
          <Input id="pos-weight" inputMode="decimal" {...bind("weight_pct")} placeholder="12.5" autoComplete="off" />
        </Field>
        <Field label="槓桿 LEVERAGE" htmlFor="pos-lev" error={errors.leverage} hint="選填">
          <Input id="pos-lev" inputMode="decimal" {...bind("leverage")} placeholder="1" autoComplete="off" />
        </Field>
        <Field label="進場均價 AVG ENTRY · USDT" htmlFor="pos-entry" error={errors.entry_price} hint="選填；有均價才會計算損益">
          <Input id="pos-entry" inputMode="decimal" {...bind("entry_price")} placeholder="90000" autoComplete="off" />
        </Field>
        <Field label="備註 NOTE" htmlFor="pos-note" error={errors.note} hint={`${draft.note.length}/${NOTE_MAX}`}>
          <Input id="pos-note" {...bind("note")} placeholder="選填" className="font-body" maxLength={NOTE_MAX + 20} />
        </Field>
      </div>
      <Caption>只記錄佔組合的比例，不記錄實際數量；送進 LLM 時以脫敏比例呈現。</Caption>
      <div className="flex flex-wrap justify-end gap-sm">
        {editing && onDelete && (
          <Button variant="danger" className="mr-auto" onClick={() => onDelete(editing)}>
            DELETE <span className="zh">刪除</span>
          </Button>
        )}
        <Button variant="ghost" onClick={onDone}>
          CANCEL <span className="zh">取消</span>
        </Button>
        <Button type="submit" variant="primary" loading={save.isPending}>
          {editing ? "SAVE" : "ADD"} <span className="zh">{editing ? "儲存變更" : "新增持倉"}</span>
        </Button>
      </div>
    </form>
  );
}
