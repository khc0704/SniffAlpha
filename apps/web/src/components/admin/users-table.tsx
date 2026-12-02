"use client";

import clsx from "clsx";
import { fmtDateTime } from "@/lib/format";
import type { User } from "@/lib/types";
import { RoleBadge } from "./role-badge";
import { UserActionsMenu, type UserAction } from "./user-actions-menu";

export function ActiveTag({ active }: { active: boolean }) {
  return active ? (
    <span className="t-data-sm whitespace-nowrap text-semantic-success">● [ACTIVE]</span>
  ) : (
    <span className="t-data-sm whitespace-nowrap text-ink-muted">○ [DISABLED]</span>
  );
}

export function UsersTable({
  users,
  meId,
  onAction,
}: {
  users: User[];
  meId: number | undefined;
  onAction: (action: UserAction, user: User) => void;
}) {
  return (
    <div className="relative -mx-lg overflow-x-auto">
      <table className="data-table">
        <caption className="sr-only">使用者列表</caption>
        <thead>
          <tr>
            <th scope="col" className="pl-lg">
              帳號<span className="max-md:hidden"> USERNAME</span>
            </th>
            <th scope="col" className="max-md:hidden">顯示名稱 NAME</th>
            <th scope="col">
              角色<span className="max-md:hidden"> ROLE</span>
            </th>
            <th scope="col" className="max-md:hidden">狀態 STATUS</th>
            <th scope="col" className="max-xl:hidden">建立 CREATED</th>
            <th scope="col" className="num pr-lg">
              <span className="sr-only">操作</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => {
            const isSelf = u.id === meId;
            return (
              <tr key={u.id} className={clsx(!u.is_active && "text-ink-muted")}>
                <td className="pl-lg">
                  <span className="inline-flex items-center gap-sm">
                    <span
                      className={clsx("max-md:max-w-[120px] max-md:truncate", u.is_active ? "text-ink" : "text-ink-muted line-through decoration-ink-faint")}
                      title={u.username}
                    >
                      {u.username}
                    </span>
                    {isSelf && <span className="t-data-sm text-primary">[YOU]</span>}
                    {!u.is_active && <span className="t-data-sm text-ink-muted md:hidden">[OFF]</span>}
                  </span>
                </td>
                <td className="t-body wrap max-w-[240px] max-md:hidden">
                  <span className={u.is_active ? "text-ink" : "text-ink-muted"}>{u.display_name}</span>
                </td>
                <td>
                  <RoleBadge role={u.role} compact />
                </td>
                <td className="max-md:hidden">
                  <ActiveTag active={u.is_active} />
                </td>
                <td className="t-data-sm text-ink-muted max-xl:hidden">{fmtDateTime(u.created_at)}</td>
                <td className="num pr-lg">
                  <UserActionsMenu user={u} isSelf={isSelf} onAction={onAction} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
