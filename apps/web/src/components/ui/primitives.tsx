"use client";

import clsx from "clsx";
import Link from "next/link";
import {
  forwardRef,
  useId,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { DASH, fmtSignedPct, trendArrow, trendOf, type Trend } from "@/lib/format";
import type { Confidence, Direction } from "@/lib/types";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
  size?: "md" | "sm";
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", loading = false, size = "md", className, children, disabled, type = "button", ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={clsx("btn", `btn-${variant}`, size === "sm" && "btn-sm", className)}
      {...rest}
    >
      {loading ? (
        <>
          <span className="spin-square" aria-hidden />
          <span>PROCESSING…</span>
        </>
      ) : (
        children
      )}
    </button>
  );
});

export function ButtonLink({
  href,
  variant = "secondary",
  size = "md",
  className,
  children,
  ...rest
}: { href: string; variant?: Variant; size?: "md" | "sm"; className?: string; children: ReactNode } & Omit<
  React.AnchorHTMLAttributes<HTMLAnchorElement>,
  "href"
>) {
  return (
    <Link href={href} className={clsx("btn", `btn-${variant}`, size === "sm" && "btn-sm", className)} {...rest}>
      {children}
    </Link>
  );
}

export function Panel({
  title,
  actions,
  raised = false,
  chamfer = "md",
  hud = false,
  className,
  bodyClassName,
  children,
  id,
  as: As = "section",
  "aria-label": ariaLabel,
}: {
  title?: ReactNode;
  actions?: ReactNode;
  raised?: boolean;
  chamfer?: "sm" | "md" | "lg";
  hud?: boolean;
  className?: string;
  bodyClassName?: string;
  children?: ReactNode;
  id?: string;
  as?: "section" | "div" | "article" | "aside";
  "aria-label"?: string;
}) {
  return (
    <As
      id={id}
      aria-label={ariaLabel}
      className={clsx("frame", `chamfer-${chamfer}`, raised && "frame-raised", hud && "hud", className)}
    >
      {hud && <HudCorners chamfer={chamfer} />}
      <div className={clsx("frame-inner flex flex-col", bodyClassName ?? "p-lg")}>
        {(title || actions) && (
          <header className="mb-md flex min-h-6 flex-wrap items-center justify-between gap-sm">
            {typeof title === "string" ? <SectionLabel>{title}</SectionLabel> : title}
            {actions && <div className="flex flex-wrap items-center gap-sm">{actions}</div>}
          </header>
        )}
        {children}
      </div>
    </As>
  );
}

export function HudCorners({ chamfer = "sm" }: { chamfer?: "sm" | "md" | "lg" }) {
  return (
    <>
      <span className="hud-c hud-tl" aria-hidden />
      <span className="hud-c hud-br" aria-hidden />
      {chamfer === "sm" && (
        <>
          <span className="hud-c hud-tr" aria-hidden />
          <span className="hud-c hud-bl" aria-hidden />
        </>
      )}
    </>
  );
}

const CJK_RUN = /([\u3000-\u303f\u3400-\u9fff\uff00-\uffef]+)/;

export function Zh({ children }: { children: ReactNode }) {
  if (typeof children !== "string") return <>{children}</>;
  return (
    <>
      {children.split(CJK_RUN).map((part, i) =>
        i % 2 === 1 ? (
          <span key={i} className="zh">
            {part}
          </span>
        ) : (
          part
        ),
      )}
    </>
  );
}

export function SectionLabel({ children, className, as: As = "h2" }: { children: ReactNode; className?: string; as?: "h1" | "h2" | "h3" | "span" }) {
  return (
    <As className={clsx("t-label text-ink-muted", className)}>
      <span className="text-primary-dim" aria-hidden>
        {"// "}
      </span>
      <Zh>{children}</Zh>
    </As>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-xl flex flex-wrap items-end justify-between gap-lg">
      <div className="min-w-0">
        <h1 className="t-display-lg text-ink max-md:text-[24px]">{title}</h1>
        {subtitle && <p className="t-body-sm mt-xs text-ink-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-sm">{actions}</div>}
    </div>
  );
}

export function StatTile({
  label,
  value,
  delta,
  deltaLabel,
  foot,
  loading,
  ariaValue,
}: {
  label: string;
  value: ReactNode;
  delta?: number | null;
  deltaLabel?: string;
  foot?: ReactNode;
  loading?: boolean;
  ariaValue?: string;
}) {
  return (
    <div className="frame chamfer-sm hud">
      <HudCorners chamfer="sm" />
      <div className="frame-inner flex min-h-[104px] flex-col justify-between gap-xs px-lg py-md">
        <div className="t-label text-ink-muted">
          <Zh>{label}</Zh>
        </div>
        {loading ? (
          <div className="skeleton h-[31px] w-3/4" />
        ) : (
          <div className="t-data-xl truncate text-ink max-md:text-[22px]" aria-label={ariaValue}>
            {value}
          </div>
        )}
        <div className="t-data-sm flex min-h-4 flex-wrap items-center gap-x-sm text-ink-muted">
          {delta !== undefined && !loading && <Change value={delta} />}
          {deltaLabel && <span>{deltaLabel}</span>}
          {foot}
        </div>
      </div>
    </div>
  );
}

export const TREND_TEXT_COLOR: Record<Trend, string> = {
  up: "text-market-up",
  down: "text-market-down",
  flat: "text-ink-muted",
};

export function Change({ value, digits = 2, className }: { value: number | null | undefined; digits?: number; className?: string }) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return <span className={clsx("text-ink-muted", className)}>{DASH}</span>;
  }
  const t = trendOf(value, digits);
  return (
    <span
      className={clsx(
        "whitespace-nowrap tabular-nums",
        TREND_TEXT_COLOR[t],
        className,
      )}
    >
      <TrendGlyph trend={t} />{" "}
      {fmtSignedPct(value, digits)}
    </span>
  );
}

export function TrendGlyph({ trend, className }: { trend: Trend; className?: string }) {
  return (
    <span className={clsx("trend-glyph", className)} aria-hidden>
      {trendArrow(trend)}
    </span>
  );
}

const DIR_TREND: Record<Direction, Trend> = { bullish: "up", bearish: "down", neutral: "flat" };
const DIR_TEXT: Record<Direction, string> = { bullish: "看多", bearish: "看空", neutral: "中性" };
export function DirectionBadge({ direction }: { direction: Direction | null | undefined }) {
  if (!direction) return null;
  return (
    <span className={clsx("badge", `badge-${direction}`)}>
      <TrendGlyph trend={DIR_TREND[direction]} />
      <span className="zh">{DIR_TEXT[direction]}</span>
    </span>
  );
}

const CONF_TEXT: Record<Confidence, string> = { high: "HIGH", medium: "MED", low: "LOW" };
export function ConfidenceBadge({ confidence }: { confidence: Confidence | null | undefined }) {
  if (!confidence) return null;
  return (
    <span className={clsx("badge", `badge-conf-${confidence}`)} title="信心度">
      <span className="sr-only">信心度 </span>
      {CONF_TEXT[confidence]}
    </span>
  );
}

export function TickerChip({ symbol, href }: { symbol: string; href?: string }) {
  if (href)
    return (
      <Link href={href} className="ticker-chip hover:border-primary-dim hover:text-primary">
        {symbol}
      </Link>
    );
  return <span className="ticker-chip">{symbol}</span>;
}

export type Health = "live" | "stale" | "error" | "mock" | "unknown";
const HEALTH_COLOR: Record<Health, string> = {
  live: "text-semantic-success",
  stale: "text-accent-yellow",
  error: "text-semantic-danger",
  mock: "text-accent-magenta",
  unknown: "text-ink-muted",
};
export function StatusLight({ health, label, title }: { health: Health; label?: string; title?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-xs whitespace-nowrap", HEALTH_COLOR[health])} title={title}>
      <span className={clsx("status-dot", health === "live" && "is-live")} aria-hidden />
      <span>[{label ?? health.toUpperCase()}]</span>
    </span>
  );
}

export function Field({
  label,
  error,
  hint,
  children,
  htmlFor,
}: {
  label: string;
  error?: string | null;
  hint?: ReactNode;
  children: ReactNode;
  htmlFor?: string;
}) {
  return (
    <div className="flex flex-col gap-xs">
      <label htmlFor={htmlFor} className="t-label text-ink-muted">
        <Zh>{label}</Zh>
      </label>
      {children}
      {error ? (
        <p className="t-caption text-semantic-danger" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="t-caption text-ink-muted">{hint}</p>
      ) : null}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }>(
  function Input({ className, invalid, ...rest }, ref) {
    return <input ref={ref} className={clsx("input", invalid && "input-invalid", className)} aria-invalid={invalid || undefined} {...rest} />;
  },
);

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={clsx("input pr-xl", className)} {...rest}>
      {children}
    </select>
  );
}

export function useFieldId(prefix: string) {
  const id = useId();
  return `${prefix}-${id}`;
}

export function EmptyState({ message, action }: { message: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-md px-lg py-xxl text-center">
      <p className="t-label text-ink-muted">
        <span className="text-primary-dim">{"//"}</span> NO SIGNAL — <span className="zh">{message}</span>
      </p>
      {action}
    </div>
  );
}

export function ErrorState({
  message,
  detail,
  onRetry,
  compact = false,
}: {
  message: string;
  detail?: string | null;
  onRetry?: () => void;
  compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className={clsx("flex flex-col gap-sm", compact ? "py-sm" : "items-start px-lg py-xl")} role="alert">
      <p className="t-body text-ink">
        <span className="t-data-sm mr-sm text-semantic-danger">[ERROR]</span>
        {message}
      </p>
      <div className="flex flex-wrap items-center gap-sm">
        {onRetry && (
          <Button size="sm" onClick={onRetry}>
            RETRY 重試
          </Button>
        )}
        {detail && (
          <button
            type="button"
            className="t-data-sm text-ink-muted underline-offset-2 hover:text-ink hover:underline"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
          >
            {open ? "▾" : "▸"} 技術細節
          </button>
        )}
      </div>
      {open && detail && (
        <pre className="t-code max-w-full overflow-auto rounded-xs border border-hairline bg-canvas p-md text-ink-muted">
          {detail}
        </pre>
      )}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("skeleton", className)} aria-hidden />;
}

export function SkeletonRows({ rows = 5, cols = 4 }: { rows?: number; cols?: number }) {
  return (
    <div className="flex flex-col gap-sm py-sm" aria-busy="true" aria-label="載入中">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="grid gap-md" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
          {Array.from({ length: cols }).map((__, j) => (
            <Skeleton key={j} className="h-5" />
          ))}
        </div>
      ))}
    </div>
  );
}

export function Caption({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={clsx("t-caption text-ink-muted", className)}>{children}</p>;
}
