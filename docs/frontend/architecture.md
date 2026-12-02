# 前端架構（apps/web）

## 技術堆疊
- Next.js 16.5（App Router、Turbopack）、React 19、TypeScript strict、`@/*` → `src/*`。
- Tailwind v4，經 `@tailwindcss/turbopack` loader（`next.config.ts` 的 `turbopack.rules`）。沒有 `postcss.config`。
- TanStack Query 5（資料）、lightweight-charts 5（K 線）、Radix（Dialog、Tooltip）、react-markdown＋remark-gfm、clsx。
- 字體：`@fontsource/*`，在 `src/app/layout.tsx` 匯入，不用 `next/font/google`。`--font-mono` 與 `--font-display` 的 fallback 加了 Noto Sans TC，讓等寬或 Orbitron 文字中夾雜的中文有字形可用。
- 未啟用 `cacheComponents`／`partialPrefetching`：所有頁面都在登入後由 client 取資料，沒有可預先渲染的內容。

## 目錄
```
src/
  app/
    layout.tsx               根版面：字體、Providers、掃描線
    page.tsx                 redirect → /board
    login/                   登入頁（唯一允許 glitch 的地方；form 用 method="post"，未 hydrate 時送出也不會把密碼放進 URL）
    not-found.tsx            404
    (app)/error.tsx          執行期錯誤邊界（ErrorState＋retry）
    (app)/layout.tsx         AppShell：驗證登入＋側欄＋狀態列
    (app)/board/             看板
    (app)/coins/[symbol]/    單幣頁
    (app)/reports/           報告列表、[id] 報告閱讀
    (app)/decisions/         決策紀錄（見 decisions.md）
    (app)/{portfolio,settings,admin}/   frontend-admin 擁有
  components/
    providers.tsx            QueryClient、Tooltip、Toast
    shell/                   AppShell、圖示
    ui/                      設計系統元件（primitives、dialog、toast）
    board/ charts/ evidence/ report/ decisions/ radar/
  lib/
    types.ts                 CONTRACTS.md 的 TypeScript 型別
    api.ts                   fetch 包裝
    queries.ts               所有 query／mutation hook 與 query key
    format.ts                數字、百分比、時間格式
  styles/tokens.css          DESIGN.md token 的 CSS 變數
scripts/e2e-screenshots.cjs  Playwright 端到端流程與截圖
```
每個 `page.tsx` 是 server component，只負責 metadata 與讀 `params`，畫面在同目錄的 `*-view.tsx`（client component）。

## 設計 token 流向
1. `DESIGN.md` front matter → 手抄到 `src/styles/tokens.css` 的 `:root` 變數（`--color-*`、`--type-*`、`--space-*`、`--radius-*`、`--chamfer-*`、glow、motion）。
2. `src/app/globals.css` 用 `@theme inline reference` 把變數接到 Tailwind：`bg-surface-1`、`text-market-up`、`p-lg`、`rounded-xs`、`font-mono`。`inline reference` 讓 utility 直接指向 tokens.css 的變數，Tailwind 不會再輸出一份。
3. 字級用 `@utility t-*`（`t-label`、`t-data`、`t-data-xl`…），`t-data*` 自帶 `tabular-nums`。
4. 形狀與元件 class 在 `@layer components`：`.frame`（切角＋1px 邊框）、`.btn-*`、`.badge-*`、`.data-table`、`.evidence-chip`、`.ticker-chip`、`.nav-item`、`.input`、動畫。
5. 圖表顏色在執行期從 CSS 變數讀取（`getComputedStyle`），不寫死。
6. 「紅漲綠跌」只要在 `<html>` 設 `data-market-colors="red-up"`，tokens.css 會交換兩個市場色變數。

### 切角與邊框
`clip-path` 會切掉 border 與 box-shadow，所以：
- 面板：`.frame.chamfer-md` 外層底色是邊框色、`padding: 1px`，內層 `.frame-inner` 是面板底色並套同樣的切角。`frame-raised` 換成 surface-2＋hairline-strong。邊框色可用 `[--frame-border:…]` 覆寫。
- 按鈕：切角畫在 `::before`，`btn-secondary`／`btn-danger` 用 evenodd 多邊形畫 1px 切角框；hover 光暈用 `filter: drop-shadow` 加在按鈕本身。
- 切角 polygon 直接寫在每條規則裡，因為放進自訂屬性時 `var(--chamfer)` 會在 `:root` 就被解析成無效值。

## 資料流
- 所有請求走同源 `/api/*`，`next.config.ts` rewrite 到 `SNIFFALPHA_API_URL`（預設 `http://127.0.0.1:8000`），所以 httpOnly cookie `sa_session` 會自動帶上。
- `lib/api.ts`：非安全方法自動加 `X-Requested-With: sniffalpha`；錯誤統一成 `ApiError { status, code, detail }`；網路錯誤是 `status 0, code network_error`。
- `lib/queries.ts`：每個端點一個 hook，query key 集中在 `qk`。輪詢：
  - 看板 `useBoard` 每 10 秒；市場總覽 60 秒；資料來源 30 秒；K 線 30 秒。
  - 報告 `useReport` 在 `queued`／`running` 時每 1.5 秒，完成後停止；報告列表有未完成項目時每 3 秒。
- 會帶機密的 mutation（`useSaveCredential`、`useChangePassword`、`useCreateUser`、`useUpdateUser`）設 `gcTime: 0`，送出的值不留在 MutationCache。
- Mutation 成功後以 `invalidateQueries` 更新相關查詢（例如加入觀察清單會刷新 watchlist 與 board）。

## 認證
- `(app)/layout.tsx` → `AppShell` 呼叫 `useMe()`：載入中顯示 `AUTHENTICATING…`；401 導向 `/login?next=<原路徑>`；其他錯誤（後端沒開）顯示錯誤狀態與重試。
- `providers.tsx` 的 QueryCache／MutationCache：任何非 `auth` 查詢或 mutation 收到 401，整頁導回 `/login`（session 過期）。
- 登入成功清空 query cache、寫入 `me`，再導到 `next`（只接受站內路徑）。登出呼叫 API 後清 cache 並回 `/login`。
- 角色只影響畫面（例如 USERS 導覽只給 admin）；權限由後端決定。

## App Shell
- 鍵盤：第一個 Tab 停在「跳到主要內容」連結（`#main`）。
- 頂部 2px 品牌漸層線（fixed）。
- 側欄：≥1280px 240px 完整版；768–1279px 64px 圖示列；<768px 改為底部列（`--size-bottom-nav` 56px）。項目順序依 DESIGN.md：看板、報告、記分板、決策、持倉、設定、（admin）使用者。
- 手機底部列：前 4 個項目（看板、報告、記分板、決策）＋第 5 格「更多 MORE」。「更多」打開底部 sheet（Radix Dialog，Level 3 `surface-3`，貼在底部列上方），列出其餘項目：持倉、設定、admin 另有使用者。
  - 選這個方案而不是合併兩個分頁：導覽項目已有 6–7 個，合併任兩頁都會讓其中一頁在手機上找不到入口；sheet 讓每一頁都能到達，admin 在手機上也能進「使用者」。
  - 目前頁面在 sheet 裡時，「更多」分頁顯示選中狀態；換頁時 sheet 自動關閉。sheet 開啟時其餘畫面 inert，點外面或 Esc 關閉。
  - 底部固定 4＋1 格，之後新增頁面只會進 sheet，不改變前 4 格。
- 側欄結構：外層 `absolute inset-y-0` 欄位撐滿整個文件高度（長頁面與整頁截圖時底色不會斷），內層 `<nav>` 為 `sticky` 且高度 `100dvh`。
- 狀態列 32px：資料健康燈（全部來源 ok → `[LIVE]`；有 error 或沒有任何 ok → `[STALE]`；全部 error 或查詢失敗 → `[ERROR]`；`unknown` 表示來源尚未被呼叫，不算錯誤）、UTC 與台北時鐘（掛載後才開始走，避免 hydration 不一致）、`/api/llm/status` 的預設供應商（mock 顯示 `[MOCK]`）、使用者與登出。
- 背景：`body.bg-grid` 40px 網格；`.scanlines` 全頁掃描線，reduced motion 時隱藏。

## 共用元件（frontend-admin 唯讀使用）
`components/ui/primitives.tsx`：`Zh`（把字串中的中日韓字元包成 `.zh`，讓 label／badge／表頭的字距只作用在拉丁字；`SectionLabel`、`StatTile`、`Field`、`DirectionBadge` 已內建，表頭請用 `<th><Zh>交易對 SYMBOL</Zh></th>`）、`TrendGlyph`（▲▼◆ 統一縮到 0.72em、用 body 字體並微調基線；JetBrains Mono 沒有這些字形，直接寫字元會以全形大小 fallback。`Change`、`DirectionBadge`、K 線讀數已使用，其他頁面顯示漲跌符號請用它）、`Button`（primary／secondary／ghost／danger，`loading` 顯示 `PROCESSING…`＋旋轉方塊，`aria-pressed` 會變成實心）、`ButtonLink`、`Panel`（`title` 字串會自動加 `//`、`raised`、`chamfer`、`hud`）、`HudCorners`、`SectionLabel`、`PageHeader`、`StatTile`、`Change`（▲▼＋正負號＋漲跌色）、`DirectionBadge`、`ConfidenceBadge`、`TickerChip`、`StatusLight`、`Field`、`Input`、`Select`、`EmptyState`（`// NO SIGNAL — …`）、`ErrorState`（`[ERROR]`＋重試＋可展開技術細節）、`Skeleton`、`SkeletonRows`、`Caption`。
`components/ui/dialog.tsx`：`Dialog`（`size` md 480px／lg 600px）、`ConfirmDialog`（危險動作確認）。`components/ui/toast.tsx`：`useToast().push({kind,title,body})`，錯誤不自動消失。

## 頁面
- `/board`：數據磚（恐懼貪婪、BTC 市占、總市值＋24h、穩定幣）＋觀察清單表格（FlashCell 在數值變動時閃底色 600ms；手機只留交易對、價格、24h）＋搜尋加入（combobox，↑↓ Enter Esc）＋每列 REPORT／移除＋「產生每日晨報」。
- `/coins/[symbol]`：數據磚（在觀察清單時用看板資料，否則由 1h K 線推算 24h 數據）、K 線＋成交量（15m／1h／4h／1d；桌面 420px、手機 240px；十字游標時頂部顯示 OHLC）、建立資料快照（依 group 分面板）、產生深度報告、此幣近期報告。
- `/reports`：列表，類型與交易對篩選寫在 URL query。
- `/reports/[id]`：見 `report-viewer.md`。
- `/decisions`：決策紀錄，見 `decisions.md`。
- 事件雷達：看板數據磚與觀察清單之間、單幣頁數據磚下方，見 `radar.md`。報告頁回饋列與單幣頁按鈕列也有「記錄決策」入口。

**K 線表格檢視（圖表的無障礙替代）**：`TABLE 表格` 切換鈕在 `coin-view.tsx` 的 `ChartPanel` Panel `actions`，與週期按鈕同一列（`aria-pressed`；表格顯示時 `aria-controls` 指向表格 id）。`view` 與表格 id 由 `ChartPanel` 持有並傳給 `KlineChart`／`KlineTable`，`ChartPanel` 在切換週期時不會重新掛載，所以不需要模組變數記住選擇（換幣種或重新整理後回到圖表）。切到表格時圖表容器只加 `hidden` 不卸載，lightweight-charts 實例與資料不重建，切回時由 `autoSize` 依新尺寸重畫；讀數列換成一行說明。`components/charts/kline-table.tsx` 的 `KlineTable` 取同一份 `useKlines` 資料，依時間新到舊取最近 `KLINE_TABLE_ROWS`（20）根，欄位為時間（`fmtDateTime` 台北時間）、開高低收（`fmtPrice`）、漲跌（收盤相對開盤，與十字游標讀數同一定義，因此顏色與 K 棒紅綠一致；用 `Change` 呈現 ▲▼、正負號與 `text-market-up`／`text-market-down`）、成交量（以幣計，`fmtCompactUsd` 去掉 `$`）。表格用 `.data-table`、`<caption class="sr-only">`、表頭 `<Zh>`；外層是 `relative overflow-x-auto` 並設 `tabIndex=0`、`role="region"`，手機上表格在容器內水平捲動而頁面不加寬，鍵盤使用者也能聚焦後用方向鍵捲動。

**K 線時區**：lightweight-charts 把 `UTCTimestamp` 一律當 UTC 顯示，不支援時區設定。為了讓時間軸刻度、十字游標時間、讀數列與表格都用台北時間，餵給圖表的時間先加 8 小時（`toChartTime`，台北無日光節約），十字游標回查原始 K 棒時再減回（`fromChartTime`）；`localization.timeFormatter` 輸出 `YYYY-MM-DD HH:MM`。這樣日界刻度落在台北午夜。圖表下方說明為「時間為台北時間（TPE）」。

**四捨五入後為 0 的漲跌**：`lib/format.ts` 的 `roundsToZero(v, digits)`；`fmtSignedPct`、`fmtPct`、`fmtNum` 在顯示值為 0 時不加正負號（不會出現 `−0.00%`）；`trendOf(v, digits)` 傳入位數時依顯示值判斷方向，顯示為 0 就是 `flat`。`Change` 用同一位數判斷，flat 顯示 `◆`（DESIGN 規定的持平符號，不是三角形）＋ ink-muted，不用漲跌色。看板與單幣頁的資金費率改用 `fmtSignedPct(v, 4)`＋`TREND_TEXT_COLOR[trendOf(v, 4)]`。

## 驗證
```bash
cd apps/web
npm run lint && npm run build
# 端到端：需要後端與前端都在跑
NODE_PATH=/opt/node-tools/node_modules WEB_URL=http://127.0.0.1:3000 node scripts/e2e-screenshots.cjs
```
腳本流程：登入 → 看板 → 單幣頁 → 建立快照 → 產生深度報告 → 等報告完成 → 報告頁（含 tooltip）→ 以 `page.route` 改寫回應截取「檢查警告」「生成中」「失敗」三種狀態（`07-*-stub`，只用於視覺審查）→ 報告列表 → 決策紀錄（從報告頁記錄一筆、從單幣頁記錄一筆、決策頁輸入不存在的交易對驗證 `unknown_symbol`、列表、抽屜、PATCH 成 CLOSED；手機截 MORE sheet），桌面 1440×900 與手機 390×844 各一輪，截圖存 `apps/web/.screenshots/`。環境變數：`SA_USER`、`SA_PASS`（預設 admin／admin1234）、`SA_SYMBOL`、`SA_REPORT_ID`（指定則不重新產生報告）、`SA_ONLY=radar`（只跑雷達流程：真實狀態＋ALL CLEAR／HIGH 兩種 stub＋點列進單幣頁＋單幣頁 stub）、`SA_ONLY=decisions`（只跑決策流程，報告取該交易對最新完成的深度報告）。決策不可刪除，每跑一次桌面流程會在資料庫多兩筆標 `e2e`／`spot` 的決策。
