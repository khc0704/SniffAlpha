"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { qk, useUpdateUser } from "@/lib/queries";
import type { Role, User } from "@/lib/types";
import { Button, Caption, Field, Input, Select } from "@/components/ui/primitives";
import { Dialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";
import { MIN_PASSWORD } from "@/components/settings/password-panel";
import { ROLES } from "./role-badge";
import { useCreateUserSecret, useResetPasswordSecret } from "./user-mutations";

const USERNAME_RE = /^[A-Za-z0-9_.-]{2,64}$/;

function RoleSelect({ id, value, onChange, disabled }: { id: string; value: Role; onChange: (r: Role) => void; disabled?: boolean }) {
  return (
    <Select id={id} value={value} onChange={(e) => onChange(e.target.value as Role)} disabled={disabled}>
      {ROLES.map((r) => (
        <option key={r.id} value={r.id}>
          {r.en} {r.zh}
        </option>
      ))}
    </Select>
  );
}

function roleHint(role: Role) {
  return ROLES.find((r) => r.id === role)?.desc;
}

function DialogActions({ onCancel, submitLabel, loading }: { onCancel: () => void; submitLabel: React.ReactNode; loading: boolean }) {
  return (
    <div className="flex flex-wrap justify-end gap-sm">
      <Button variant="ghost" onClick={onCancel}>
        CANCEL <span className="zh">取消</span>
      </Button>
      <Button type="submit" variant="primary" loading={loading}>
        {submitLabel}
      </Button>
    </div>
  );
}

function passwordErrors(password: string, confirm: string) {
  const errors: { password?: string; confirm?: string } = {};
  if (password.length < MIN_PASSWORD) errors.password = `密碼至少 ${MIN_PASSWORD} 個字元`;
  if (confirm !== password) errors.confirm = "兩次輸入的密碼不一致";
  return errors;
}

type CreateErrors = Partial<Record<"username" | "display_name" | "password" | "confirm", string>>;

function CreateUserForm({ onDone }: { onDone: () => void }) {
  const create = useCreateUserSecret();
  const toast = useToast();
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<Role>("researcher");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<CreateErrors>({});

  function submit(e: FormEvent) {
    e.preventDefault();
    const found: CreateErrors = { ...passwordErrors(password, confirm) };
    if (!USERNAME_RE.test(username.trim())) found.username = "2–64 字元，只能用英數字、底線、點、連字號";
    if (!displayName.trim()) found.display_name = "請輸入顯示名稱";
    setErrors(found);
    if (Object.keys(found).length) return;
    create.mutate(
      { username: username.trim(), display_name: displayName.trim(), password, role },
      {
        onSuccess: (u) => {
          toast.push({ kind: "success", title: `已建立使用者 ${u.username}`, body: "請以安全管道把初始密碼交給對方，並提醒登入後修改。" });
          onDone();
        },
        onError: (err) => {
          if (err instanceof ApiError && err.code === "username_taken") setErrors({ username: err.detail });
          else toast.push({ kind: "error", title: "建立使用者失敗", body: errorMessage(err) });
        },
        onSettled: () => create.reset(),
      },
    );
  }

  return (
    <form method="post" onSubmit={submit} className="flex flex-col gap-md" noValidate autoComplete="off">
      <div className="grid grid-cols-1 gap-md md:grid-cols-2">
        <Field label="帳號 USERNAME" htmlFor="nu-username" error={errors.username} hint="登入用，建立後不可修改">
          <Input id="nu-username" value={username} onChange={(e) => setUsername(e.target.value)} invalid={!!errors.username} autoComplete="off" spellCheck={false} autoFocus placeholder="alice" />
        </Field>
        <Field label="顯示名稱 NAME" htmlFor="nu-name" error={errors.display_name}>
          <Input id="nu-name" value={displayName} onChange={(e) => setDisplayName(e.target.value)} invalid={!!errors.display_name} autoComplete="off" className="font-body" placeholder="Alice Chen" />
        </Field>
      </div>
      <Field label="角色 ROLE" htmlFor="nu-role" hint={roleHint(role)}>
        <RoleSelect id="nu-role" value={role} onChange={setRole} />
      </Field>
      <div className="grid grid-cols-1 gap-md md:grid-cols-2">
        <Field label="初始密碼 PASSWORD" htmlFor="nu-password" error={errors.password} hint={`至少 ${MIN_PASSWORD} 個字元`}>
          <Input id="nu-password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} invalid={!!errors.password} />
        </Field>
        <Field label="確認密碼 CONFIRM" htmlFor="nu-confirm" error={errors.confirm}>
          <Input id="nu-confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} invalid={!!errors.confirm} />
        </Field>
      </div>
      <Caption>新使用者會自動取得預設觀察清單（BTC、ETH、SOL、BNB、XRP）。</Caption>
      <DialogActions onCancel={onDone} loading={create.isPending} submitLabel={<>CREATE <span className="zh">建立使用者</span></>} />
    </form>
  );
}

export function CreateUserDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="新增使用者" description="建立內部帳號並指定角色。">
      {open && <CreateUserForm onDone={() => onOpenChange(false)} />}
    </Dialog>
  );
}

function EditUserForm({ user, isSelf, onDone }: { user: User; isSelf: boolean; onDone: () => void }) {
  const update = useUpdateUser();
  const qc = useQueryClient();
  const toast = useToast();
  const [displayName, setDisplayName] = useState(user.display_name);
  const [role, setRole] = useState<Role>(user.role);
  const [error, setError] = useState<string | null>(null);

  function submit(e: FormEvent) {
    e.preventDefault();
    const name = displayName.trim();
    if (!name) {
      setError("請輸入顯示名稱");
      return;
    }
    const body: { display_name?: string; role?: Role } = {};
    if (name !== user.display_name) body.display_name = name;
    if (role !== user.role) body.role = role;
    if (!Object.keys(body).length) {
      onDone();
      return;
    }
    update.mutate(
      { id: user.id, body },
      {
        onSuccess: (u) => {
          if (isSelf) qc.invalidateQueries({ queryKey: qk.me });
          toast.push({
            kind: "success",
            title: `已更新 ${u.username}`,
            body: body.role ? `角色改為 ${u.role.toUpperCase()}，下次請求即生效。` : undefined,
          });
          onDone();
        },
        onError: (err) => toast.push({ kind: "error", title: "更新失敗", body: errorMessage(err) }),
      },
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-md" noValidate>
      <Field label="顯示名稱 NAME" htmlFor="eu-name" error={error}>
        <Input id="eu-name" value={displayName} onChange={(e) => setDisplayName(e.target.value)} invalid={!!error} className="font-body" autoComplete="off" />
      </Field>
      <Field
        label="角色 ROLE"
        htmlFor="eu-role"
        hint={isSelf ? "不能移除自己的管理員權限。" : roleHint(role)}
      >
        <RoleSelect id="eu-role" value={role} onChange={setRole} disabled={isSelf} />
      </Field>
      <DialogActions onCancel={onDone} loading={update.isPending} submitLabel={<>SAVE <span className="zh">儲存變更</span></>} />
    </form>
  );
}

export function EditUserDialog({ user, isSelf, onClose }: { user: User | null; isSelf: boolean; onClose: () => void }) {
  return (
    <Dialog
      open={user !== null}
      onOpenChange={(o) => !o && onClose()}
      title={`編輯使用者 ${user?.username ?? ""}`}
      description="修改顯示名稱與角色。"
    >
      {user && <EditUserForm key={user.id} user={user} isSelf={isSelf} onDone={onClose} />}
    </Dialog>
  );
}

function ResetPasswordForm({ user, onDone }: { user: User; onDone: () => void }) {
  const reset = useResetPasswordSecret();
  const toast = useToast();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<{ password?: string; confirm?: string }>({});

  function submit(e: FormEvent) {
    e.preventDefault();
    const found = passwordErrors(password, confirm);
    setErrors(found);
    if (Object.keys(found).length) return;
    reset.mutate(
      { id: user.id, password },
      {
        onSuccess: () => {
          toast.push({ kind: "success", title: `已重設 ${user.username} 的密碼`, body: "該使用者所有登入已失效。" });
          onDone();
        },
        onError: (err) => toast.push({ kind: "error", title: "重設密碼失敗", body: errorMessage(err) }),
        onSettled: () => reset.reset(),
      },
    );
  }

  return (
    <form method="post" onSubmit={submit} className="flex flex-col gap-md" noValidate autoComplete="off">
      <input type="text" autoComplete="username" value={user.username} readOnly hidden />
      <Field label="新密碼 NEW PASSWORD" htmlFor="rp-password" error={errors.password} hint={`至少 ${MIN_PASSWORD} 個字元`}>
        <Input id="rp-password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} invalid={!!errors.password} autoFocus />
      </Field>
      <Field label="確認新密碼 CONFIRM" htmlFor="rp-confirm" error={errors.confirm}>
        <Input id="rp-confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} invalid={!!errors.confirm} />
      </Field>
      <Caption>重設後該使用者在所有裝置上的登入都會失效。</Caption>
      <DialogActions onCancel={onDone} loading={reset.isPending} submitLabel={<>RESET <span className="zh">重設密碼</span></>} />
    </form>
  );
}

export function ResetPasswordDialog({ user, onClose }: { user: User | null; onClose: () => void }) {
  return (
    <Dialog
      open={user !== null}
      onOpenChange={(o) => !o && onClose()}
      title={`重設 ${user?.username ?? ""} 的密碼`}
      description="設定新的密碼並交給使用者。"
    >
      {user && <ResetPasswordForm key={user.id} user={user} onDone={onClose} />}
    </Dialog>
  );
}
