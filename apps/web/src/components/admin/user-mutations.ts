"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/queries";
import type { Role, User } from "@/lib/types";

export type NewUser = { username: string; display_name: string; password: string; role: Role };

export function useCreateUserSecret() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: NewUser) => api<User>("/api/admin/users", { method: "POST", body }),
    gcTime: 0,
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}

export function useResetPasswordSecret() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, password }: { id: number; password: string }) =>
      api<User>(`/api/admin/users/${id}`, { method: "PATCH", body: { password } }),
    gcTime: 0,
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.users }),
  });
}
