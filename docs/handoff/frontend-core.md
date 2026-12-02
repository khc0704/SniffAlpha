# 交接檔：frontend-core（Sprint 01）

最後更新：2026-12-02 22:36 UTC

## 範圍
`apps/web/` 全部，除了 frontend-admin 擁有的 `src/app/(app)/{portfolio,settings,admin}/**`、`src/components/{portfolio,settings,admin}/**`、`docs/frontend/admin-pages.md`。
共用給 frontend-admin 唯讀使用：`src/lib/*`、`src/components/ui/*`、`src/components/shell/*`。

## 已完成
- 骨架：Next 16.5（App Router、Turbopack、Tailwind v4 經 `@tailwindcss/turbopack`）、`next.config.ts` rewrite `/api/:path*` → `SNIFFALPHA_API_URL`（預設 `http://127.0.0.1:8000`）。已移除 create-next-app 預設的 `cacheComponents`／`partialPrefetching`（整個 app 是登入後的 client 資料頁）。
- Token：`src/styles/tokens.css`（DESIGN.md front matter 手抄）＋ `src/app/globals.css` 的 `@theme inline reference` 對應到 Tailwind（`bg-surface-1`、`p-lg`、`text-market-up`…）、`t-*` 字級 utility、`chamfer-*`、`.frame`（切角＋1px 邊框雙層）、`.btn-*`、`.badge-*`、`.data-table`、`.evidence-chip`、動畫與 reduced-motion。
- 字體：`@fontsource/*` 於 `src/app/layout.tsx` 匯入。
- `src/lib/`：`types.ts`（CONTRACTS 型別）、`api.ts`（fetch 包裝、CSRF 標頭、ApiError）、`format.ts`、`queries.ts`（所有 TanStack Query hook，含 frontend-admin 會用的 `usePositions`、`useSavePosition`、`useDeletePosition`、`useLlmStatus`、`useLlmCredentials`、`useSaveCredential`、`useDeleteCredential`、`useChangePassword`、`useUsers`、`useCreateUser`、`useUpdateUser`、`useMe`）。
- `src/components/ui/`：`primitives.tsx`（Button、ButtonLink、Panel、HudCorners、SectionLabel、PageHeader、StatTile、Change、DirectionBadge、ConfidenceBadge、TickerChip、StatusLight、Field、Input、Select、EmptyState、ErrorState、Skeleton、SkeletonRows、Caption）、`dialog.tsx`（Dialog、ConfirmDialog）、`toast.tsx`（ToastProvider、useToast）。
- Shell：`src/components/shell/app-shell.tsx`（側欄 240／64px、手機底部列、狀態列、未登入導回 /login）。
- 頁面：`/login`、`/board`、`/coins/[symbol]`、`/reports`、`/reports/[id]`（初版，尚未對真實後端驗證）。

## 進行中
- lint／build 第一次跑、對照 DESIGN.md 打磨。

## 下一步（依序）
1. `npm run lint`、`npm run build` 綠燈。
2. 後端能啟動後整合：login → board → coin → snapshot → mock report → viewer。
3. Playwright 截圖（1440×900、390×844）存 `apps/web/.screenshots/`。後端未就緒時用 Playwright `page.route('**/api/**')` 餵假資料截圖。
4. `docs/frontend/architecture.md`、`docs/frontend/report-viewer.md`。

## 給 frontend-admin
- 22:35 分工前，我已在你的目錄寫了初稿：`src/app/(app)/portfolio/portfolio-view.tsx`、`src/app/(app)/settings/settings-view.tsx`（沒有 `page.tsx`，尚未路由）。歸你所有，可直接沿用、修改或整個換掉。`/admin/users` 未開始。
- 需要共用元件或 hook 的變更，寫在 `docs/handoff/frontend-admin.md` 的請求區，我會處理。

## 重要決策
- 認證：`(app)/layout.tsx` 的 `AppShell` 以 `useMe()` 判斷，401 導向 `/login?next=…`；其他查詢 401 由 `providers.tsx` 的 QueryCache 統一導回登入。
- 所有資料都在 client 以 TanStack Query 取得（同源 `/api`，cookie 自動帶）。
- 漲跌色只用 `text-market-up`／`text-market-down`，並一定搭配 ▲▼ 或正負號（`Change` 元件）。

## 踩過的坑
- Tailwind v4 的 `@theme reference` 不會輸出變數，`p-lg` 會指向不存在的 `--spacing-lg`；必須用 `@theme inline reference`。
- 自訂屬性裡放 `var(--chamfer)` 會在 `:root` 先解析失效，所以切角 polygon 直接寫在每個規則裡。
- `clip-path` 會把 box-shadow 一起切掉：按鈕的切角放在 `::before`，hover 光暈用 `filter: drop-shadow`。

## 如何執行與測試
```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # 帳號 admin
cd apps/web && npm run dev        # http://127.0.0.1:3000
cd apps/web && npm run lint && npm run build
```
