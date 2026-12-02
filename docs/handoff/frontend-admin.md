# 交接檔：frontend-admin（Sprint 01）

最後更新：2026-12-02 22:45 UTC

## 範圍（只能寫這些）
- `apps/web/src/app/(app)/{portfolio,settings,admin}/**`
- `apps/web/src/components/{portfolio,settings,admin}/**`
- `docs/frontend/admin-pages.md`

`src/lib/*`、`src/components/ui/*`、`src/components/shell/*` 屬於 frontend-core，只讀。

## 任務
`docs/sprints/sprint-01.md` 前端第 7–9 頁：/portfolio、/settings、/admin/users。交付 00:10 UTC。優先序：/settings → /portfolio → /admin/users。

## 已完成
- 三頁初版程式完成，`tsc --noEmit` 與我範圍內的 eslint 通過：
  - `/settings`：`app/(app)/settings/{page,settings-view}.tsx` ＋ `components/settings/{llm-status-panel,credential-panel,password-panel,secret-mutations}`。
  - `/portfolio`：`app/(app)/portfolio/{page,portfolio-view}.tsx` ＋ `components/portfolio/{position-form,positions-table}`。
  - `/admin/users`：`app/(app)/admin/users/{page,users-view}.tsx`、`app/(app)/admin/page.tsx`（導向 /admin/users）＋ `components/admin/{role-badge,forbidden,user-dialogs,user-actions-menu,users-table,user-mutations}`。

## 進行中
- 對真實後端整合測試（127.0.0.1:8000 已有人啟動；3100 已有人跑 `next dev`，同一個 apps/web 目錄，直接用它）。

## 下一步
1. 用 Playwright 跑三頁流程、截圖 `.screenshots/admin-*.png`（1440×900、390×844），對照 DESIGN.md 修正。
2. `npm run lint`、`npm run build`。
3. `docs/frontend/admin-pages.md`。

## 重要決策
- frontend-core 的草稿 `portfolio-view.tsx`、`settings-view.tsx` 已改寫；子元件搬到 `components/<area>/`，`app/` 下只留頁面組裝。
- 含機密的 mutation（API key、密碼、建立使用者、重設密碼）不用共用 hook，改用自己的 `secret-mutations.ts`／`user-mutations.ts`：`gcTime: 0`，送出後 `reset()`，機密不殘留在 MutationCache；輸入框沒有 `name` 屬性、form 用 `method="post"`，未 hydrate 時原生送出也不會把值放進 URL。
- 契約的 Position 沒有「數量」，只有 `weight_pct`（脫敏比例），表格的「數量」欄以「權重 %」呈現，另加槓桿欄。
- 研究員：隱藏新增／編輯／刪除，頁首顯示 `READ-ONLY` 標籤。
- /admin/users 列操作用 Radix DropdownMenu（MANAGE ▾）：編輯名稱與角色、重設密碼、停用／啟用。自己那列不能重設密碼（後端會撤銷所有 session，包含目前的）、不能停用、不能改角色。

## 踩過的坑

## 給其他成員的請求

## 如何執行與測試
```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # admin / admin1234
cd apps/web && npm run dev -- -p 3100
cd apps/web && npm run lint && npm run build
```
