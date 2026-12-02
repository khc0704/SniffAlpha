import type { Metadata } from "next";
import { UsersView } from "./users-view";

export const metadata: Metadata = { title: "使用者 USERS" };

export default function UsersPage() {
  return <UsersView />;
}
