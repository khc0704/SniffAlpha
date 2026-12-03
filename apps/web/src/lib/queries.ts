"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import type {
  BoardRow,
  Decision,
  DecisionInput,
  DecisionPatch,
  DecisionStatus,
  Instrument,
  Kline,
  KlineInterval,
  LlmCredential,
  LlmStatus,
  MarketOverview,
  Position,
  Radar,
  Rating,
  Report,
  ReportSummary,
  ReportType,
  Snapshot,
  SourceHealth,
  User,
  WatchlistItem,
} from "./types";

export const qk = {
  me: ["auth", "me"] as const,
  sources: ["system", "sources"] as const,
  llmStatus: ["llm", "status"] as const,
  llmCredentials: ["llm", "credentials"] as const,
  board: ["market", "board"] as const,
  overview: ["market", "overview"] as const,
  klines: (symbol: string, interval: KlineInterval) => ["market", "klines", symbol, interval] as const,
  instruments: (q: string) => ["instruments", q] as const,
  watchlist: ["watchlist"] as const,
  reports: (filters: { type?: string; symbol?: string }) => ["reports", "list", filters] as const,
  report: (id: number) => ["reports", "one", id] as const,
  positions: ["portfolio", "positions"] as const,
  users: ["admin", "users"] as const,
  snapshot: (id: number) => ["snapshots", id] as const,
  decisions: (filters: DecisionFilters) => ["decisions", "list", filters] as const,
  decision: (id: number) => ["decisions", "one", id] as const,
  radar: (scope: string) => ["radar", scope] as const,
};

export function useMe() {
  return useQuery({
    queryKey: qk.me,
    queryFn: () => api<User>("/api/auth/me"),
    retry: false,
    staleTime: 60_000,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { username: string; password: string }) =>
      api<User>("/api/auth/login", { method: "POST", body }),
    onSuccess: (user) => {
      qc.clear();
      qc.setQueryData(qk.me, user);
    },
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/api/auth/logout", { method: "POST" }),
    onSettled: () => qc.clear(),
  });
}

export function useChangePassword() {
  return useMutation({
    gcTime: 0,
    mutationFn: (body: { current_password: string; new_password: string }) =>
      api<void>("/api/auth/password", { method: "POST", body }),
  });
}

export function useSources() {
  return useQuery({
    queryKey: qk.sources,
    queryFn: () => api<SourceHealth[]>("/api/system/sources"),
    refetchInterval: 30_000,
  });
}

export function useLlmStatus() {
  return useQuery({
    queryKey: qk.llmStatus,
    queryFn: () => api<LlmStatus>("/api/llm/status"),
    refetchInterval: 60_000,
  });
}

export function useBoard() {
  return useQuery({
    queryKey: qk.board,
    queryFn: () => api<BoardRow[]>("/api/market/board"),
    refetchInterval: 10_000,
    refetchIntervalInBackground: false,
  });
}

export function useOverview() {
  return useQuery({
    queryKey: qk.overview,
    queryFn: () => api<MarketOverview>("/api/market/overview"),
    refetchInterval: 60_000,
  });
}

export function useKlines(symbol: string, interval: KlineInterval) {
  return useQuery({
    queryKey: qk.klines(symbol, interval),
    queryFn: () =>
      api<Kline[]>(`/api/market/klines?symbol=${encodeURIComponent(symbol)}&interval=${interval}&limit=300`),
    refetchInterval: 30_000,
  });
}

export function useInstrumentSearch(q: string) {
  const term = q.trim();
  return useQuery({
    queryKey: qk.instruments(term),
    queryFn: ({ signal }) =>
      api<Instrument[]>(`/api/instruments?q=${encodeURIComponent(term)}&limit=12`, { signal }),
    enabled: term.length > 0,
    staleTime: 60_000,
  });
}

export function useWatchlist() {
  return useQuery({ queryKey: qk.watchlist, queryFn: () => api<WatchlistItem[]>("/api/watchlist") });
}

export function useAddWatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (symbol: string) => api<WatchlistItem>("/api/watchlist", { method: "POST", body: { symbol } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.watchlist });
      qc.invalidateQueries({ queryKey: qk.board });
      qc.invalidateQueries({ queryKey: qk.radar("watchlist") });
    },
  });
}

export function useRemoveWatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/api/watchlist/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.watchlist });
      qc.invalidateQueries({ queryKey: qk.board });
      qc.invalidateQueries({ queryKey: qk.radar("watchlist") });
    },
  });
}

export function useCreateSnapshot() {
  return useMutation({
    mutationFn: (body: { scope: "coin"; symbol: string } | { scope: "market" }) =>
      api<Snapshot>("/api/snapshots", { method: "POST", body }),
  });
}

export function useReports(filters: { type?: string; symbol?: string; limit?: number }) {
  const params = new URLSearchParams();
  if (filters.type) params.set("type", filters.type);
  if (filters.symbol) params.set("symbol", filters.symbol);
  params.set("limit", String(filters.limit ?? 50));
  return useQuery({
    queryKey: qk.reports({ type: filters.type, symbol: filters.symbol }),
    queryFn: () => api<ReportSummary[]>(`/api/reports?${params.toString()}`),
    refetchInterval: (query) =>
      query.state.data?.some((r) => r.status === "queued" || r.status === "running") ? 3000 : false,
  });
}

export function useReport(id: number) {
  return useQuery({
    queryKey: qk.report(id),
    queryFn: () => api<Report>(`/api/reports/${id}`),
    enabled: Number.isFinite(id),
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "queued" || s === "running" ? 1500 : false;
    },
  });
}

export function useCreateReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { type: ReportType; symbol?: string; provider?: string }) =>
      api<Report>("/api/reports", { method: "POST", body }),
    onSuccess: (report) => {
      qc.setQueryData(qk.report(report.id), report);
      qc.invalidateQueries({ queryKey: ["reports", "list"] });
    },
  });
}

export function useFeedback(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (rating: Rating) =>
      api<void>(`/api/reports/${id}/feedback`, { method: "POST", body: { rating } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.report(id) }),
  });
}

export type PositionInput = {
  symbol: string;
  side: "long" | "short";
  weight_pct: number;
  entry_price: number | null;
  leverage: number | null;
  note: string | null;
};

export function usePositions() {
  return useQuery({ queryKey: qk.positions, queryFn: () => api<Position[]>("/api/portfolio/positions") });
}

export function useSavePosition() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: number; body: PositionInput }) =>
      id
        ? api<Position>(`/api/portfolio/positions/${id}`, { method: "PATCH", body })
        : api<Position>("/api/portfolio/positions", { method: "POST", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.positions }),
  });
}

export function useDeletePosition() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/api/portfolio/positions/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.positions }),
  });
}

export function useLlmCredentials() {
  return useQuery({ queryKey: qk.llmCredentials, queryFn: () => api<LlmCredential[]>("/api/llm/credentials") });
}

export function useSaveCredential() {
  const qc = useQueryClient();
  return useMutation({
    gcTime: 0,
    mutationFn: (body: { scope: "user" | "org"; provider: string; api_key: string }) =>
      api<LlmCredential>("/api/llm/credentials", { method: "PUT", body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.llmCredentials });
      qc.invalidateQueries({ queryKey: qk.llmStatus });
    },
  });
}

export function useDeleteCredential() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/api/llm/credentials/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.llmCredentials });
      qc.invalidateQueries({ queryKey: qk.llmStatus });
    },
  });
}

export function useUsers(enabled: boolean) {
  return useQuery({ queryKey: qk.users, queryFn: () => api<User[]>("/api/admin/users"), enabled });
}

export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    gcTime: 0,
    mutationFn: (body: { username: string; display_name: string; password: string; role: string }) =>
      api<User>("/api/admin/users", { method: "POST", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    gcTime: 0,
    mutationFn: ({
      id,
      body,
    }: {
      id: number;
      body: { display_name?: string; role?: string; is_active?: boolean; password?: string };
    }) => api<User>(`/api/admin/users/${id}`, { method: "PATCH", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

export interface DecisionFilters {
  symbol?: string;
  status?: DecisionStatus;
  mine?: boolean;
  reportId?: number;
}

export function useDecisions(filters: DecisionFilters) {
  const key = {
    symbol: filters.symbol || undefined,
    status: filters.status,
    mine: filters.mine || undefined,
    reportId: filters.reportId || undefined,
  };
  return useQuery({
    queryKey: qk.decisions(key),
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ limit: "100" });
      if (key.symbol) params.set("symbol", key.symbol);
      if (key.status) params.set("status", key.status);
      if (key.mine) params.set("mine", "true");
      if (key.reportId) params.set("report_id", String(key.reportId));
      return api<Decision[]>(`/api/decisions?${params}`, { signal });
    },
    refetchInterval: 30_000,
  });
}

export function useDecision(id: number | null) {
  return useQuery({
    queryKey: qk.decision(id ?? 0),
    queryFn: ({ signal }) => api<Decision>(`/api/decisions/${id}`, { signal }),
    enabled: id != null,
  });
}

export function useCreateDecision() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: DecisionInput) => api<Decision>("/api/decisions", { method: "POST", body }),
    onSuccess: (d) => {
      qc.setQueryData(qk.decision(d.id), d);
      qc.invalidateQueries({ queryKey: ["decisions", "list"] });
    },
  });
}

export function useUpdateDecision() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: DecisionPatch }) =>
      api<Decision>(`/api/decisions/${id}`, { method: "PATCH", body }),
    onSuccess: (d) => {
      qc.setQueryData(qk.decision(d.id), d);
      qc.invalidateQueries({ queryKey: ["decisions", "list"] });
    },
  });
}

export function useRadar(symbols?: string[]) {
  const scope = symbols?.length ? [...new Set(symbols.map((s) => s.toUpperCase()))].sort().join(",") : "watchlist";
  return useQuery({
    queryKey: qk.radar(scope),
    queryFn: ({ signal }) => api<Radar>(scope === "watchlist" ? "/api/radar" : `/api/radar?symbols=${scope}`, { signal }),
    refetchInterval: 60_000,
  });
}
