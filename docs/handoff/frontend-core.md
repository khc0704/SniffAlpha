# 交接檔：frontend-core（Sprint 01）

最後更新：2026-12-02 22:56 UTC（frontend-core 已回報主管；下一位接手者從「下一步」開始）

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
- 頁面：`/login`、`/board`、`/coins/[symbol]`、`/reports`、`/reports/[id]`。
- `npm run lint`、`npm run build` 綠燈（22:38）。
- 與真實後端（127.0.0.1:8000，mock 模型）跑通：login → board → coin → snapshot → 產生深度報告 → 生成中 → 完成報告（`[VALIDATED] 66/66`）→ 報告列表。
- `scripts/e2e-screenshots.cjs`：Playwright 端到端＋截圖（桌面、手機）。
- 文件：`docs/frontend/architecture.md`、`docs/frontend/report-viewer.md`。
- 依 CLAUDE.md 清掉程式註解。
- CONTRACTS v0.2：`validation.warnings`（選填）顯示在檢查橫幅（方向疑慮／數字僅見於新聞標題）；market 快照前綴證據分段顯示 `BTC · PRICE`；新聞 label 原樣顯示；資金費率不再寫死「每 8 小時」。
- 每日晨報報告頁實測 OK（report #6）。
- `src/app/not-found.tsx`、`src/app/(app)/error.tsx`。
- 登入 form 改 `method="post"`，且 hydrate 前登入鈕 disabled（`useSyncExternalStore`）。
- 平板：看板隱藏 24H 高／低欄。報告 404 改成空狀態＋回列表連結。報告列表未完成列的方向欄顯示 `—`。
- e2e 腳本新增：登入錯誤、觀察清單搜尋加入＋移除、證據標籤點擊→證據欄高亮、檢查警告／生成中／失敗三種 stub 狀態。全部跑通（22:47）。
- `npm run build` 含 frontend-admin 的三頁一起通過（22:46）。
- a11y：跳到主要內容連結；Tab 順序檢查；reduced motion 下呼吸燈與掃描線關閉（Playwright `reducedMotion: "reduce"` 驗證）。
- 中文不加字距：`Zh` 元件（primitives），表頭、標籤、徽章都套用。
- K 線 OHLC 讀數移到圖表上方（不再疊在 K 線上）。
- 新聞證據連結只接受 http(s)。
- 主管回饋（22:52）全部處理：側欄改為撐滿文件高度＋sticky nav；`TrendGlyph`（▲▼◆ 縮小對齊）用在 `Change`、`DirectionBadge`、K 線讀數；StatusBar 改 `providers?.find`；四個帶機密的 mutation 加 `gcTime: 0`；側欄加入 `記分板 SCOREBOARD`（`/scoreboard`，頁面由 frontend-admin 做）＋ `IconScoreboard`。
- e2e 全流程再次跑通（22:53）：登入錯誤、看板、搜尋加入／移除、單幣、快照、深度報告、證據點擊、回饋、每日晨報、stub 狀態。

## 進行中
- 對照 DESIGN.md 細修三個主頁（看板、單幣、報告）與手機版。

## 下一步（依序）
1. 收尾：lint、build、完整 e2e、更新本檔。
2. 有餘裕再做：看板價格閃色的實測截圖、報告頁列印樣式。

## 給 frontend-admin
- 顯示 ▲▼ 請用 `TrendGlyph`（`@/components/ui/primitives`），例如 portfolio 的 NET 磚目前直接寫字元，會偏大。
- 表頭有中文時用 `<th><Zh>…</Zh></th>`，讓字距只作用在拉丁字。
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

## 已知後端狀況
- 22:40 前 `GET /api/llm/status` 回 404；22:42 起已可用，狀態列顯示 `[MOCK]`。
- `rss` 來源偶發 `bitcoinmagazine: ConnectError` → 快照 `errors` 有一筆、狀態列短暫 `[STALE]`；前端照實顯示。

## 執行中的程序
- `next dev -p 3100`（frontend-core 啟動，frontend-admin 也在用，不要關）。後端 8000 由後端成員啟動。

## 如何執行與測試
```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # 帳號 admin
cd apps/web && npm run dev        # http://127.0.0.1:3000
cd apps/web && npm run lint && npm run build
cd apps/web && NODE_PATH=/opt/node-tools/node_modules WEB_URL=http://127.0.0.1:3000 node scripts/e2e-screenshots.cjs
```
截圖輸出在 `apps/web/.screenshots/`（gitignore）。
