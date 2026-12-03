# 交接檔：frontend-core（Sprint 01 → 01.13）

最後更新：2026-12-03 00:24 UTC（Sprint 01.13 完成，已回報主管；00:40 後主管最終驗收）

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

## Sprint 01.13（截止 00:40 UTC，CONTRACTS v0.13）
### 已完成（00:24）
- 型別：`RadarEvent.first_seen_at?`、`ReportOutcome`、`Decision.report_outcome?`；`DecisionFilters.reportId` → `report_id` 查詢參數。
- 雷達列：`首次 HH:MM TPE`，超過 1 小時加 `持續 Nh`；平台幣事件是一般幣種列（可點）。
- 決策：列表「結果」欄 ✓／✕／—（`HitMark`）；抽屜 `RESULT 報告結果`（方向、命中、`Change`、`[FROZEN]`／`PROVISIONAL`／`[PENDING]`，`OutcomeState`）；`/decisions?report={id}` 篩選＋`REPORT #id ×` chip。
- e2e：`SA_ONLY=outcome`（`page.route` 在真實 `/api/decisions` 回應上補 `report_outcome` 並依 `report_id` 過濾；`16-decisions-outcome-stub-*`、`16-decision-drawer-outcome-stub-*`、`16-decisions-report-filter-stub-*`）；雷達 stub 加 `first_seen_at`、Binance 市場＋BNB 平台幣事件。
- 後端尚未提供 `report_outcome`／`first_seen_at` 時畫面照常（欄位選填）。
- `decisions.md`、`radar.md` 已更新。

## Sprint 01.11（截止 00:30 UTC）
圖表元件（`components/charts/*`）已從 frontend-admin 收回，背景見 `docs/handoff/frontend-admin.md`。
### 已完成（00:00）
- #26：K 線時間餵給圖表前加 8 小時（台北），刻度、十字游標、讀數、表格一致；說明改「時間為台北時間（TPE）」。
- #27：`roundsToZero`；`fmtSignedPct`／`fmtPct`／`fmtNum` 顯示為 0 時不帶正負號；`trendOf(v, digits)`；`Change` 依顯示位數判斷，持平為 ◆＋ink-muted；資金費率兩處改用同一規則（`TREND_TEXT_COLOR` 匯出在 primitives）。
- #28：TABLE 鈕移到 `ChartPanel` 的 Panel `actions`（週期按鈕同列），`view`／`tableId` 由 `ChartPanel` 持有；移除模組變數 `lastView`。
- `exchange_hack`：雷達面板本來就以 severity 與 `symbol=null` 分支，MARKET 列正確；HIGH stub 加入 `exchange_hack:bybit`。
- e2e：`SA_ONLY=chart`（`15-coin-chart-*`、`15-coin-chart-table-*`，檢查 aria-pressed／aria-controls）；雷達 stub 重拍。
- 23:57 發現 :3100 dev server 已停止，已重新啟動（log 在 scratchpad `dev.log`）。主管的 `next start` 在 :3000。
### 注意
- 23:56 起 `tsc` 會在 frontend-admin 的 `components/scoreboard/score-table.tsx` 報錯（他們正在改 `remainingHours` 簽名），`npm run build` 要等他們改完才會綠；不是本 slot 的檔案。

## Sprint 01.10（截止 00:25 UTC）
### 已完成（23:47）
- #23 雷達證據標籤觸控：標籤改成 `<button>`，點按在列內展開數值框（再按收合），`stopPropagation` 不觸發整列跳轉；桌面 hover tooltip 不變。e2e 手機 context 開 `hasTouch` 用 `tap()` 驗證，截圖 `13-board-radar-chip-tap-stub-*`。
- 檢查橫幅支援 `wording`（CONTRACTS v0.10）：標籤「用詞」；未知 kind 顯示「其他（kind）」；kind／token／message 轉字串純文字渲染；只有用詞警告時底部說明改為用詞提示。`SA_ONLY=warnings` 截圖 `07-report-warnings-stub-*`、`07-report-wording-stub-*`。
- `radar.md`、`report-viewer.md` 已更新；lint、build 綠燈。
### 下一步
- 無。等主管最終驗收。

## Sprint 01.9：事件雷達 v0（截止 00:20 UTC）
契約 CONTRACTS v0.8 §3.11；視覺 DESIGN.md「Radar」；任務單 `docs/sprints/sprint-01.md` 末段。設計與狀態表見 `docs/frontend/radar.md`。
### 已完成（23:32）
- 型別 `Radar`／`RadarEvent`／`RadarEvidence`／`RadarSeverity`；hook `useRadar(symbols?)`（60 秒輪詢）；觀察清單增刪後讓雷達失效。
- `src/components/radar/radar-panel.tsx`：`RadarPanel`。看板放在數據磚與觀察清單之間；單幣頁放在數據磚下方（無事件時隱藏）。
- e2e：`SA_ONLY=radar`，含 ALL CLEAR／HIGH stub、tooltip、點列進單幣頁、單幣頁 stub；完整流程最後也會跑。桌面＋手機截圖 `13-*`、`14-*`。
- 主管已在 `next.config.ts` 加 `allowedDevOrigins`（不要移除）。
- CONTRACTS v0.9（23:33）：方向提示改為「風險方向：偏多／偏空／中性」；標題純文字（含「（待確認）」「盤中」）；只依 severity 分樣式。stub 與截圖已重拍。
- 輪詢失敗但已有上次結果時保留資料並在標題列加 `[STALE]`。
- 23:38 後端 `/api/radar` 上線，實測：觀察清單 5 檔掃描、1 筆 MED `hack_news:ETHUSDT`（標題含「（待確認）」）；`?symbols=BTCUSDT,XYZQUSDT` → `errors` 有 XYZQUSDT。`SA_ONLY=radar` 通過且無瀏覽器錯誤，新增真實事件點進單幣頁的截圖 `14-coin-radar-live-*`。
- lint、build 綠燈（23:38）。
### 下一步
1. 等主管審查回饋。
### 觀察（給研究員）
- 真實 `hack_news` 抓到回顧舊事件的文章（「…after the $1.5B Bybit hack」），是關鍵字誤報；目前以 MED＋待確認呈現。

## Sprint 01.7：決策紀錄 v0（截止 00:15 UTC）
契約 CONTRACTS v0.5 §3.10；視覺 DESIGN.md「Decision Log」；任務單 `docs/sprints/sprint-01.md` 末段。設計與資料流見 `docs/frontend/decisions.md`。
### 已完成（23:09）
- `src/lib/types.ts`：`Decision`、`DecisionInput`、`DecisionPatch`、`DecisionAction`、`DecisionStatus`。
- `src/lib/queries.ts`：`useDecisions`、`useDecision`、`useCreateDecision`、`useUpdateDecision`、`qk.decisions`／`qk.decision`、`DecisionFilters`。
- `src/components/decisions/`：`decision-meta.tsx`（徽章、REVIEW DUE、權限）、`log-decision.tsx`（LogDecisionButton／Dialog）、`decision-drawer.tsx`（右側抽屜＋PATCH 表單）。
- `/decisions` 頁（`src/app/(app)/decisions/`）：篩選 symbol／status／mine（URL query）、`?id=` 開抽屜、桌面時間軸表格、手機卡片。
- 入口：報告頁回饋列右側 primary 按鈕；單幣頁按鈕列 secondary（預帶最新已完成深度報告）；決策頁右上角。researcher 不顯示按鈕。
- 導覽：`決策 DECISIONS`（`IconDecisions`）放在記分板與持倉之間；手機底部列改為前 4 項＋「更多 MORE」sheet（`IconMore`），決策寫在 `docs/frontend/architecture.md`。
- `Dialog` 新增選填 `size`（md／lg），既有呼叫不受影響。`globals.css` 新增 `textarea.input`、`drawer-in`、`sheet-in`（reduced motion 關閉）。
- 後端 `/api/decisions` 已上線，實測：建立（報告頁、單幣頁）、unknown_symbol 422 對應到欄位錯誤、列表批次價格、PATCH closed＋事後備註，全部 OK。
- lint、build 綠燈（23:08）。e2e 決策流程通過（`SA_ONLY=decisions`）。
- 23:12 最終 e2e（`SA_ONLY=decisions`）通過：報告頁建立、單幣頁建立、unknown_symbol、列表、抽屜、PATCH closed、researcher stub（`/decisions?id=N` 直接開抽屜）、手機對話框／列表／抽屜／MORE sheet。
### 下一步
1. 等主管審查回饋。
2. 可選：抽屜開啟時焦點落在關閉鈕（Radix 預設），若主管覺得光暈搶眼可改 `onOpenAutoFocus` 聚焦標題。
### 踩過的坑（01.7）
- 抽屜用 `w-full sm:w-[min(560px,100vw)]` 在 1440 寬仍是全寬，改成 `w-full max-w-[560px]`。
- e2e 曾有一次 researcher stub 截圖時抽屜已關（點列開抽屜後 URL 回到無 `id`），手動重跑 5 次無法重現；腳本改成直接開 `/decisions?id=N`。

## 給 frontend-admin
- 顯示 ▲▼ 請用 `TrendGlyph`（`@/components/ui/primitives`），例如 portfolio 的 NET 磚目前直接寫字元，會偏大。
- 表頭有中文時用 `<th><Zh>…</Zh></th>`，讓字距只作用在拉丁字。
- 22:35 分工前，我已在你的目錄寫了初稿：`src/app/(app)/portfolio/portfolio-view.tsx`、`src/app/(app)/settings/settings-view.tsx`（沒有 `page.tsx`，尚未路由）。歸你所有，可直接沿用、修改或整個換掉。`/admin/users` 未開始。
- 需要共用元件或 hook 的變更，寫在 `docs/handoff/frontend-admin.md` 的請求區，我會處理。

## 重要決策
- 手機導覽用「更多」sheet 而非合併分頁（每頁都到得了，admin 手機可進使用者）。
- 新增決策的「動作」不預設，避免被報告方向帶著走；REVIEW DUE 以台北日期 `review_at <= 今天` 判斷，只在 client 計算。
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
cd apps/web && SA_ONLY=decisions NODE_PATH=/opt/node-tools/node_modules WEB_URL=http://127.0.0.1:3100 node scripts/e2e-screenshots.cjs   # 只跑決策流程
```
注意：決策不可刪除，每次桌面流程會新增兩筆（標籤 `e2e`、`spot`）。
截圖輸出在 `apps/web/.screenshots/`（gitignore）。
