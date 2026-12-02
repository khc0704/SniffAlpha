"use client";

import * as RD from "@radix-ui/react-dialog";
import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { isUnauthorized, errorMessage } from "@/lib/api";
import { fmtClock } from "@/lib/format";
import { useLlmStatus, useLogout, useMe, useSources } from "@/lib/queries";
import type { SourceHealth, User } from "@/lib/types";
import { StatusLight, type Health, ErrorState, Skeleton } from "@/components/ui/primitives";
import {
  IconBoard,
  IconDecisions,
  IconLogout,
  IconMore,
  IconPortfolio,
  IconReports,
  IconScoreboard,
  IconSettings,
  IconUsers,
} from "./icons";

const NAV = [
  { href: "/board", zh: "看板", en: "BOARD", icon: IconBoard },
  { href: "/reports", zh: "報告", en: "REPORTS", icon: IconReports },
  { href: "/scoreboard", zh: "記分板", en: "SCOREBOARD", icon: IconScoreboard },
  { href: "/decisions", zh: "決策", en: "DECISIONS", icon: IconDecisions },
  { href: "/portfolio", zh: "持倉", en: "PORTFOLIO", icon: IconPortfolio },
  { href: "/settings", zh: "設定", en: "SETTINGS", icon: IconSettings },
  { href: "/admin/users", zh: "使用者", en: "USERS", icon: IconUsers, admin: true },
] as const;

function isActive(pathname: string, href: string) {
  if (href === "/board") return pathname === "/board" || pathname.startsWith("/coins");
  return pathname === href || pathname.startsWith(`${href}/`);
}

function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/board" className="block no-underline" aria-label="SniffAlpha 首頁">
      <span className={clsx("brand-text font-display font-bold tracking-[1.5px]", compact ? "text-[13px]" : "text-[20px]")}>
        {compact ? "SA" : "SNIFFALPHA"}
      </span>
    </Link>
  );
}

function Sidebar({ user }: { user: User }) {
  const pathname = usePathname();
  const items = NAV.filter((n) => !("admin" in n) || user.role === "admin");
  return (
    <div className="absolute top-0 bottom-0 left-0 z-30 hidden w-[var(--size-nav-collapsed)] border-r border-hairline bg-surface-1 md:block xl:w-[var(--size-nav)]">
      <nav aria-label="主要導覽" className="sticky top-[2px] flex h-[calc(100dvh-2px)] flex-col">
        <div className="flex h-[var(--size-status-bar)] items-center justify-center border-b border-hairline px-lg xl:justify-start">
          <span className="hidden xl:block">
            <Wordmark />
          </span>
          <span className="xl:hidden">
            <Wordmark compact />
          </span>
        </div>
        <ul className="flex flex-col gap-xxs py-md">
          {items.map((item) => {
            const active = isActive(pathname, item.href);
            const Icon = item.icon;
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className="nav-item justify-center xl:justify-start"
                  title={`${item.zh} ${item.en}`}
                >
                  <Icon />
                  <span className="sr-only xl:not-sr-only xl:flex xl:items-baseline xl:gap-sm">
                    <span className="zh">{item.zh}</span>
                    <span className="t-label text-[11px] opacity-80">{item.en}</span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="mt-auto hidden border-t border-hairline p-lg xl:block">
          <p className="t-caption text-ink-muted">內部研究參考，不構成投資建議。</p>
        </div>
      </nav>
    </div>
  );
}

const MOBILE_TABS = 4;

const tabClass = (active: boolean) =>
  clsx(
    "relative flex min-h-[44px] flex-1 flex-col items-center justify-center gap-xxs no-underline",
    active ? "bg-surface-2 text-primary" : "text-ink-muted",
  );

function TabMarker({ active }: { active: boolean }) {
  return active ? <span className="absolute inset-x-0 top-0 h-[2px] bg-primary" aria-hidden /> : null;
}

function BottomNav({ user }: { user: User }) {
  const pathname = usePathname();
  const [moreOpen, setMoreOpen] = useState(false);
  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setMoreOpen(false);
  }
  const items = NAV.filter((n) => !("admin" in n) || user.role === "admin");
  const tabs = items.slice(0, MOBILE_TABS);
  const overflow = items.slice(MOBILE_TABS);
  const moreActive = overflow.some((item) => isActive(pathname, item.href));

  return (
    <nav
      aria-label="主要導覽"
      className="fixed inset-x-0 bottom-0 z-30 flex h-[var(--size-bottom-nav)] border-t border-hairline bg-surface-1 md:hidden"
    >
      {tabs.map((item) => {
        const active = isActive(pathname, item.href);
        const Icon = item.icon;
        return (
          <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined} className={tabClass(active)}>
            <TabMarker active={active} />
            <Icon />
            <span className="zh text-[11px] leading-none">{item.zh}</span>
          </Link>
        );
      })}
      <RD.Root open={moreOpen} onOpenChange={setMoreOpen}>
        <RD.Trigger className={tabClass(moreActive || moreOpen)} aria-label="更多頁面">
          <TabMarker active={moreActive} />
          <IconMore />
          <span className="zh text-[11px] leading-none">更多</span>
        </RD.Trigger>
        <RD.Portal>
          <RD.Overlay className="fixed inset-x-0 top-0 bottom-[var(--size-bottom-nav)] z-40 bg-canvas/70 md:hidden" />
          <RD.Content
            aria-describedby={undefined}
            className="sheet-in fixed inset-x-0 bottom-[var(--size-bottom-nav)] z-40 border-t border-hairline-strong bg-surface-3 pb-sm shadow-[var(--shadow-level-3)] md:hidden"
          >
            <RD.Title className="t-label px-lg pt-md pb-sm text-ink-muted">
              <span className="text-primary-dim">{"//"}</span> MORE <span className="zh">更多</span>
            </RD.Title>
            <ul className="flex flex-col">
              {overflow.map((item) => {
                const active = isActive(pathname, item.href);
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      className="nav-item min-h-[48px]"
                      onClick={() => setMoreOpen(false)}
                    >
                      <Icon />
                      <span className="zh">{item.zh}</span>
                      <span className="t-label text-[11px] opacity-80">{item.en}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </RD.Content>
        </RD.Portal>
      </RD.Root>
    </nav>
  );
}

export function healthFromSources(sources: SourceHealth[] | undefined, failed: boolean): { health: Health; title: string } {
  if (failed) return { health: "error", title: "無法取得資料來源狀態" };
  if (!sources) return { health: "unknown", title: "讀取中" };
  if (sources.length === 0) return { health: "stale", title: "尚無資料來源回報" };
  const ok = sources.filter((s) => s.status === "ok");
  const bad = sources.filter((s) => s.status === "error");
  const title = sources
    .map((s) => `${s.source}: ${s.status}${s.latency_ms != null ? ` ${s.latency_ms}ms` : ""}${s.last_error ? ` — ${s.last_error}` : ""}`)
    .join("\n");
  if (ok.length === 0 && bad.length > 0) return { health: "error", title };
  if (bad.length > 0 || ok.length === 0) return { health: "stale", title };
  return { health: "live", title };
}

function Clocks() {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    const tick = () => setNow(new Date());
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, []);
  return (
    <>
      <span className="hidden whitespace-nowrap md:inline">
        <span className="text-ink-muted">UTC </span>
        <span className="text-ink">{now ? fmtClock(now, "utc") : "--:--:--"}</span>
      </span>
      <span className="whitespace-nowrap">
        <span className="text-ink-muted">TPE </span>
        <span className="text-ink">{now ? fmtClock(now, "tpe") : "--:--:--"}</span>
      </span>
    </>
  );
}

function StatusBar({ user }: { user: User }) {
  const router = useRouter();
  const sources = useSources();
  const llm = useLlmStatus();
  const logout = useLogout();
  const { health, title } = healthFromSources(sources.data, sources.isError);
  const provider = llm.data?.default_provider;
  const providerModel = llm.data?.providers?.find((p) => p.provider === provider)?.model;
  const okCount = sources.data?.filter((s) => s.status === "ok").length ?? 0;

  return (
    <header
      className="t-data-sm fixed top-[2px] right-0 left-0 z-20 flex h-[var(--size-status-bar)] items-center gap-lg overflow-hidden border-b border-hairline bg-surface-1 px-lg text-ink-muted md:left-[var(--size-nav-collapsed)] xl:left-[var(--size-nav)]"
      aria-label="狀態列"
    >
      <span className="md:hidden">
        <Wordmark compact />
      </span>
      <span className="flex items-center gap-sm" title={title}>
        <StatusLight health={health === "unknown" ? "unknown" : health} label={health === "unknown" ? "…" : undefined} />
        {sources.data && (
          <span className="hidden text-ink-muted md:inline">
            {okCount}/{sources.data.length} SRC
          </span>
        )}
      </span>
      <Clocks />
      <span className="flex min-w-0 items-center gap-sm" title={providerModel ? `${provider} · ${providerModel}` : undefined}>
        <span className="hidden text-ink-muted md:inline">LLM</span>
        {provider === "mock" ? (
          <StatusLight health="mock" label="MOCK" />
        ) : provider ? (
          <span className="truncate text-ink">
            {provider}
            {providerModel && <span className="hidden text-ink-muted xl:inline"> · {providerModel}</span>}
          </span>
        ) : (
          <span>—</span>
        )}
      </span>
      <span className="ml-auto flex items-center gap-sm">
        <span className="hidden truncate md:inline">
          <span className="text-ink">{user.display_name || user.username}</span>
          <span className="text-ink-muted"> [{user.role}]</span>
        </span>
        <button
          type="button"
          className="btn btn-ghost btn-sm h-[26px]"
          aria-label="登出"
          title="登出"
          onClick={() =>
            logout.mutate(undefined, {
              onSettled: () => router.replace("/login"),
            })
          }
        >
          <IconLogout />
          <span className="hidden xl:inline">LOGOUT</span>
        </button>
      </span>
    </header>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const me = useMe();
  const unauthorized = me.isError && isUnauthorized(me.error);

  useEffect(() => {
    if (unauthorized) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [unauthorized, router, pathname]);

  if (me.isPending || unauthorized) {
    return (
      <div className="flex min-h-dvh items-center justify-center" aria-busy="true">
        <div className="flex w-64 flex-col items-center gap-md">
          <span className="t-label text-ink-muted">
            <span className="text-primary-dim">{"//"}</span> AUTHENTICATING…
          </span>
          <Skeleton className="h-[2px] w-full" />
        </div>
      </div>
    );
  }

  if (me.isError) {
    return (
      <div className="flex min-h-dvh items-center justify-center p-lg">
        <div className="frame chamfer-md w-full max-w-lg">
          <div className="frame-inner">
            <ErrorState
              message="無法連線到 SniffAlpha API。請確認後端已啟動（uv run sniffalpha serve）。"
              detail={errorMessage(me.error)}
              onRetry={() => me.refetch()}
            />
          </div>
        </div>
      </div>
    );
  }

  const user = me.data;
  return (
    <div className="relative min-h-dvh">
      <a
        href="#main"
        className="t-button sr-only z-50 bg-primary px-lg py-sm text-on-primary no-underline focus:not-sr-only focus:fixed focus:top-sm focus:left-sm"
      >
        跳到主要內容
      </a>
      <div className="brand-line fixed inset-x-0 top-0 z-40" aria-hidden />
      <Sidebar user={user} />
      <StatusBar user={user} />
      <main
        id="main"
        className="min-h-dvh px-lg pt-[calc(var(--size-status-bar)+2px+var(--space-xl))] pb-[calc(var(--size-bottom-nav)+var(--space-xl))] md:pb-section md:pl-[calc(var(--size-nav-collapsed)+var(--space-xl))] md:pr-xl xl:pl-[calc(var(--size-nav)+var(--space-xl))]"
      >
        <div className="mx-auto w-full max-w-[1680px]">{children}</div>
      </main>
      <BottomNav user={user} />
    </div>
  );
}

export function useCurrentUser(): User | undefined {
  return useMe().data;
}
