import type { Metadata } from "next";
import { Suspense } from "react";
import { ScoreboardView } from "./scoreboard-view";

export const metadata: Metadata = { title: "記分板 SCOREBOARD" };

export default function ScoreboardPage() {
  return (
    <Suspense>
      <ScoreboardView />
    </Suspense>
  );
}
