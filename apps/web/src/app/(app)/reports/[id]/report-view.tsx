"use client";

import clsx from "clsx";
import Link from "next/link";
import { useCallback, useMemo, useState, type ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { ApiError, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useFeedback, useReport } from "@/lib/queries";
import type { Evidence, Rating, Report, ReportStep } from "@/lib/types";
import {
  Button,
  ConfidenceBadge,
  DirectionBadge,
  EmptyState,
  ErrorState,
  HudCorners,
  Panel,
  SectionLabel,
  Skeleton,
  StatusLight,
  TickerChip,
  Zh,
} from "@/components/ui/primitives";

import { useToast } from "@/components/ui/toast";
import { EvidenceChips, EvidenceRows, evidenceDomId, groupEvidence, groupLabel } from "@/components/evidence/evidence";
import { HORIZON_LABEL, REPORT_TYPE_LABEL, ReportStatusTag } from "@/components/report/report-status";
import { LogDecisionButton } from "@/components/decisions/log-decision";

type Select = (id: string) => void;

function durationOf(s: ReportStep): string {
  if (!s.started_at || !s.finished_at) return "";
  const ms = new Date(s.finished_at).getTime() - new Date(s.started_at).getTime();
  return ms >= 0 ? `${(ms / 1000).toFixed(1)}s` : "";
}

const STEP_STATUS: Record<ReportStep["status"], { text: string; cls: string }> = {
  pending: { text: "WAIT", cls: "text-ink-muted" },
  running: { text: "RUN…", cls: "text-accent-magenta" },
  ok: { text: "OK", cls: "text-semantic-success" },
  error: { text: "ERR", cls: "text-semantic-danger" },
  skipped: { text: "SKIP", cls: "text-accent-yellow" },
};

function StepLog({ steps }: { steps: ReportStep[] }) {
  if (steps.length === 0) return <p className="t-code text-ink-muted">&gt; waiting for worker…</p>;
  return (
    <ol className="t-code flex flex-col gap-xxs" aria-label="生成步驟">
      {steps.map((s) => {
        const st = STEP_STATUS[s.status] ?? STEP_STATUS.pending;
        const verb = s.kind === "skill" ? "running skill" : s.kind === "synthesis" ? "synthesizing" : s.kind === "validation" ? "validating" : "building";
        return (
          <li
            key={`${s.kind}-${s.name}`}
            className={clsx("pl-[2ch] -indent-[2ch]", s.status === "pending" ? "text-ink-muted" : "text-ink")}
          >
            <span className="text-primary-dim">&gt; </span>
            {verb}: <span className="text-primary">{s.name}</span>
            <span className="text-ink-muted"> … </span>
            <span className={st.cls}>{st.text}</span>
            {durationOf(s) && <span className="text-ink-muted"> {durationOf(s)}</span>}
            {s.error && <span className="block indent-0 text-semantic-danger">{s.error}</span>}
          </li>
        );
      })}
    </ol>
  );
}

function Generating({ report }: { report: Report }) {
  const done = report.steps.filter((s) => s.status === "ok" || s.status === "skipped" || s.status === "error").length;
  const total = report.steps.length;
  return (
    <div className="glow-magenta">
      <div className="frame frame-raised chamfer-lg [--frame-border:var(--color-accent-magenta)]">
        <div className="frame-inner scan-sweep flex flex-col gap-lg p-xl">
          <div className="h-[2px] w-full overflow-hidden bg-surface-3" role="progressbar" aria-label="報告生成進度" aria-valuemin={0} aria-valuemax={total || 1} aria-valuenow={done}>
            <div className="progress-indeterminate h-full" style={{ width: total ? `${Math.max(8, (done / total) * 100)}%` : "100%" }} />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-md">
            <h2 className="t-title text-ink">
              <span className="t-label mr-sm text-accent-magenta">[GENERATING]</span>
              <span className="zh">報告生成中</span>
            </h2>
            <span className="t-data-sm text-ink-muted">
              {done}/{total || "?"} STEPS · {report.provider} · {report.model}
            </span>
          </div>
          <div className="rounded-xs border border-hairline bg-canvas p-md">
            <StepLog steps={report.steps} />
          </div>
          <p className="t-caption text-ink-muted">每 1.5 秒自動更新。可以離開此頁，報告會在背景完成。</p>
        </div>
      </div>
    </div>
  );
}

const WARNING_KIND = new Map<string, string>([
  ["direction", "方向疑慮"],
  ["news_number", "數字僅見於新聞標題"],
  ["wording", "用詞"],
]);

const asText = (v: unknown) => (typeof v === "string" ? v : v == null ? "" : String(v));

function warningLabel(kind: unknown) {
  const k = asText(kind);
  return WARNING_KIND.get(k) ?? (k ? `其他（${k}）` : "其他");
}

function ValidationBanner({ report }: { report: Report }) {
  const v = report.validation;
  if (!v) return null;
  const ok = v.passed;
  const warnings = v.warnings ?? [];
  const evidenceIssues = !ok || warnings.some((w) => w.kind !== "wording");
  return (
    <div
      className={clsx(
        "flex flex-col gap-xs rounded-xs border bg-surface-1 px-md py-sm",
        ok && warnings.length === 0 ? "border-hairline" : "border-semantic-warning/70",
      )}
      role={ok ? "status" : "alert"}
    >
      <p className="t-data-sm">
        {ok ? (
          <span className="text-semantic-success">[VALIDATED]</span>
        ) : (
          <span className="text-semantic-warning">[CHECK FAILED]</span>
        )}{" "}
        <span className="text-ink">
          {v.numbers_traced}/{v.numbers_total} numbers traced
        </span>
        {v.unknown_evidence_ids.length > 0 && <span className="text-semantic-warning"> · {v.unknown_evidence_ids.length} unknown evidence ids</span>}
        {warnings.length > 0 && <span className="text-semantic-warning"> · {warnings.length} warnings</span>}
      </p>
      {(!ok || warnings.length > 0) && (
        <div className="t-body-sm flex flex-col gap-xxs text-ink-muted">
          {v.untraced.length > 0 && (
            <p>
              未追溯到證據的數字：
              {v.untraced.map((n) => (
                <code key={n} className="t-data-sm mx-xxs rounded-xs bg-surface-3 px-xs text-semantic-warning">
                  {n}
                </code>
              ))}
            </p>
          )}
          {v.unknown_evidence_ids.length > 0 && (
            <p>
              快照中不存在的證據編號：
              {v.unknown_evidence_ids.map((n) => (
                <code key={n} className="t-data-sm mx-xxs rounded-xs bg-surface-3 px-xs text-semantic-warning">
                  {n}
                </code>
              ))}
            </p>
          )}
          {warnings.length > 0 && (
            <ul className="flex flex-col gap-xxs">
              {warnings.map((w, i) => (
                <li key={i}>
                  <span className="t-data-sm mr-xs text-semantic-warning">[WARN]</span>
                  <span className="mr-sm text-semantic-warning">{warningLabel(w.kind)}</span>
                  {asText(w.token) && <code className="t-data-sm mr-sm rounded-xs bg-surface-3 px-xs text-ink">{asText(w.token)}</code>}
                  {asText(w.message)}
                </li>
              ))}
            </ul>
          )}
          <p className="t-caption mt-xxs">
            {evidenceIssues
              ? "這些項目無法完全對應到快照證據，閱讀時請自行查核。"
              : "自動檢查發現用詞問題（簡體字或確定性語氣），閱讀時請留意。"}
          </p>
        </div>
      )}
    </div>
  );
}

function Block({ title, children, accent }: { title: string; children: ReactNode; accent?: "magenta" }) {
  return (
    <Panel title={title}>
      {accent === "magenta" ? (
        <div className="border-l-2 border-accent-magenta pl-lg">{children}</div>
      ) : (
        children
      )}
    </Panel>
  );
}

function AgreeMark({ agrees }: { agrees: boolean | null }) {
  if (agrees === true)
    return (
      <span className="text-market-up" aria-label="印證">
        ✓<span className="t-caption ml-xs max-md:hidden">印證</span>
      </span>
    );
  if (agrees === false)
    return (
      <span className="text-market-down" aria-label="矛盾">
        ✕<span className="t-caption ml-xs max-md:hidden">矛盾</span>
      </span>
    );
  return (
    <span className="text-ink-muted" aria-label="中性">
      —<span className="t-caption ml-xs max-md:hidden">中性</span>
    </span>
  );
}

function useMarkdownComponents(index: Map<string, Evidence>, onSelect: Select): Components {
  return useMemo<Components>(
    () => ({
      code({ children, className, ...rest }) {
        const text = String(children ?? "").trim();
        if (!className && index.has(text)) {
          return <EvidenceChips ids={[text]} index={index} onSelect={onSelect} />;
        }
        return (
          <code className={className} {...rest}>
            {children}
          </code>
        );
      },
      a({ children, href }) {
        return (
          <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
          </a>
        );
      },
    }),
    [index, onSelect],
  );
}

function ReportBody({ report, onSelect }: { report: Report; onSelect: Select }) {
  const out = report.output!;
  const index = useMemo(() => new Map(report.evidence.map((e) => [e.id, e])), [report.evidence]);
  const md = useMarkdownComponents(index, onSelect);
  const chips = (ids: string[] | undefined) => <EvidenceChips ids={ids} index={index} onSelect={onSelect} className="ml-xs" />;

  return (
    <div className="flex flex-col gap-lg">
      <div className="frame frame-raised chamfer-lg hud">
        <HudCorners chamfer="lg" />
        <section className="frame-inner flex flex-col gap-md p-xl max-md:p-lg" aria-label="結論">
          <div className="flex flex-wrap items-center gap-sm">
            <SectionLabel as="span">CONCLUSION 結論</SectionLabel>
            <DirectionBadge direction={out.direction} />
            <ConfidenceBadge confidence={out.confidence} />
            <span className="badge badge-tag"><Zh>{HORIZON_LABEL[out.horizon] ?? out.horizon}</Zh></span>
          </div>
          <p className="t-headline text-ink">{out.summary}</p>
          <p className="t-body text-ink-muted">
            <span className="t-label mr-sm text-ink-muted"><Zh>信心度理由</Zh></span>
            {out.confidence_reason}
          </p>
        </section>
      </div>

      <Block title="KEY EVIDENCE 關鍵證據">
        <ol className="flex flex-col gap-sm">
          {out.key_evidence.map((k, i) => (
            <li key={i} className="t-body-lg flex gap-md">
              <span className="t-data-sm mt-[5px] flex-none text-primary-dim">{String(i + 1).padStart(2, "0")}</span>
              <span>
                {k.claim}
                {chips(k.evidence_ids)}
              </span>
            </li>
          ))}
        </ol>
      </Block>

      {out.cross_validation.length > 0 && (
        <Panel title="CROSS-VALIDATION 交叉驗證矩陣" bodyClassName="p-lg max-md:px-0">
          <div className="-mx-lg overflow-x-auto max-md:mx-0">
            <table className="data-table">
              <caption className="sr-only">交叉驗證矩陣：訊號、方向、是否印證、證據</caption>
              <thead>
                <tr>
                  <th scope="col" className="pl-lg"><Zh>訊號 SIGNAL</Zh></th>
                  <th scope="col"><Zh>方向</Zh></th>
                  <th scope="col" className="max-md:pr-lg"><Zh>印證</Zh></th>
                  <th scope="col" className="pr-lg max-md:hidden"><Zh>證據 EVIDENCE</Zh></th>
                </tr>
              </thead>
              <tbody>
                {out.cross_validation.map((row, i) => (
                  <tr key={i}>
                    <td className="wrap t-body pl-lg align-top md:min-w-[200px]">
                      <div className="flex flex-col gap-xs py-sm">
                        <div className="text-ink">{row.signal}</div>
                        {row.note && <div className="t-body-sm text-ink-muted">{row.note}</div>}
                        <div className="md:hidden">
                          <EvidenceChips ids={row.evidence_ids} index={index} onSelect={onSelect} />
                        </div>
                      </div>
                    </td>
                    <td className="align-top">
                      <div className="py-sm">
                        <DirectionBadge direction={row.direction} />
                      </div>
                    </td>
                    <td className="align-top">
                      <div className="py-sm">
                        <AgreeMark agrees={row.agrees} />
                      </div>
                    </td>
                    <td className="wrap min-w-[180px] pr-lg align-top max-md:hidden">
                      <div className="py-sm">
                        <EvidenceChips ids={row.evidence_ids} index={index} onSelect={onSelect} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      {out.counter_arguments.length > 0 && (
        <Block title="COUNTER-ARGUMENTS 反方論點" accent="magenta">
          <ul className="flex flex-col gap-sm">
            {out.counter_arguments.map((c, i) => (
              <li key={i} className="t-body-lg">
                {c.point}
                {chips(c.evidence_ids)}
              </li>
            ))}
          </ul>
        </Block>
      )}

      {out.scenarios.length > 0 && (
        <Block title="SCENARIOS 情境與觸發條件">
          <div className="grid gap-md md:grid-cols-2">
            {out.scenarios.map((s, i) => (
              <div key={i} className="flex flex-col gap-xs rounded-xs border border-hairline bg-canvas/40 p-md">
                <h3 className="t-title text-ink">{s.name}</h3>
                <p className="t-body">
                  <span className="t-label mr-sm text-primary">TRIGGER</span>
                  {s.trigger}
                </p>
                <p className="t-body text-ink-muted">
                  <span className="t-label mr-sm text-ink-muted"><Zh>影響</Zh></span>
                  {s.implication}
                </p>
                {s.evidence_ids?.length > 0 && <EvidenceChips ids={s.evidence_ids} index={index} onSelect={onSelect} />}
              </div>
            ))}
          </div>
        </Block>
      )}

      {out.invalidation.length > 0 && (
        <Block title="INVALIDATION 失效條件">
          <ul className="flex flex-col gap-sm">
            {out.invalidation.map((c, i) => (
              <li key={i} className="t-body-lg flex gap-md">
                <span className="t-data-sm mt-[5px] flex-none text-semantic-warning" aria-hidden>
                  ✕
                </span>
                <span>
                  {c.condition}
                  {chips(c.evidence_ids)}
                </span>
              </li>
            ))}
          </ul>
        </Block>
      )}

      {out.portfolio_impact && (
        <Block title="PORTFOLIO IMPACT 對持倉的影響">
          <p className="t-body-lg mb-md">{out.portfolio_impact.summary}</p>
          {out.portfolio_impact.items.length > 0 && (
            <ul className="flex flex-col gap-xs">
              {out.portfolio_impact.items.map((it, i) => (
                <li key={i} className="t-body flex flex-wrap items-baseline gap-sm">
                  <TickerChip symbol={it.symbol} href={`/coins/${it.symbol}`} />
                  <span>{it.note}</span>
                </li>
              ))}
            </ul>
          )}
        </Block>
      )}

      {out.sections.length > 0 && (
        <Panel title="ANALYSIS 分項分析">
          <div className="flex flex-col gap-xl">
            {out.sections.map((s, i) => (
              <article key={i} className="flex flex-col gap-sm border-b border-hairline pb-xl last:border-b-0 last:pb-0">
                <h3 className="t-headline text-ink">{s.heading}</h3>
                {s.evidence_ids?.length > 0 && <EvidenceChips ids={s.evidence_ids} index={index} onSelect={onSelect} />}
                <div className="prose-report">
                  <ReactMarkdown remarkPlugins={[remarkGfm]} components={md}>
                    {s.body_md}
                  </ReactMarkdown>
                </div>
              </article>
            ))}
          </div>
        </Panel>
      )}

      <MetaPanel report={report} />
      <p className="t-caption text-ink-muted">{out.disclaimer}</p>
      <FeedbackBar report={report} />
    </div>
  );
}

function MetaPanel({ report }: { report: Report }) {
  const rows: [string, ReactNode][] = [
    ["PROVIDER", <>{report.provider}{report.is_mock && <span className="ml-sm"><StatusLight health="mock" label="MOCK" /></span>}</>],
    ["MODEL", report.model],
    ["AGENT", `${report.agent}@${report.agent_version}`],
    ["SNAPSHOT", report.snapshot_id != null ? `#${report.snapshot_id}` : "—"],
    ["CREATED", `${fmtDateTime(report.created_at)} TPE · ${report.created_by?.username ?? ""}`],
    ["COMPLETED", report.completed_at ? `${fmtDateTime(report.completed_at)} TPE` : "—"],
  ];
  return (
    <Panel title="DATA & MODEL 資料時間與模型資訊">
      <dl className="t-data-sm grid grid-cols-[max-content_1fr] gap-x-lg gap-y-xs">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-ink-muted">{k}</dt>
            <dd className="min-w-0 break-words text-ink">{v}</dd>
          </div>
        ))}
        <dt className="text-ink-muted">SKILLS</dt>
        <dd className="flex flex-wrap gap-xs text-ink">
          {Object.entries(report.skill_versions ?? {}).map(([k, v]) => (
            <span key={k} className="ticker-chip">
              {k}@{v}
            </span>
          ))}
        </dd>
      </dl>
      {report.steps.length > 0 && (
        <details className="mt-md">
          <summary className="t-data-sm cursor-pointer text-ink-muted hover:text-ink">▸ STEP LOG 步驟紀錄</summary>
          <div className="mt-sm rounded-xs border border-hairline bg-canvas p-md">
            <StepLog steps={report.steps} />
          </div>
        </details>
      )}
    </Panel>
  );
}

const RATINGS: { key: Rating; zh: string }[] = [
  { key: "useful", zh: "有用" },
  { key: "not_useful", zh: "沒用" },
  { key: "adopted", zh: "已採用" },
];

function FeedbackBar({ report }: { report: Report }) {
  const fb = useFeedback(report.id);
  const toast = useToast();
  return (
    <section aria-label="回饋" className="flex flex-wrap items-center gap-sm border-t border-hairline pt-lg">
      <SectionLabel as="span" className="mr-sm">
        FEEDBACK 回饋
      </SectionLabel>
      {RATINGS.map((r) => (
        <Button
          key={r.key}
          variant="secondary"
          aria-pressed={report.feedback.mine === r.key}
          loading={fb.isPending && fb.variables === r.key}
          disabled={fb.isPending}
          onClick={() =>
            fb.mutate(r.key, {
              onSuccess: () => toast.push({ kind: "success", title: `已記錄回饋：${r.zh}` }),
              onError: (err) => toast.push({ kind: "error", title: "回饋送出失敗", body: errorMessage(err) }),
            })
          }
        >
          <span className="zh">{r.zh}</span>
          <span className="t-data-sm opacity-80">{report.feedback[r.key]}</span>
        </Button>
      ))}
      <span className="ml-auto">
        <LogDecisionButton
          variant="primary"
          symbol={report.symbol}
          report={{ id: report.id, title: report.output?.title ?? null, direction: report.output?.direction ?? null }}
        />
      </span>
    </section>
  );
}

function EvidenceRail({
  report,
  highlight,
  open,
  onToggle,
}: {
  report: Report;
  highlight: { id: string; n: number } | null;
  open: boolean;
  onToggle: () => void;
}) {
  const groups = groupEvidence(report.evidence);
  return (
    <aside aria-label="證據欄" className="xl:sticky xl:top-[calc(var(--size-status-bar)+2px+var(--space-lg))] xl:max-h-[calc(100dvh-var(--size-status-bar)-2px-var(--space-xl))] xl:overflow-auto">
      <Panel
        title={`EVIDENCE 證據 · ${report.evidence.length}`}
        actions={
          <button type="button" className="t-data-sm text-ink-muted hover:text-ink xl:hidden" onClick={onToggle} aria-expanded={open}>
            {open ? "▾ 收合" : "▸ 展開"}
          </button>
        }
      >
        <div className={clsx(!open && "max-xl:hidden")}>
          {report.evidence.length === 0 ? (
            <p className="t-body-sm text-ink-muted">此報告沒有附帶證據。</p>
          ) : (
            groups.map(([g, items]) => (
              <div key={g} className="mb-md last:mb-0">
                <h3 className="t-label sticky top-0 z-[1] bg-surface-1 py-xs text-ink-muted">{groupLabel(g)}</h3>
                <EvidenceRows items={items} highlight={highlight} domIds />
              </div>
            ))
          )}
        </div>
      </Panel>
    </aside>
  );
}

export function ReportView({ id }: { id: number }) {
  const q = useReport(id);
  const [highlight, setHighlight] = useState<{ id: string; n: number } | null>(null);
  const [railOpen, setRailOpen] = useState(false);

  const onSelect = useCallback((evId: string) => {
    setRailOpen(true);
    setHighlight((h) => ({ id: evId, n: (h?.n ?? 0) + 1 }));
    window.requestAnimationFrame(() => {
      const el = document.getElementById(evidenceDomId(evId));
      if (el) {
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
      }
    });
  }, []);

  if (q.isPending) {
    return (
      <div className="flex flex-col gap-lg" aria-busy="true">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (q.isError) {
    const missing = q.error instanceof ApiError && q.error.status === 404;
    return (
      <Panel title="REPORT">
        {missing ? (
          <EmptyState
            message={`找不到報告 #${id}`}
            action={
              <Link href="/reports" className="btn btn-secondary">
                REPORTS <span className="zh">回到報告列表</span>
              </Link>
            }
          />
        ) : (
          <ErrorState message={`無法讀取報告 #${id}。`} detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        )}
      </Panel>
    );
  }

  const report = q.data;
  const title = report.output?.title ?? `${REPORT_TYPE_LABEL[report.type] ?? report.type}${report.symbol ? ` · ${report.symbol}` : ""}`;

  return (
    <>
      <header className="mb-xl flex flex-col gap-sm">
        <Link href="/reports" className="t-data-sm text-ink-muted no-underline hover:text-primary">
          ← REPORTS
        </Link>
        <div className="flex flex-wrap items-center gap-sm">
          <span className="t-data-sm text-ink-muted">REPORT #{report.id}</span>
          <span className="badge badge-tag"><Zh>{REPORT_TYPE_LABEL[report.type] ?? report.type}</Zh></span>
          {report.symbol && <TickerChip symbol={report.symbol} href={`/coins/${report.symbol}`} />}
          <ReportStatusTag status={report.status} />
          {report.is_mock && (
            <span className="t-data-sm" title="此報告由假模型產生，僅供流程展示">
              <StatusLight health="mock" label="MOCK" />
            </span>
          )}
        </div>
        <h1 className="t-headline text-ink">{title}</h1>
        <p className="t-caption text-ink-muted">
          {fmtDateTime(report.created_at)} TPE · {report.provider} / {report.model} · by {report.created_by?.username}
        </p>
      </header>

      {report.status === "queued" || report.status === "running" ? (
        <Generating report={report} />
      ) : report.status === "failed" ? (
        <Panel title="REPORT FAILED 報告失敗">
          <ErrorState message="報告生成失敗。可以回到單幣頁重新產生。" detail={report.error} />
          <div className="mt-md rounded-xs border border-hairline bg-canvas p-md">
            <StepLog steps={report.steps} />
          </div>
        </Panel>
      ) : !report.output ? (
        <Panel title="REPORT">
          <ErrorState message="報告已完成，但沒有輸出內容。" detail={report.error} />
        </Panel>
      ) : (
        <div className="grid grid-cols-1 gap-lg xl:grid-cols-12">
          <div className="flex min-w-0 flex-col gap-lg xl:col-span-8">
            <ValidationBanner report={report} />
            <ReportBody report={report} onSelect={onSelect} />
          </div>
          <div className="min-w-0 xl:col-span-4">
            <EvidenceRail report={report} highlight={highlight} open={railOpen} onToggle={() => setRailOpen((v) => !v)} />
          </div>
        </div>
      )}
    </>
  );
}
