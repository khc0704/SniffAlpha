import type { Metadata, Viewport } from "next";
// Self-hosted fonts via @fontsource (no Google Fonts CDN — DESIGN.md › Note on Font Substitutes).
import "@fontsource/orbitron/700.css";
import "@fontsource/chakra-petch/500.css";
import "@fontsource/chakra-petch/600.css";
import "@fontsource/noto-sans-tc/400.css";
import "@fontsource/noto-sans-tc/500.css";
import "@fontsource/noto-sans-tc/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/600.css";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: { default: "SniffAlpha", template: "%s · SniffAlpha" },
  description: "SniffAlpha — 加密基金內部投資研究前台",
};

export const viewport: Viewport = {
  colorScheme: "dark",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-Hant-TW" className="h-full">
      <body className="bg-grid min-h-full">
        <Providers>{children}</Providers>
        <div className="scanlines" aria-hidden />
      </body>
    </html>
  );
}
