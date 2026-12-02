"use client";

import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useDeleteCredential, useLlmCredentials } from "@/lib/queries";
import type { LlmCredential } from "@/lib/types";
import {
  Button,
  Caption,
  EmptyState,
  ErrorState,
  Field,
  Input,
  Panel,
  Select,
  SkeletonRows,
} from "@/components/ui/primitives";
import { ConfirmDialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { useSaveCredentialSecret, type CredentialScope } from "./secret-mutations";

const PROVIDERS = [
  { id: "gemini", label: "gemini · Google" },
  { id: "anthropic", label: "anthropic · Claude" },
  { id: "openai", label: "openai · GPT" },
] as const;

const MASK = "••••••••";

const COPY: Record<CredentialScope, { title: string; empty: string; zh: string; hint: string }> = {
  user: {
    title: "PERSONAL KEYS 個人金鑰",
    empty: "尚未設定個人 key",
    zh: "個人",
    hint: "個人 key 只用於你自己產生的報告，優先於公司 key。",
  },
  org: {
    title: "ORG KEYS 公司金鑰",
    empty: "尚未設定公司 key",
    zh: "公司",
    hint: "公司 key 供全體成員共用；成員有個人 key 時以個人 key 為準。",
  },
};

export function maskKey(last4: string) {
  return `${MASK}${last4}`;
}

function CredentialList({
  items,
  onDelete,
}: {
  items: LlmCredential[];
  onDelete: (c: LlmCredential) => void;
}) {
  return (
    <ul className="flex flex-col border-t border-hairline">
      {items.map((c) => (
        <li key={c.id} className="flex flex-wrap items-center gap-x-lg gap-y-xs border-b border-hairline py-sm">
          <span className="t-data w-[88px] text-ink">{c.provider}</span>
          <span className="t-data text-ink-muted" aria-label={`末四碼 ${c.key_last4}`}>
            {maskKey(c.key_last4)}
          </span>
          <span className="t-data-sm text-ink-muted">
            {fmtDateTime(c.created_at)} TPE{c.created_by ? ` · ${c.created_by}` : ""}
          </span>
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto hover:!text-semantic-danger"
            onClick={() => onDelete(c)}
            aria-label={`刪除 ${c.provider} key（末四碼 ${c.key_last4}）`}
          >
            DEL <span className="zh">刪除</span>
          </Button>
        </li>
      ))}
    </ul>
  );
}

function CredentialForm({ scope, existing }: { scope: CredentialScope; existing: LlmCredential[] }) {
  const save = useSaveCredentialSecret();
  const toast = useToast();
  const [provider, setProvider] = useState<string>(PROVIDERS[0].id);
  const [secret, setSecret] = useState("");
  const [error, setError] = useState<string | null>(null);
  const fieldId = `cred-${scope}`;
  const replacing = existing.find((c) => c.provider === provider);

  function submit(e: FormEvent) {
    e.preventDefault();
    const value = secret.trim();
    if (value.length < 8 || value.length > 512) {
      setError("API key 長度需為 8–512 個字元");
      return;
    }
    if (/\s/.test(value)) {
      setError("API key 不應包含空白");
      return;
    }
    setError(null);
    save.mutate(
      { scope, provider, api_key: value },
      {
        onSuccess: (c) => {
          setSecret("");
          toast.push({ kind: "success", title: `已儲存 ${c.provider} ${COPY[scope].zh} key`, body: `末四碼 ${c.key_last4}` });
        },
        onError: (err) => {
          setError(err instanceof ApiError && err.status === 403 ? "權限不足：只有管理員可以設定公司 key" : errorMessage(err));
        },
        onSettled: () => save.reset(),
      },
    );
  }

  return (
    <form method="post" onSubmit={submit} className="flex flex-col gap-md" noValidate autoComplete="off">
      <div className="grid gap-md md:grid-cols-[200px_minmax(0,1fr)_auto] md:items-start">
        <Field label="供應商 PROVIDER" htmlFor={`${fieldId}-provider`}>
          <Select id={`${fieldId}-provider`} value={provider} onChange={(e) => setProvider(e.target.value)}>
            {PROVIDERS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </Select>
        </Field>
        <Field
          label="API KEY"
          htmlFor={`${fieldId}-secret`}
          error={error}
          hint={
            replacing ? (
              <>
                儲存後將取代現有的 <span className="t-data-sm">{maskKey(replacing.key_last4)}</span>
              </>
            ) : (
              "存檔後只顯示末四碼，永不回填完整值。"
            )
          }
        >
          <Input
            id={`${fieldId}-secret`}
            type="password"
            autoComplete="off"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            data-1p-ignore
            data-lpignore="true"
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            invalid={!!error}
            placeholder="貼上 API key"
          />
        </Field>
        <div className="flex md:pt-[19px]">
          <Button type="submit" variant="secondary" loading={save.isPending} className="max-md:w-full">
            {replacing ? "REPLACE" : "SAVE"} <span className="zh">{replacing ? "更新金鑰" : "儲存金鑰"}</span>
          </Button>
        </div>
      </div>
    </form>
  );
}

export function CredentialPanel({ scope }: { scope: CredentialScope }) {
  const q = useLlmCredentials();
  const del = useDeleteCredential();
  const toast = useToast();
  const [toDelete, setToDelete] = useState<LlmCredential | null>(null);
  const items = (q.data ?? []).filter((c) => c.scope === scope);
  const copy = COPY[scope];

  return (
    <Panel
      title={copy.title}
      actions={scope === "org" ? <span className="t-data-sm text-accent-violet">[ADMIN]</span> : undefined}
    >
      <Caption className="mb-md">{copy.hint}</Caption>
      <div className="mb-lg">
        {q.isPending ? (
          <SkeletonRows rows={2} cols={3} />
        ) : q.isError ? (
          <ErrorState compact message="無法取得金鑰列表。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : items.length === 0 ? (
          <div className="border-y border-hairline">
            <EmptyState message={copy.empty} />
          </div>
        ) : (
          <CredentialList items={items} onDelete={setToDelete} />
        )}
      </div>
      <CredentialForm scope={scope} existing={items} />

      <ConfirmDialog
        open={toDelete !== null}
        onOpenChange={(o) => !o && setToDelete(null)}
        title={`刪除${copy.zh} ${toDelete?.provider ?? ""} key？`}
        description={
          toDelete
            ? `${maskKey(toDelete.key_last4)}。刪除後會改用下一順位的 key（${scope === "user" ? "公司 key → 環境變數" : "環境變數"}）。`
            : undefined
        }
        confirmLabel="DELETE 刪除"
        loading={del.isPending}
        onConfirm={() =>
          toDelete &&
          del.mutate(toDelete.id, {
            onSuccess: () => {
              toast.push({ kind: "success", title: `已刪除 ${toDelete.provider} ${copy.zh} key` });
              setToDelete(null);
            },
            onError: (err) => toast.push({ kind: "error", title: "刪除失敗", body: errorMessage(err) }),
          })
        }
      />
    </Panel>
  );
}
