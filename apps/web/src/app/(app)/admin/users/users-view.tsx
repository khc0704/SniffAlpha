"use client";

import { useState } from "react";
import { errorMessage } from "@/lib/api";
import { fmtNum } from "@/lib/format";
import { useMe, useUpdateUser, useUsers } from "@/lib/queries";
import type { User } from "@/lib/types";
import {
  Button,
  Caption,
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  SkeletonRows,
} from "@/components/ui/primitives";
import { ConfirmDialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { Forbidden } from "@/components/admin/forbidden";
import { CreateUserDialog, EditUserDialog, ResetPasswordDialog } from "@/components/admin/user-dialogs";
import { UsersTable } from "@/components/admin/users-table";
import type { UserAction } from "@/components/admin/user-actions-menu";

function Summary({ users }: { users: User[] }) {
  const active = users.filter((u) => u.is_active).length;
  const count = (role: User["role"]) => users.filter((u) => u.role === role).length;
  const items: [string, number][] = [
    ["TOTAL", users.length],
    ["ACTIVE", active],
    ["ADMIN", count("admin")],
    ["TRADER", count("trader")],
    ["RESEARCHER", count("researcher")],
  ];
  return (
    <div className="t-data-sm flex flex-wrap items-center gap-x-lg gap-y-xs text-ink-muted">
      {items.map(([label, n]) => (
        <span key={label} className="whitespace-nowrap">
          {label} <span className="text-ink">{fmtNum(n, 0)}</span>
        </span>
      ))}
    </div>
  );
}

function UsersAdmin({ me }: { me: User }) {
  const q = useUsers(true);
  const update = useUpdateUser();
  const toast = useToast();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<User | null>(null);
  const [resetting, setResetting] = useState<User | null>(null);
  const [disabling, setDisabling] = useState<User | null>(null);

  function setActive(user: User, isActive: boolean) {
    update.mutate(
      { id: user.id, body: { is_active: isActive } },
      {
        onSuccess: (u) => {
          toast.push({
            kind: "success",
            title: isActive ? `已重新啟用 ${u.username}` : `已停用 ${u.username}`,
            body: isActive ? undefined : "該使用者的登入已全部失效。",
          });
          setDisabling(null);
        },
        onError: (err) => toast.push({ kind: "error", title: "更新狀態失敗", body: errorMessage(err) }),
      },
    );
  }

  function onAction(action: UserAction, user: User) {
    if (action === "edit") setEditing(user);
    else if (action === "reset") setResetting(user);
    else if (user.is_active) setDisabling(user);
    else setActive(user, true);
  }

  const users = q.data ?? [];

  return (
    <>
      <PageHeader
        title="USERS"
        subtitle="帳號、角色與存取權限 · 僅管理員可見"
        actions={
          <Button variant="primary" onClick={() => setCreating(true)}>
            + ADD <span className="zh">新增使用者</span>
          </Button>
        }
      />
      <Panel
        title="USER DIRECTORY 使用者列表"
        actions={q.data ? <Summary users={users} /> : undefined}
        bodyClassName="p-lg max-md:px-0"
      >
        {q.isPending ? (
          <div className="max-md:px-lg">
            <SkeletonRows rows={4} cols={5} />
          </div>
        ) : q.isError ? (
          <ErrorState message="無法取得使用者列表。" detail={errorMessage(q.error)} onRetry={() => q.refetch()} />
        ) : users.length === 0 ? (
          <EmptyState message="尚無使用者" />
        ) : (
          <UsersTable users={users} meId={me.id} onAction={onAction} />
        )}
        <Caption className="mt-md max-md:px-lg">
          ADMIN 全部權限 · TRADER 可編輯持倉 · RESEARCHER 持倉唯讀。停用或重設密碼會讓該使用者所有登入立即失效。
        </Caption>
      </Panel>

      <CreateUserDialog open={creating} onOpenChange={setCreating} />
      <EditUserDialog user={editing} isSelf={editing?.id === me.id} onClose={() => setEditing(null)} />
      <ResetPasswordDialog user={resetting} onClose={() => setResetting(null)} />
      <ConfirmDialog
        open={disabling !== null}
        onOpenChange={(o) => !o && setDisabling(null)}
        title={`停用 ${disabling?.username ?? ""}？`}
        description="停用後該使用者無法登入，現有登入立即失效。資料與報告會保留，之後可重新啟用。"
        confirmLabel="DISABLE 停用"
        loading={update.isPending}
        onConfirm={() => disabling && setActive(disabling, false)}
      />
    </>
  );
}

export function UsersView() {
  const me = useMe();
  if (me.isPending) {
    return (
      <>
        <PageHeader title="USERS" subtitle="帳號、角色與存取權限" />
        <Panel title="USER DIRECTORY 使用者列表">
          <SkeletonRows rows={4} cols={5} />
        </Panel>
      </>
    );
  }
  if (me.isError || !me.data) {
    return <ErrorState message="無法確認登入身分。" detail={errorMessage(me.error)} onRetry={() => me.refetch()} />;
  }
  if (me.data.role !== "admin") {
    return (
      <>
        <PageHeader title="USERS" subtitle="帳號、角色與存取權限" />
        <Forbidden />
      </>
    );
  }
  return <UsersAdmin me={me.data} />;
}
