"use client";

import clsx from "clsx";
import { ApiError, errorMessage } from "@/lib/api";
import { DASH } from "@/lib/format";
import { useLlmStatus } from "@/lib/queries";
import type { LlmStatus } from "@/lib/types";
import { Caption, ErrorState, Panel, SkeletonRows, StatusLight } from "@/components/ui/primitives";

type KeySource = LlmStatus["providers"][number]["key_source"];

export const KEY_SOURCE_LABEL: Record<NonNullable<KeySource>, { en: string; zh: string }> = {
  user: { en: "USER", zh: "個人 key" },
  org: { en: "ORG", zh: "公司 key" },
  env: { en: "ENV", zh: "環境變數" },
};

function KeySourceTag({ source }: { source: KeySource }) {
  if (!source) return <span className="text-ink-muted">{DASH}</span>;
  const s = KEY_SOURCE_LABEL[source];
  return (
    <span className="inline-flex items-center gap-sm whitespace-nowrap">
      <span className="badge badge-tag">{s.en}</span>
      <span className="t-body-sm zh text-ink-muted">{s.zh}</span>
    </span>
  );
}

function Availability({ provider, available }: { provider: string; available: boolean }) {
  if (provider === "mock") return <span className="t-data-sm text-accent-magenta">[OFFLINE]</span>;
  return available ? (
    <span className="t-data-sm text-semantic-success">✓ [READY]</span>
  ) : (
    <span className="t-data-sm text-ink-muted">✕ [NO KEY]</span>
  );
}

function ActiveProvider({ status }: { status: LlmStatus }) {
  const active = status.default_provider;
  const row = status.providers.find((p) => p.provider === active);
  const isMock = active === "mock";
  return (
    <dl className="mb-lg grid grid-cols-2 gap-x-lg gap-y-md border-b border-hairline pb-lg md:grid-cols-4">
      <div className="flex flex-col gap-xs">
        <dt className="t-label text-ink-muted">ACTIVE 目前供應商</dt>
        <dd className="t-data flex flex-wrap items-center gap-sm text-ink">
          {isMock ? <StatusLight health="mock" label="MOCK" /> : <span className="text-primary">{active}</span>}
        </dd>
      </div>
      <div className="flex flex-col gap-xs">
        <dt className="t-label text-ink-muted">MODEL 模型</dt>
        <dd className="t-data break-all text-ink">{row?.model ?? (isMock ? "mock-v1" : DASH)}</dd>
      </div>
      <div className="flex flex-col gap-xs">
        <dt className="t-label text-ink-muted">KEY 可用</dt>
        <dd className="t-data">
          {isMock ? (
            <span className="t-data-sm text-ink-muted">N/A · 不需 key</span>
          ) : (
            <Availability provider={active} available={row?.available ?? false} />
          )}
        </dd>
      </div>
      <div className="flex flex-col gap-xs">
        <dt className="t-label text-ink-muted">SOURCE 來源</dt>
        <dd>
          <KeySourceTag source={row?.key_source ?? null} />
        </dd>
      </div>
    </dl>
  );
}

export function LlmStatusPanel() {
  const q = useLlmStatus();
  const notReady = q.error instanceof ApiError && q.error.status === 404;

  return (
    <Panel title="LLM STATUS 模型狀態" actions={<span className="t-data-sm text-ink-muted">POLL 60s</span>}>
      {q.isPending ? (
        <SkeletonRows rows={3} cols={4} />
      ) : q.isError ? (
        <ErrorState
          compact
          message={notReady ? "後端尚未提供 LLM 設定端點（/api/llm/status）。" : "無法取得 LLM 狀態。"}
          detail={errorMessage(q.error)}
          onRetry={() => q.refetch()}
        />
      ) : (
        <>
          <ActiveProvider status={q.data} />
          {q.data.default_provider === "mock" && (
            <p className="t-body-sm mb-md text-ink-muted">
              <span className="t-data-sm mr-sm text-accent-magenta">[MOCK]</span>
              目前使用規則式假模型：離線、可重現，報告內容僅供展示流程。
            </p>
          )}
          <div className="-mx-lg overflow-x-auto">
            <table className="data-table">
              <caption className="sr-only">各 LLM 供應商可用狀態</caption>
              <thead>
                <tr>
                  <th scope="col" className="pl-lg">供應商 PROVIDER</th>
                  <th scope="col">狀態 STATUS</th>
                  <th scope="col">KEY 來源</th>
                  <th scope="col" className="pr-lg max-md:hidden">模型 MODEL</th>
                </tr>
              </thead>
              <tbody>
                {q.data.providers.map((p) => {
                  const active = p.provider === q.data.default_provider;
                  return (
                    <tr key={p.provider}>
                      <td className="pl-lg">
                        <span className={clsx("inline-flex items-center gap-sm", active ? "text-primary" : "text-ink")}>
                          {p.provider}
                          {active && <span className="t-data-sm text-primary">[ACTIVE]</span>}
                        </span>
                      </td>
                      <td>
                        <Availability provider={p.provider} available={p.available} />
                      </td>
                      <td>
                        <KeySourceTag source={p.key_source} />
                      </td>
                      <td className="t-data-sm pr-lg text-ink-muted max-md:hidden">{p.model || DASH}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Caption className="mt-md">
            Key 解析順序：個人 key → 公司 key → 環境變數；都沒有則該供應商不可用。預設供應商由後端 SNIFFALPHA_LLM_PROVIDER 決定。
          </Caption>
        </>
      )}
    </Panel>
  );
}
