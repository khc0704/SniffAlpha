"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Scoreboard, ScoreboardFilters } from "./types";

export function scoreboardQuery(f: ScoreboardFilters) {
  const params = new URLSearchParams({ days: String(f.days), include_mock: String(f.includeMock) });
  if (f.symbol) params.set("symbol", f.symbol);
  if (f.provider) params.set("provider", f.provider);
  return params.toString();
}

export function useScoreboard(filters: ScoreboardFilters) {
  return useQuery({
    queryKey: ["scoreboard", filters] as const,
    queryFn: ({ signal }) => api<Scoreboard>(`/api/scoreboard?${scoreboardQuery(filters)}`, { signal }),
    refetchInterval: 60_000,
    placeholderData: (prev) => prev,
  });
}
