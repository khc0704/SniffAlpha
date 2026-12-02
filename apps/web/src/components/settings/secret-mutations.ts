"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/queries";
import type { LlmCredential } from "@/lib/types";

export type CredentialScope = "user" | "org";

export function useSaveCredentialSecret() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { scope: CredentialScope; provider: string; api_key: string }) =>
      api<LlmCredential>("/api/llm/credentials", { method: "PUT", body }),
    gcTime: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.llmCredentials });
      qc.invalidateQueries({ queryKey: qk.llmStatus });
    },
  });
}

export function useChangePasswordSecret() {
  return useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      api<void>("/api/auth/password", { method: "POST", body }),
    gcTime: 0,
  });
}
