"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { isUnauthorized } from "@/lib/api";
import { ToastProvider } from "@/components/ui/toast";
import { TooltipProvider } from "@/components/evidence/evidence";

function redirectToLogin() {
  if (typeof window === "undefined") return;
  const { pathname, search } = window.location;
  if (pathname.startsWith("/login")) return;
  const next = encodeURIComponent(pathname + search);
  window.location.replace(`/login?next=${next}`);
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        queryCache: new QueryCache({
          onError: (err, query) => {
            // `me` is handled by the AuthGate itself; any other 401 means the session expired.
            if (isUnauthorized(err) && query.queryKey[0] !== "auth") redirectToLogin();
          },
        }),
        mutationCache: new MutationCache({
          onError: (err) => {
            if (isUnauthorized(err)) redirectToLogin();
          },
        }),
        defaultOptions: {
          queries: {
            retry: (count, err) => !isUnauthorized(err) && count < 1,
            refetchOnWindowFocus: false,
            staleTime: 5_000,
          },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <ToastProvider>{children}</ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>
  );
}
