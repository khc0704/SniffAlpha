"use client";

import * as RD from "@radix-ui/react-dialog";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { errorMessage } from "@/lib/api";
import { fmtDateTime, fmtPrice } from "@/lib/format";
import { useDecision, useUpdateDecision } from "@/lib/queries";
import type { Decision, DecisionPatch, DecisionStatus } from "@/lib/types";
import {
  Button,
  Change,
  DirectionBadge,
  ErrorState,
  Field,
  Input,
  SectionLabel,
  Select,
  Skeleton,
  TickerChip,
  useFieldId,
} from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { useCurrentUser } from "@/components/shell/app-shell";
import {
  ActionBadge,
  ACTION_LABEL,
  canEditDecision,
  DecisionStatusBadge,
  HitMark,
  isReviewDue,
  OutcomeState,
  ReviewDueBadge,
  STATUS_LABEL,
  STATUSES,
  THESIS_MAX,
  useTodayTpe,
} from "./decision-meta";

function Block({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-xs">
      <SectionLabel as="h3">{label}</SectionLabel>
      {children}
    </section>
  );
}

function Prose({ text, empty }: { text: string | null; empty: string }) {
  if (!text) return <p className="t-body-sm text-ink-faint">{empty}</p>;
  return <p className="t-body whitespace-pre-wrap break-words text-ink">{text}</p>;
}

function UpdateForm({ decision }: { decision: Decision }) {
  const update = useUpdateDecision();
  const toast = useToast();
  const [status, setStatus] = useState<DecisionStatus>(decision.status);
  const [reviewAt, setReviewAt] = useState(decision.review_at ?? "");
  const [invalidation, setInvalidation] = useState(decision.invalidation ?? "");
  const [outcome, setOutcome] = useState(decision.outcome_note ?? "");
  const [error, setError] = useState<string | null>(null);
  const ids = {
    status: useFieldId("upd-status"),
    review: useFieldId("upd-review"),
    invalidation: useFieldId("upd-invalidation"),
    outcome: useFieldId("upd-outcome"),
  };

  const patch: DecisionPatch = {};
  if (status !== decision.status) patch.status = status;
  if ((reviewAt || null) !== decision.review_at) patch.review_at = reviewAt || null;
  if ((invalidation.trim() || null) !== decision.invalidation) patch.invalidation = invalidation.trim() || null;
  if ((outcome.trim() || null) !== decision.outcome_note) patch.outcome_note = outcome.trim() || null;
  const dirty = Object.keys(patch).length > 0;

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!dirty) return;
    setError(null);
    update.mutate(
      { id: decision.id, body: patch },
      {
        onSuccess: () => toast.push({ kind: "success", title: `已更新決策 #${decision.id}` }),
        onError: (err) => setError(errorMessage(err)),
      },
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-lg" aria-label="更新決策">
      <div className="grid gap-lg sm:grid-cols-2">
        <Field label="狀態 STATUS" htmlFor={ids.status}>
          <Select id={ids.status} value={status} onChange={(e) => setStatus(e.target.value as DecisionStatus)}>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s].en} {STATUS_LABEL[s].zh}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="檢討日 REVIEW" htmlFor={ids.review}>
          <Input id={ids.review} type="date" value={reviewAt} onChange={(e) => setReviewAt(e.target.value)} />
        </Field>
      </div>
      <Field label="失效條件 INVALIDATION" htmlFor={ids.invalidation}>
        <textarea
          id={ids.invalidation}
          className="input"
          value={invalidation}
          maxLength={THESIS_MAX}
          placeholder="什麼情況代表我錯了？"
          onChange={(e) => setInvalidation(e.target.value)}
        />
      </Field>
      <Field label="事後備註 OUTCOME" htmlFor={ids.outcome}>
        <textarea
          id={ids.outcome}
          className="input"
          value={outcome}
          maxLength={THESIS_MAX}
          placeholder="結果如何？當初的判斷哪裡對、哪裡錯？"
          onChange={(e) => setOutcome(e.target.value)}
        />
      </Field>
      {error && (
        <p className="t-body-sm text-semantic-danger" role="alert">
          {error}
        </p>
      )}
      <div className="flex justify-end">
        <Button type="submit" variant="primary" loading={update.isPending} disabled={!dirty}>
          SAVE <span className="zh">儲存更新</span>
        </Button>
      </div>
    </form>
  );
}

function DrawerBody({ decision }: { decision: Decision }) {
  const user = useCurrentUser();
  const today = useTodayTpe();
  const editable = canEditDecision(user, decision);
  const meta: [string, ReactNode][] = [
    ["CREATED", `${fmtDateTime(decision.created_at)} TPE · ${decision.created_by?.username ?? ""}`],
    ["UPDATED", `${fmtDateTime(decision.updated_at)} TPE`],
  ];

  return (
    <div className="flex flex-col gap-xl">
      <div className="grid grid-cols-3 gap-px overflow-hidden rounded-xs border border-hairline bg-hairline">
        {[
          ["決策時價格", <span key="p" className="t-data text-ink">{fmtPrice(decision.price_at_decision)}</span>],
          ["現價", <span key="n" className="t-data text-ink">{fmtPrice(decision.price_now)}</span>],
          ["決策後漲跌", <Change key="c" value={decision.ret_since_pct} className="t-data" />],
        ].map(([label, value]) => (
          <div key={label as string} className="flex flex-col gap-xxs bg-surface-1 px-md py-sm">
            <span className="t-label text-ink-muted">
              <span className="zh">{label}</span>
            </span>
            {value}
          </div>
        ))}
      </div>

      <Block label="THESIS 論點">
        <Prose text={decision.thesis} empty="—" />
      </Block>
      <Block label="INVALIDATION 失效條件">
        <Prose text={decision.invalidation} empty="未設定失效條件" />
      </Block>
      <Block label="LINKED REPORT 連結報告">
        {decision.report_id != null ? (
          <div className="flex flex-col gap-sm">
            <Link
              href={`/reports/${decision.report_id}`}
              className="flex flex-wrap items-center gap-sm rounded-xs border border-hairline bg-surface-1 p-md no-underline hover:border-primary-dim"
            >
              <span className="t-label text-ink-muted">#{decision.report_id}</span>
              <DirectionBadge direction={decision.report_direction} />
              <span className="t-body-sm min-w-0 flex-1 text-ink">{decision.report_title ?? `報告 #${decision.report_id}`}</span>
              <span className="t-data-sm text-primary">OPEN →</span>
            </Link>
            {decision.report_outcome && (
              <div className="flex flex-wrap items-center gap-x-md gap-y-xs rounded-xs border border-hairline bg-surface-1 px-md py-sm" aria-label="報告結果">
                <span className="t-label text-ink-muted">
                  RESULT <span className="zh">報告結果</span>
                </span>
                <DirectionBadge direction={decision.report_outcome.direction} />
                <span className="t-data-sm flex items-center gap-xxs text-ink-muted">
                  命中 <HitMark hit={decision.report_outcome.hit} className="ml-xxs" />
                </span>
                <span className="t-data-sm flex items-center gap-xs text-ink-muted">
                  報告後 <Change value={decision.report_outcome.ret_since_pct} className="t-data" />
                </span>
                <span className="ml-auto">
                  <OutcomeState outcome={decision.report_outcome} />
                </span>
              </div>
            )}
          </div>
        ) : (
          <p className="t-body-sm text-ink-faint">未連結報告</p>
        )}
      </Block>
      <div className="grid gap-xl sm:grid-cols-2">
        <Block label="REVIEW 檢討日">
          <p className="t-data flex flex-wrap items-center gap-sm text-ink">
            {decision.review_at ?? <span className="text-ink-faint">未設定</span>}
            {isReviewDue(decision, today) && <ReviewDueBadge />}
          </p>
        </Block>
        <Block label="TAGS 標籤">
          {decision.tags.length > 0 ? (
            <div className="flex flex-wrap gap-xs">
              {decision.tags.map((t) => (
                <span key={t} className="badge badge-tag">
                  #{t}
                </span>
              ))}
            </div>
          ) : (
            <p className="t-body-sm text-ink-faint">—</p>
          )}
        </Block>
      </div>
      <Block label="OUTCOME 事後備註">
        <Prose text={decision.outcome_note} empty="尚未填寫" />
      </Block>

      <dl className="t-data-sm grid grid-cols-[max-content_1fr] gap-x-lg gap-y-xs border-t border-hairline pt-lg">
        {meta.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-ink-muted">{k}</dt>
            <dd className="text-ink">{v}</dd>
          </div>
        ))}
      </dl>

      <section className="flex flex-col gap-md border-t border-hairline pt-lg" aria-label="更新">
        <SectionLabel as="h3">UPDATE 更新</SectionLabel>
        {editable ? (
          <UpdateForm key={decision.updated_at} decision={decision} />
        ) : (
          <p className="t-body-sm text-ink-muted">
            <span className="t-label mr-sm text-ink-faint">READ ONLY</span>
            只有建立者或 admin 可以更新這筆決策{user?.role === "researcher" ? "；研究員為唯讀" : ""}。
          </p>
        )}
      </section>
    </div>
  );
}

export function DecisionDrawer({
  id,
  initial,
  onClose,
}: {
  id: number | null;
  initial?: Decision;
  onClose: () => void;
}) {
  const q = useDecision(id);
  const decision = q.data ?? (initial && initial.id === id ? initial : undefined);

  return (
    <RD.Root open={id != null} onOpenChange={(o) => !o && onClose()}>
      <RD.Portal>
        <RD.Overlay className="fixed inset-0 z-50 bg-canvas/70" />
        <RD.Content
          className="drawer-in fixed top-0 right-0 bottom-0 z-50 flex w-full flex-col border-l border-hairline-strong bg-surface-2 shadow-[var(--shadow-level-3)] max-w-[560px]"
          aria-describedby={undefined}
        >
          <header className="flex items-start gap-md border-b border-hairline px-xl py-lg">
            <div className="flex min-w-0 flex-1 flex-col gap-sm">
              <RD.Title className="t-label text-ink-muted">
                <span className="text-primary-dim">{"//"}</span> DECISION #{id}
              </RD.Title>
              {decision && (
                <div className="flex flex-wrap items-center gap-sm">
                  <TickerChip symbol={decision.symbol} href={`/coins/${decision.symbol}`} />
                  <ActionBadge action={decision.action} />
                  <span className="zh t-body-sm text-ink-muted">{ACTION_LABEL[decision.action].zh}</span>
                  <DecisionStatusBadge status={decision.status} />
                </div>
              )}
            </div>
            <RD.Close className="btn btn-ghost btn-sm" aria-label="關閉">
              ✕
            </RD.Close>
          </header>
          <div className="min-h-0 flex-1 overflow-y-auto px-xl py-lg">
            {decision ? (
              <DrawerBody decision={decision} />
            ) : q.isError ? (
              <ErrorState message="無法取得這筆決策。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
            ) : (
              <div className="flex flex-col gap-md" aria-busy="true">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-24 w-full" />
                <Skeleton className="h-16 w-full" />
              </div>
            )}
          </div>
        </RD.Content>
      </RD.Portal>
    </RD.Root>
  );
}
