"use client";

import * as DM from "@radix-ui/react-dropdown-menu";
import clsx from "clsx";
import type { User } from "@/lib/types";

export type UserAction = "edit" | "reset" | "toggle";

const ITEM =
  "t-body-sm flex min-h-10 cursor-pointer items-center justify-between gap-lg rounded-xs px-md py-sm text-ink outline-none select-none data-[disabled]:cursor-not-allowed data-[disabled]:text-ink-faint data-[highlighted]:bg-surface-2 data-[highlighted]:text-primary";

function Item({
  en,
  zh,
  onSelect,
  disabled,
  danger,
  title,
}: {
  en: string;
  zh: string;
  onSelect: () => void;
  disabled?: boolean;
  danger?: boolean;
  title?: string;
}) {
  return (
    <DM.Item
      className={clsx(ITEM, danger && !disabled && "text-semantic-danger data-[highlighted]:text-semantic-danger")}
      onSelect={onSelect}
      disabled={disabled}
      title={title}
    >
      <span className="zh">{zh}</span>
      <span className="t-label opacity-80">{en}</span>
    </DM.Item>
  );
}

export function UserActionsMenu({
  user,
  isSelf,
  onAction,
}: {
  user: User;
  isSelf: boolean;
  onAction: (action: UserAction, user: User) => void;
}) {
  return (
    <DM.Root modal={false}>
      <DM.Trigger
        className="btn btn-ghost btn-sm min-w-11 data-[state=open]:bg-surface-2 data-[state=open]:text-ink"
        aria-label={`管理使用者 ${user.username}`}
      >
        <span className="max-md:hidden">MANAGE</span> <span aria-hidden>▾</span>
      </DM.Trigger>
      <DM.Portal>
        <DM.Content
          align="end"
          sideOffset={4}
          className="z-50 min-w-[200px] rounded-sm border border-hairline-strong bg-surface-3 p-xs shadow-[var(--shadow-level-3)]"
        >
          <DM.Label className="t-data-sm truncate px-md py-xs text-ink-muted">{user.username}</DM.Label>
          <Item en="EDIT" zh="編輯名稱與角色" onSelect={() => onAction("edit", user)} />
          <Item
            en="RESET PW"
            zh="重設密碼"
            onSelect={() => onAction("reset", user)}
            disabled={isSelf}
            title={isSelf ? "請到「設定」頁修改自己的密碼" : undefined}
          />
          <DM.Separator className="my-xs h-px bg-hairline" />
          <Item
            en={user.is_active ? "DISABLE" : "ENABLE"}
            zh={user.is_active ? "停用帳號" : "重新啟用"}
            onSelect={() => onAction("toggle", user)}
            disabled={isSelf}
            danger={user.is_active}
            title={isSelf ? "不能停用自己" : undefined}
          />
        </DM.Content>
      </DM.Portal>
    </DM.Root>
  );
}
