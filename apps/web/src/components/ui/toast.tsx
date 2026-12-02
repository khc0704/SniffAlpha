"use client";

import clsx from "clsx";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

type ToastKind = "success" | "error" | "info" | "warning";
interface Toast {
  id: number;
  kind: ToastKind;
  title: string;
  body?: string;
}

interface ToastApi {
  push: (t: Omit<Toast, "id">) => void;
}

const Ctx = createContext<ToastApi | null>(null);

const BAR: Record<ToastKind, string> = {
  success: "bg-semantic-success",
  error: "bg-semantic-danger",
  info: "bg-semantic-info",
  warning: "bg-semantic-warning",
};

const TAG: Record<ToastKind, string> = {
  success: "[OK]",
  error: "[ERROR]",
  info: "[INFO]",
  warning: "[WARN]",
};

const TAG_COLOR: Record<ToastKind, string> = {
  success: "text-semantic-success",
  error: "text-semantic-danger",
  info: "text-semantic-info",
  warning: "text-semantic-warning",
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const seq = useRef(0);

  const dismiss = useCallback((id: number) => setToasts((ts) => ts.filter((t) => t.id !== id)), []);

  const push = useCallback(
    (t: Omit<Toast, "id">) => {
      const id = ++seq.current;
      setToasts((ts) => [...ts.slice(-3), { ...t, id }]);
      // DESIGN.md › Feedback: 4s auto-dismiss, errors stay until dismissed.
      if (t.kind !== "error") window.setTimeout(() => dismiss(id), 4000);
    },
    [dismiss],
  );

  const value = useMemo(() => ({ push }), [push]);

  return (
    <Ctx.Provider value={value}>
      {children}
      <div
        className="pointer-events-none fixed right-lg bottom-[calc(var(--size-bottom-nav)+var(--space-lg))] z-50 flex w-[min(360px,calc(100vw-32px))] flex-col gap-sm md:bottom-lg"
        aria-live="polite"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            role={t.kind === "error" ? "alert" : "status"}
            className="frame chamfer-sm pointer-events-auto [--frame-border:var(--color-hairline-strong)] [--frame-fill:var(--color-surface-2)]"
          >
            <div className="frame-inner relative flex gap-md py-md pr-lg pl-[calc(var(--space-lg)+2px)]">
              <span className={clsx("absolute inset-y-0 left-0 w-[2px]", BAR[t.kind])} aria-hidden />
              <div className="min-w-0 flex-1">
                <div className="t-body-sm text-ink">
                  <span className={clsx("t-data-sm mr-sm", TAG_COLOR[t.kind])}>{TAG[t.kind]}</span>
                  {t.title}
                </div>
                {t.body && <div className="t-caption mt-xxs break-words text-ink-muted">{t.body}</div>}
              </div>
              <button
                type="button"
                aria-label="關閉通知"
                onClick={() => dismiss(t.id)}
                className="t-data-sm h-6 w-6 flex-none text-ink-muted hover:text-ink"
              >
                ✕
              </button>
            </div>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useToast must be used inside <ToastProvider>");
  return ctx;
}
