import type { Metadata } from "next";
import { PortfolioView } from "./portfolio-view";

export const metadata: Metadata = { title: "持倉 PORTFOLIO" };

export default function PortfolioPage() {
  return <PortfolioView />;
}
