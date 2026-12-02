import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-lg px-lg text-center">
      <div className="brand-line fixed inset-x-0 top-0" aria-hidden />
      <p className="t-data-xl text-ink">404</p>
      <p className="t-label text-ink-muted">
        <span className="text-primary-dim">{"//"}</span> NO SIGNAL — <span className="zh">找不到這個頁面</span>
      </p>
      <Link href="/board" className="btn btn-secondary">
        BACK TO BOARD <span className="zh">回到看板</span>
      </Link>
    </main>
  );
}
