import type { Metadata } from "next";
import { Suspense } from "react";
import { ReportsList } from "./reports-list";

export const metadata: Metadata = { title: "報告 REPORTS" };

export default function ReportsPage() {
  return (
    <Suspense>
      <ReportsList />
    </Suspense>
  );
}
