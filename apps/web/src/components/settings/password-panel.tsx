"use client";

import { useState, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { Button, Caption, Field, Input, Panel } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/toast";
import { useChangePasswordSecret } from "./secret-mutations";

export const MIN_PASSWORD = 8;

type Errors = { current?: string; next?: string; confirm?: string };

export function PasswordPanel({ username }: { username?: string }) {
  const change = useChangePasswordSecret();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});

  function submit(e: FormEvent) {
    e.preventDefault();
    const found: Errors = {};
    if (!current) found.current = "請輸入目前密碼";
    if (next.length < MIN_PASSWORD) found.next = `新密碼至少 ${MIN_PASSWORD} 個字元`;
    else if (next === current) found.next = "新密碼不能與目前密碼相同";
    if (confirm !== next) found.confirm = "兩次輸入的新密碼不一致";
    setErrors(found);
    if (Object.keys(found).length) return;

    change.mutate(
      { current_password: current, new_password: next },
      {
        onSuccess: () => {
          setCurrent("");
          setNext("");
          setConfirm("");
          toast.push({ kind: "success", title: "密碼已更新", body: "其他裝置上的登入已全部登出。" });
        },
        onError: (err) => {
          if (err instanceof ApiError && err.code === "invalid_password") {
            setErrors({ current: err.detail });
            setCurrent("");
          } else if (err instanceof ApiError && err.status === 422) {
            setErrors({ next: err.detail });
          } else {
            toast.push({ kind: "error", title: "密碼更新失敗", body: errorMessage(err) });
          }
        },
        onSettled: () => change.reset(),
      },
    );
  }

  return (
    <Panel title="PASSWORD 修改密碼">
      <form method="post" onSubmit={submit} className="flex flex-col gap-md" noValidate>
        <input type="text" autoComplete="username" value={username ?? ""} readOnly hidden />
        <Field label="目前密碼 CURRENT" htmlFor="pw-current" error={errors.current}>
          <Input
            id="pw-current"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            invalid={!!errors.current}
          />
        </Field>
        <Field label="新密碼 NEW" htmlFor="pw-new" error={errors.next} hint={`至少 ${MIN_PASSWORD} 個字元`}>
          <Input
            id="pw-new"
            type="password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            invalid={!!errors.next}
          />
        </Field>
        <Field label="確認新密碼 CONFIRM" htmlFor="pw-confirm" error={errors.confirm}>
          <Input
            id="pw-confirm"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            invalid={!!errors.confirm}
          />
        </Field>
        <Caption>更新後會保留目前這個登入，其他裝置的登入將失效。</Caption>
        <div className="flex justify-end">
          <Button type="submit" variant="primary" loading={change.isPending} className="max-md:w-full">
            UPDATE <span className="zh">更新密碼</span>
          </Button>
        </div>
      </form>
    </Panel>
  );
}
