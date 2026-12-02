"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import { ApiError, errorMessage } from "@/lib/api";
import { useLogin } from "@/lib/queries";
import { Button, Field, HudCorners, Input } from "@/components/ui/primitives";

function GlitchWordmark() {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (reduce.matches) return;
    const fire = () => {
      const el = ref.current;
      if (!el) return;
      el.classList.remove("glitching");
      void el.offsetWidth;
      el.classList.add("glitching");
    };
    const first = window.setTimeout(fire, 900);
    const id = window.setInterval(fire, 9000);
    return () => {
      window.clearTimeout(first);
      window.clearInterval(id);
    };
  }, []);
  return (
    <h1 ref={ref} className="t-display-xl brand-text text-center max-md:text-[34px]" aria-label="SniffAlpha">
      SNIFFALPHA
    </h1>
  );
}

function safeNext(next: string | null): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/login")) return "/board";
  return next;
}

const noopSubscribe = () => () => {};

function useHydrated() {
  return useSyncExternalStore(noopSubscribe, () => true, () => false);
}

export function LoginForm() {
  const hydrated = useHydrated();
  const router = useRouter();
  const params = useSearchParams();
  const login = useLogin();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [touched, setTouched] = useState(false);

  const missing = touched && (!username.trim() || !password);
  const err = login.error;
  const errText =
    err instanceof ApiError && err.status === 401
      ? "帳號或密碼錯誤。"
      : err instanceof ApiError && err.status === 403 && err.code !== "csrf_failed"
        ? err.detail || "此帳號已停用，請聯絡管理員。"
        : err
          ? errorMessage(err)
          : null;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (!username.trim() || !password) return;
    login.mutate(
      { username: username.trim(), password },
      { onSuccess: () => router.replace(safeNext(params.get("next"))) },
    );
  }

  return (
    <div className="flex w-full max-w-[420px] flex-col items-center gap-xl">
      <div className="flex flex-col items-center gap-sm">
        <GlitchWordmark />
        <p className="t-label text-ink-muted">
          <span className="text-primary-dim">{"//"}</span> CRYPTO RESEARCH TERMINAL <span className="zh">· 內部研究前台</span>
        </p>
      </div>

      <div className="frame frame-raised chamfer-lg hud w-full">
        <HudCorners chamfer="lg" />
        <form method="post" className="frame-inner flex flex-col gap-lg p-xl" onSubmit={onSubmit} noValidate>
          <div className="flex items-center justify-between">
            <h2 className="t-label text-ink-muted">
              <span className="text-primary-dim">{"//"}</span> AUTH <span className="zh">登入</span>
            </h2>
            <span className="t-data-sm text-ink-muted">[SECURE SESSION]</span>
          </div>

          <Field label="帳號 USERNAME" htmlFor="login-username" error={missing && !username.trim() ? "請輸入帳號" : null}>
            <Input
              id="login-username"
              name="username"
              autoComplete="username"
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              invalid={missing && !username.trim()}
              spellCheck={false}
            />
          </Field>
          <Field label="密碼 PASSWORD" htmlFor="login-password" error={missing && !password ? "請輸入密碼" : null}>
            <Input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              invalid={(missing && !password) || !!errText}
            />
          </Field>

          {errText && (
            <p className="t-body-sm text-ink" role="alert">
              <span className="t-data-sm mr-sm text-semantic-danger">[ERROR]</span>
              {errText}
            </p>
          )}

          <Button type="submit" variant="primary" loading={login.isPending} disabled={!hydrated} className="w-full">
            LOGIN <span className="zh">登入</span>
          </Button>
          <p className="t-caption text-center text-ink-muted">帳號由管理員建立，不開放註冊。</p>
        </form>
      </div>
    </div>
  );
}
