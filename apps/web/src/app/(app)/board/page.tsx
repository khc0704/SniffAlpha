import type { Metadata } from "next";
import { BoardView } from "./board-view";

export const metadata: Metadata = { title: "看板 BOARD" };

export default function BoardPage() {
  return <BoardView />;
}
