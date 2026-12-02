import clsx from "clsx";
import type { Role } from "@/lib/types";

export const ROLES: { id: Role; en: string; zh: string; desc: string }[] = [
  { id: "admin", en: "ADMIN", zh: "管理員", desc: "全部權限，含使用者管理與公司 key" },
  { id: "trader", en: "TRADER", zh: "交易員", desc: "可編輯持倉、產生報告" },
  { id: "researcher", en: "RESEARCHER", zh: "研究員", desc: "持倉唯讀、可產生報告" },
];

const ROLE_CLASS: Record<Role, string> = {
  admin: "text-accent-violet",
  trader: "text-ink border-hairline-strong",
  researcher: "badge-tag",
};

export function roleLabel(role: Role) {
  return ROLES.find((r) => r.id === role) ?? { id: role, en: String(role).toUpperCase(), zh: "", desc: "" };
}

export function RoleBadge({ role, compact = false }: { role: Role; compact?: boolean }) {
  const r = roleLabel(role);
  return (
    <span className={clsx("badge", ROLE_CLASS[role])}>
      {r.en}
      {r.zh && <span className={clsx("zh font-body font-normal", compact && "max-md:hidden")}>{r.zh}</span>}
    </span>
  );
}
