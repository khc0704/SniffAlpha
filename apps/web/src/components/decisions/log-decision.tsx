"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { useCreateDecision } from "@/lib/queries";
import type { Decision, DecisionAction, Direction } from "@/lib/types";
import { Dialog } from "@/components/ui/dialog";
import { Button, DirectionBadge, Field, Input, Select, TickerChip, useFieldId } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { useCurrentUser } from "@/components/shell/app-shell";
import { ACTION_LABEL, ACTIONS, canLogDecision, parseTags, TAG_LEN_MAX, TAG_MAX, THESIS_MAX, useTodayTpe } from "./decision-meta";

export interface DecisionReportRef {
  id: number;
  title: string | null;
  direction: Direction | null;
}

type Errors = Partial<Record<"symbol" | "action" | "thesis" | "tags" | "form", string>>;

const SYMBOL_RE = /^[A-Z0-9]{2,20}$/;

function LogDecisionForm({
  symbol: presetSymbol,
  report: presetReport,
  onDone,
  onCancel,
}: {
  symbol?: string | null;
  report?: DecisionReportRef | null;
  onDone: (d: Decision) => void;
  onCancel: () => void;
}) {
  const create = useCreateDecision();
  const [symbol, setSymbol] = useState(presetSymbol ?? "");
  const [report, setReport] = useState(presetReport ?? null);
  const [action, setAction] = useState<DecisionAction | "">("");
  const [thesis, setThesis] = useState("");
  const [invalidation, setInvalidation] = useState("");
  const [reviewAt, setReviewAt] = useState("");
  const [tags, setTags] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const ids = {
    symbol: useFieldId("dec-symbol"),
    action: useFieldId("dec-action"),
    thesis: useFieldId("dec-thesis"),
    invalidation: useFieldId("dec-invalidation"),
    review: useFieldId("dec-review"),
    tags: useFieldId("dec-tags"),
  };
  const symbolLocked = Boolean(presetSymbol);
  const today = useTodayTpe();

  function validate(): Errors {
    const e: Errors = {};
    const sym = symbol.trim().toUpperCase();
    if (!SYMBOL_RE.test(sym)) e.symbol = "請輸入交易對，例如 BTCUSDT";
    if (!action) e.action = "請選擇動作";
    const t = thesis.trim();
    if (!t) e.thesis = "論點為必填";
    else if (t.length > THESIS_MAX) e.thesis = `論點最多 ${THESIS_MAX} 字`;
    const tagList = parseTags(tags);
    if (tagList.length > TAG_MAX) e.tags = `標籤最多 ${TAG_MAX} 個`;
    else if (tagList.some((x) => x.length > TAG_LEN_MAX)) e.tags = `每個標籤最多 ${TAG_LEN_MAX} 字`;
    return e;
  }

  function submit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    setErrors(e);
    if (Object.keys(e).length > 0 || !action) return;
    create.mutate(
      {
        symbol: symbol.trim().toUpperCase(),
        action,
        report_id: report?.id ?? null,
        thesis: thesis.trim(),
        invalidation: invalidation.trim() || null,
        review_at: reviewAt || null,
        tags: parseTags(tags),
      },
      {
        onSuccess: onDone,
        onError: (err) => {
          if (err instanceof ApiError && err.code === "unknown_symbol") setErrors({ symbol: "找不到此交易對（僅支援 Binance 現貨 USDT 交易對）" });
          else if (err instanceof ApiError && err.code === "unknown_report") setErrors({ form: "連結的報告不存在，請取消連結後再送出。" });
          else if (err instanceof ApiError && err.status === 403) setErrors({ form: "你的角色沒有記錄決策的權限（研究員為唯讀）。" });
          else setErrors({ form: errorMessage(err) });
        },
      },
    );
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-lg" aria-label="記錄決策">
      {report && (
        <div className="flex flex-col gap-xs rounded-xs border border-hairline bg-surface-2 p-md">
          <div className="flex flex-wrap items-center gap-sm">
            <span className="t-label text-ink-muted">REPORT #{report.id}</span>
            <DirectionBadge direction={report.direction} />
            <button type="button" className="t-data-sm ml-auto text-ink-muted hover:text-semantic-danger" onClick={() => setReport(null)}>
              UNLINK <span className="zh">取消連結</span>
            </button>
          </div>
          <Link href={`/reports/${report.id}`} className="t-body-sm text-ink no-underline hover:text-primary" target="_blank">
            {report.title ?? `報告 #${report.id}`}
          </Link>
        </div>
      )}

      <div className="grid gap-lg sm:grid-cols-2">
        <Field label="交易對 SYMBOL" htmlFor={ids.symbol} error={errors.symbol}>
          {symbolLocked ? (
            <span id={ids.symbol} className="flex h-[var(--size-control)] items-center">
              <TickerChip symbol={symbol} />
            </span>
          ) : (
            <Input
              id={ids.symbol}
              value={symbol}
              placeholder="BTCUSDT"
              spellCheck={false}
              autoComplete="off"
              invalid={Boolean(errors.symbol)}
              onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            />
          )}
        </Field>
        <Field label="動作 ACTION" htmlFor={ids.action} error={errors.action}>
          <Select
            id={ids.action}
            value={action}
            aria-invalid={Boolean(errors.action) || undefined}
            onChange={(e) => setAction(e.target.value as DecisionAction | "")}
          >
            <option value="">— 選擇動作 —</option>
            {ACTIONS.map((a) => (
              <option key={a} value={a}>
                {ACTION_LABEL[a].zh} {ACTION_LABEL[a].en}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <Field label="論點 THESIS" htmlFor={ids.thesis} error={errors.thesis} hint={`${thesis.trim().length}/${THESIS_MAX}`}>
        <textarea
          id={ids.thesis}
          className="input min-h-[120px]"
          value={thesis}
          maxLength={THESIS_MAX}
          placeholder="為什麼做這個決定？依據哪些證據？"
          aria-invalid={Boolean(errors.thesis) || undefined}
          aria-required
          onChange={(e) => setThesis(e.target.value)}
        />
      </Field>

      <Field label="失效條件 INVALIDATION" htmlFor={ids.invalidation} hint="選填">
        <textarea
          id={ids.invalidation}
          className="input"
          value={invalidation}
          maxLength={THESIS_MAX}
          placeholder="什麼情況代表我錯了？"
          onChange={(e) => setInvalidation(e.target.value)}
        />
      </Field>

      <div className="grid gap-lg sm:grid-cols-2">
        <Field label="檢討日 REVIEW" htmlFor={ids.review} hint="台北日期；到期仍為 OPEN 會標示 REVIEW DUE">
          <Input id={ids.review} type="date" value={reviewAt} min={today ?? undefined} onChange={(e) => setReviewAt(e.target.value)} />
        </Field>
        <Field label="標籤 TAGS" htmlFor={ids.tags} error={errors.tags} hint={`以逗號分隔，最多 ${TAG_MAX} 個`}>
          <Input
            id={ids.tags}
            value={tags}
            placeholder="swing, macro"
            spellCheck={false}
            autoComplete="off"
            invalid={Boolean(errors.tags)}
            onChange={(e) => setTags(e.target.value)}
          />
        </Field>
      </div>

      {errors.form && (
        <p className="t-body-sm rounded-xs border border-semantic-danger/60 bg-surface-1 px-md py-sm text-semantic-danger" role="alert">
          {errors.form}
        </p>
      )}

      <div className="flex flex-wrap justify-end gap-sm">
        <Button type="button" variant="ghost" onClick={onCancel}>
          CANCEL 取消
        </Button>
        <Button type="submit" variant="primary" loading={create.isPending}>
          LOG DECISION <span className="zh">記錄</span>
        </Button>
      </div>
    </form>
  );
}

export function LogDecisionDialog({
  open,
  onOpenChange,
  symbol,
  report,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  symbol?: string | null;
  report?: DecisionReportRef | null;
  onCreated?: (d: Decision) => void;
}) {
  const toast = useToast();
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      size="lg"
      title="記錄決策 LOG DECISION"
      description="寫下當下的判斷與依據，事後回來檢討。決策紀錄不可刪除。"
    >
      {open && (
        <LogDecisionForm
          symbol={symbol}
          report={report}
          onCancel={() => onOpenChange(false)}
          onDone={(d) => {
            toast.push({ kind: "success", title: `已記錄決策 #${d.id}`, body: `${d.symbol} · ${ACTION_LABEL[d.action].zh}` });
            onOpenChange(false);
            onCreated?.(d);
          }}
        />
      )}
    </Dialog>
  );
}

export function LogDecisionButton({
  symbol,
  report,
  variant = "secondary",
  onCreated,
}: {
  symbol?: string | null;
  report?: DecisionReportRef | null;
  variant?: "primary" | "secondary";
  onCreated?: (d: Decision) => void;
}) {
  const user = useCurrentUser();
  const [open, setOpen] = useState(false);
  if (!canLogDecision(user)) return null;
  return (
    <>
      <Button variant={variant} onClick={() => setOpen(true)}>
        LOG DECISION <span className="zh">記錄決策</span>
      </Button>
      <LogDecisionDialog open={open} onOpenChange={setOpen} symbol={symbol} report={report} onCreated={onCreated} />
    </>
  );
}
