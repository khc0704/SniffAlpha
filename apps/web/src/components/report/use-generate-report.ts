"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { errorMessage } from "@/lib/api";
import { useCreateReport } from "@/lib/queries";
import type { ReportType } from "@/lib/types";
import { useToast } from "@/components/ui/toast";

/** POST /api/reports then jump to the report page (which polls while queued/running). */
export function useGenerateReport() {
  const router = useRouter();
  const toast = useToast();
  const create = useCreateReport();
  const [pendingKey, setPendingKey] = useState<string | null>(null);

  function generate(type: ReportType, symbol?: string) {
    const key = `${type}:${symbol ?? ""}`;
    setPendingKey(key);
    create.mutate(
      type === "coin_deep_dive" ? { type, symbol } : { type },
      {
        onSuccess: (report) => {
          toast.push({ kind: "info", title: type === "daily_brief" ? "每日晨報已排入佇列" : `${symbol} 深度報告已排入佇列` });
          router.push(`/reports/${report.id}`);
        },
        onError: (err) => toast.push({ kind: "error", title: "無法建立報告", body: errorMessage(err) }),
        onSettled: () => setPendingKey(null),
      },
    );
  }

  return {
    generate,
    isPending: (type: ReportType, symbol?: string) => pendingKey === `${type}:${symbol ?? ""}`,
    anyPending: pendingKey !== null,
  };
}
