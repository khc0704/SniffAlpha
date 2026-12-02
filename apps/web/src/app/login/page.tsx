import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "登入" };

export default function LoginPage() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center px-lg py-section">
      <div className="brand-line fixed inset-x-0 top-0" aria-hidden />
      <Suspense>
        <LoginForm />
      </Suspense>
    </main>
  );
}
