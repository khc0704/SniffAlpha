"use client";

import { DASH, fmtDateTime } from "@/lib/format";
import { useMe } from "@/lib/queries";
import type { User } from "@/lib/types";
import { PageHeader, Panel, Skeleton } from "@/components/ui/primitives";
import { CredentialPanel } from "@/components/settings/credential-panel";
import { LlmStatusPanel } from "@/components/settings/llm-status-panel";
import { PasswordPanel } from "@/components/settings/password-panel";
import { RoleBadge } from "@/components/admin/role-badge";

function AccountPanel({ user }: { user: User | undefined }) {
  const rows: [string, React.ReactNode][] = [
    ["USERNAME 帳號", <span key="u" className="t-data text-ink">{user?.username ?? DASH}</span>],
    ["NAME 顯示名稱", <span key="n" className="t-body text-ink">{user?.display_name ?? DASH}</span>],
    ["ROLE 角色", user ? <RoleBadge key="r" role={user.role} /> : DASH],
    ["SINCE 建立", <span key="c" className="t-data-sm text-ink-muted">{fmtDateTime(user?.created_at)} TPE</span>],
  ];
  return (
    <Panel title="ACCOUNT 帳號">
      <dl className="flex flex-col">
        {rows.map(([label, value]) => (
          <div key={label} className="flex min-h-10 items-center justify-between gap-md border-b border-hairline py-xs last:border-b-0">
            <dt className="t-label text-ink-muted">{label}</dt>
            <dd className="min-w-0 truncate text-right">{user ? value : <Skeleton className="h-4 w-24" />}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

export function SettingsView() {
  const me = useMe();
  const isAdmin = me.data?.role === "admin";
  return (
    <>
      <PageHeader title="SETTINGS" subtitle="LLM 供應商、API 金鑰與帳號安全" />
      <div className="grid grid-cols-1 gap-lg xl:grid-cols-12">
        <div className="flex min-w-0 flex-col gap-lg xl:col-span-8">
          <LlmStatusPanel />
          <CredentialPanel scope="user" />
          {isAdmin && <CredentialPanel scope="org" />}
        </div>
        <div className="flex min-w-0 flex-col gap-lg xl:col-span-4">
          <AccountPanel user={me.data} />
          <PasswordPanel username={me.data?.username} />
        </div>
      </div>
    </>
  );
}
