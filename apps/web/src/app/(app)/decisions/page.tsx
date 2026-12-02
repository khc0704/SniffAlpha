import type { Metadata } from "next";
import { Suspense } from "react";
import { DecisionsView } from "./decisions-view";

export const metadata: Metadata = { title: "決策 DECISIONS" };

export default function DecisionsPage() {
  return (
    <Suspense>
      <DecisionsView />
    </Suspense>
  );
}
