"use client";

import { useState, type FormEvent } from "react";
import { errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import {
  useChangePassword,
  useDeleteCredential,
  useLlmCredentials,
  useLlmStatus,
  useMe,
  useSaveCredential,
} from "@/lib/queries";
import type { LlmCredential } from "@/lib/types";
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
  StatusLight,
} from "@/components/ui/primitives";
import { ConfirmDialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";

const PROVIDERS = ["gemini", "anthropic", "openai"] as const;
const KEY_SOURCE: Record<string, string> = { user: "個人 key", org: "公司 key", env: "環境變數" };

function LlmStatusPanel() {
  const q = useLlmStatus();
  return (
    <Panel title="LLM STATUS 模型狀態">
      {q.isPending ? (
        <SkeletonRows rows={3} cols={4} />
      ) : q.isError ? (
        <ErrorState compact message="無法取得 LLM 狀態。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
      ) : (
        <>
          <p className="t-body mb-md">
            <span className="t-label mr-sm text-ink-muted">DEFAULT</span>
            {q.data.default_provider === "mock" ? (
              <span className="t-data-sm">
                <StatusLight health="mock" label="MOCK" /> <span className="t-body-sm ml-sm text-ink-muted">目前使用假模型（規則式、離線、可重現）</span>
              </span>
            ) : (
              <span className="t-data text-primary">{q.data.default_provider}</span>
            )}
          </p>
          <div className="-mx-lg overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col" className="pl-lg">供應商 PROVIDER</th>
                  <th scope="col">狀態</th>
                  <th scope="col">KEY 來源</th>
                  <th scope="col" className="pr-lg">模型 MODEL</th>
                </tr>
              </thead>
              <tbody>
                {q.data.providers.map((p) => (
                  <tr key={p.provider}>
                    <td className="pl-lg">{p.provider}</td>
                    <td className="t-data-sm">
                      {p.available ? <StatusLight health="live" label="READY" /> : <StatusLight health="unknown" label="NO KEY" />}
                    </td>
                    <td className="t-body-sm">{p.key_source ? KEY_SOURCE[p.key_source] ?? p.key_source : "—"}</td>
                    <td className="t-data-sm pr-lg text-ink-muted">{p.model}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Caption className="mt-sm">Key 解析順序：個人 key → 公司 key → 環境變數；都沒有則該供應商不可用。</Caption>
        </>
      )}
    </Panel>
  );
}

function CredentialsPanel({ isAdmin }: { isAdmin: boolean }) {
  const q = useLlmCredentials();
  const save = useSaveCredential();
  const del = useDeleteCredential();
  const toast = useToast();
  const [scope, setScope] = useState<"user" | "org">("user");
  const [provider, setProvider] = useState<string>("gemini");
  const [key, setKey] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [toDelete, setToDelete] = useState<LlmCredential | null>(null);

  function submit(e: FormEvent) {
    e.preventDefault();
    if (key.trim().length < 8) {
      setErr("API key 看起來太短");
      return;
    }
    setErr(null);
    save.mutate(
      { scope, provider, api_key: key.trim() },
      {
        onSuccess: (c) => {
          setKey(""); // never keep the full key around
          toast.push({ kind: "success", title: `已儲存 ${c.provider} key`, body: `••••••••${c.key_last4}` });
        },
        onError: (er) => toast.push({ kind: "error", title: "儲存 key 失敗", body: errorMessage(er) }),
      },
    );
  }

  return (
    <Panel title="API KEYS 金鑰管理">
      {q.isPending ? (
        <SkeletonRows rows={2} cols={4} />
      ) : q.isError ? (
        <ErrorState compact message="無法取得金鑰列表。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
      ) : q.data.length === 0 ? (
        <EmptyState message="尚未設定任何 key" />
      ) : (
        <ul className="mb-md flex flex-col">
          {q.data.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center gap-md border-b border-hairline py-sm">
              <span className="badge badge-tag">{c.scope === "org" ? "ORG 公司" : "USER 個人"}</span>
              <span className="t-data text-ink">{c.provider}</span>
              <span className="t-data text-ink-muted" aria-label={`末四碼 ${c.key_last4}`}>
                ••••••••{c.key_last4}
              </span>
              <span className="t-caption text-ink-muted">
                {fmtDateTime(c.created_at)} · {c.created_by}
              </span>
              {(c.scope === "user" || isAdmin) && (
                <Button size="sm" variant="ghost" className="ml-auto hover:!text-semantic-danger" onClick={() => setToDelete(c)} aria-label={`刪除 ${c.provider} key`}>
                  DEL
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={submit} className="mt-md flex flex-col gap-md" noValidate>
        <div className="grid gap-md md:grid-cols-[140px_160px_1fr]">
          <Field label="範圍 SCOPE" htmlFor="cred-scope">
            <Select id="cred-scope" value={scope} onChange={(e) => setScope(e.target.value as "user" | "org")}>
              <option value="user">USER 個人</option>
              {isAdmin && <option value="org">ORG 公司</option>}
            </Select>
          </Field>
          <Field label="供應商 PROVIDER" htmlFor="cred-provider">
            <Select id="cred-provider" value={provider} onChange={(e) => setProvider(e.target.value)}>
              {PROVIDERS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="API KEY" htmlFor="cred-key" error={err} hint="存檔後只顯示末四碼，永不回填完整值。">
            <Input
              id="cred-key"
              type="password"
              autoComplete="off"
              value={key}
              onChange={(e) => setKey(e.target.value)}
              invalid={!!err}
              placeholder="貼上 API key"
              spellCheck={false}
            />
          </Field>
        </div>
        <div className="flex justify-end">
          <Button type="submit" variant="secondary" loading={save.isPending}>
            SAVE KEY <span className="zh">儲存金鑰</span>
          </Button>
        </div>
      </form>

      <ConfirmDialog
        open={toDelete !== null}
        onOpenChange={(o) => !o && setToDelete(null)}
        title={`刪除 ${toDelete?.provider ?? ""} key？`}
        description={`••••••••${toDelete?.key_last4 ?? ""}（${toDelete?.scope === "org" ? "公司" : "個人"}）。刪除後會改用下一順位的 key。`}
        confirmLabel="DELETE 刪除"
        loading={del.isPending}
        onConfirm={() =>
          toDelete &&
          del.mutate(toDelete.id, {
            onSuccess: () => {
              toast.push({ kind: "success", title: "已刪除 key" });
              setToDelete(null);
            },
            onError: (er) => toast.push({ kind: "error", title: "刪除失敗", body: errorMessage(er) }),
          })
        }
      />
    </Panel>
  );
}

function PasswordPanel() {
  const change = useChangePassword();
  const toast = useToast();
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [err, setErr] = useState<{ next?: string; confirm?: string; cur?: string }>({});

  function submit(e: FormEvent) {
    e.preventDefault();
    const er: typeof err = {};
    if (!cur) er.cur = "請輸入目前密碼";
    if (next.length < 8) er.next = "新密碼至少 8 個字元";
    if (next !== confirm) er.confirm = "兩次輸入不一致";
    setErr(er);
    if (Object.keys(er).length) return;
    change.mutate(
      { current_password: cur, new_password: next },
      {
        onSuccess: () => {
          setCur("");
          setNext("");
          setConfirm("");
          toast.push({ kind: "success", title: "密碼已更新" });
        },
        onError: (x) => setErr({ cur: errorMessage(x) }),
      },
    );
  }

  return (
    <Panel title="PASSWORD 修改密碼">
      <form onSubmit={submit} className="flex flex-col gap-md" noValidate>
        <Field label="目前密碼 CURRENT" htmlFor="pw-cur" error={err.cur}>
          <Input id="pw-cur" type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} invalid={!!err.cur} />
        </Field>
        <Field label="新密碼 NEW" htmlFor="pw-new" error={err.next}>
          <Input id="pw-new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} invalid={!!err.next} />
        </Field>
        <Field label="確認新密碼 CONFIRM" htmlFor="pw-confirm" error={err.confirm}>
          <Input id="pw-confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} invalid={!!err.confirm} />
        </Field>
        <div className="flex justify-end">
          <Button type="submit" variant="primary" loading={change.isPending}>
            UPDATE <span className="zh">更新密碼</span>
          </Button>
        </div>
      </form>
    </Panel>
  );
}

export function SettingsView() {
  const me = useMe();
  const isAdmin = me.data?.role === "admin";
  return (
    <>
      <PageHeader title="SETTINGS" subtitle={`${me.data?.display_name ?? ""}（${me.data?.username ?? ""} · ${me.data?.role ?? ""}）`} />
      <div className="grid grid-cols-1 gap-lg xl:grid-cols-12">
        <div className="flex flex-col gap-lg xl:col-span-8">
          <LlmStatusPanel />
          <CredentialsPanel isAdmin={isAdmin} />
        </div>
        <div className="xl:col-span-4">
          <PasswordPanel />
        </div>
      </div>
    </>
  );
}
