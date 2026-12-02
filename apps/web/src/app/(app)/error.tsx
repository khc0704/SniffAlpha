"use client";

import { ErrorState, Panel } from "@/components/ui/primitives";

export default function AppError({ error, retry }: { error: unknown; retry: () => void }) {
  const detail = error instanceof Error ? `${error.message}${"digest" in error && error.digest ? `\ndigest: ${String(error.digest)}` : ""}` : String(error);
  return (
    <Panel title="RUNTIME ERROR">
      <ErrorState message="這個畫面發生錯誤。可以重試，或回到看板。" detail={detail} onRetry={retry} />
    </Panel>
  );
}
