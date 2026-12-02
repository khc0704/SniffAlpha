import { ButtonLink, Panel } from "@/components/ui/primitives";

export function Forbidden({ message = "此頁僅限管理員（admin）使用。" }: { message?: string }) {
  return (
    <Panel title="ACCESS 存取權限">
      <div className="flex flex-col items-center justify-center gap-md px-lg py-xxl text-center" role="alert">
        <p className="t-data-xl text-semantic-danger">403</p>
        <p className="t-label text-ink-muted">
          <span className="text-primary-dim">{"//"}</span> ACCESS DENIED — <span className="zh">{message}</span>
        </p>
        <p className="t-body-sm text-ink-muted">需要調整權限請聯絡管理員。</p>
        <ButtonLink href="/board">
          BACK <span className="zh">回到看板</span>
        </ButtonLink>
      </div>
    </Panel>
  );
}
