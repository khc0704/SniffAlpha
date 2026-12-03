# 訊號記分板 `/scoreboard`

擁有者：frontend-admin。契約：`docs/CONTRACTS.md` §3.9；視覺：`DESIGN.md` › Components › Scoreboard。

記分板回答一個問題：**已完成的單幣深度報告，方向判斷事後有沒有被價格驗證**。所有數字都由後端 `GET /api/scoreboard` 算好，前端只負責呈現與篩選，不自行重算命中率。

## 檔案配置

| 路徑 | 內容 |
|---|---|
| `src/app/(app)/scoreboard/page.tsx` | 路由與 `<Suspense>`（`useSearchParams` 需要） |
| `src/app/(app)/scoreboard/scoreboard-view.tsx` | 頁面組裝、URL 篩選狀態、空／錯誤／樣本不足狀態 |
| `src/components/scoreboard/types.ts` | `Scoreboard`、`ScoreSummary`、`Bucket`、`ScoreItem`、篩選型別、`MIN_SAMPLE = 5` |
| `src/components/scoreboard/use-scoreboard.ts` | `useScoreboard(filters)`：query key `["scoreboard", filters]`，每 60 秒重抓（現價會變），換篩選時保留上一筆資料避免閃爍 |
| `src/components/scoreboard/format.ts` | 命中率格式（0–1 → `75.0%`）、時間尺度標籤、到期時間 `maturityOf`、到期剩餘時間 |
| `src/components/scoreboard/summary-tiles.tsx` | 四個數據磚 |
| `src/components/scoreboard/bucket-tables.tsx` | 依信心度、依供應商兩張分組表 |
| `src/components/scoreboard/filter-bar.tsx` | 區間 7／30／90 天、交易對、供應商、是否含 mock |
| `src/components/scoreboard/score-table.tsx` | 明細：桌面為表格，手機為清單 |

## 資料流

1. 篩選狀態存在 URL（`?days=7&symbol=ETHUSDT&provider=gemini&mock=0`），可分享、可上一頁；預設值（30 天、全部、含 mock）不寫進 URL。
2. `useFilters()` 由 URL 解析篩選，`update()` 以 `router.replace` 寫回。連續快速操作時以 ref 合併「尚未反映到 URL 的最新篩選」，避免後一個操作蓋掉前一個。
3. `useScoreboard` 轉成 API 參數 `days`、`symbol`、`provider`、`include_mock`。交易對輸入 `eth` 會補成 `ETHUSDT`，按 Enter 或離開欄位時套用。

## 畫面

- **頁首**：`SCOREBOARD` ＋ 固定說明「命中只看方向與事後漲跌，不代表報酬或策略績效；樣本少時不具統計意義。」右側為後端 `as_of`。
- **數據磚**：
  - `HIT RATE 已到期命中率` = `summary.hit_rate`，下方 `hits / matured`。
  - `PROVISIONAL 暫時命中率`（label 用 `accent-yellow`）= `summary.provisional_hit_rate`。下方分母取 items 中「方向性且 `hit` 非 null」的筆數，與後端計算一致（缺價格的報告不計分）。
  - `DIRECTIONAL` 方向性報告數（附總數與中性數）、`MATURED` 已到期數（附到期門檻 24H／7D／30D）。
  - 分母小於 5 時：數字降為 `ink-muted`，旁邊 caption「樣本不足（n<5）」。
- **樣本不足提示**：有方向性報告但已到期少於 5 筆時，數據磚下方顯示 `[LOW SAMPLE]` 一行說明。
- **分組表**：方向性、已到期、命中、命中率；已到期少於 5 筆的命中率降為 `ink-muted` 並加 `*`，表下附註說明。手機隱藏「方向性」欄。
- **明細**：
  - 桌面：交易對（`ticker-chip`，連到報告；下方報告編號與時間）、`[MOCK]`、方向徽章、信心度徽章、時間尺度、報告時價格、現價／定格價、報告後漲跌（`Change`：▲▼＋market 色）、狀態、命中（✓ `market-up`、✕ `market-down`、— `ink-faint`）。整列可點開報告（點到連結或按鈕時不觸發）。
  - 手機（< 768px）：改成清單，每筆兩行：交易對、`[MOCK]`、方向、信心度、命中；報告後漲跌、定格價（若已定格）與狀態。整筆是一個連到報告的連結。
  - 剩餘時間以後端 `as_of` 為「現在」，與後端判斷 `matured` 的時間一致。

## v1 到期定格（契約 v0.11）

`ScoreItem` 多了 `maturity_at`、`price_at_maturity`、`frozen`。後端在報告到期後抓「包含到期時間那根 1h K 線」的收盤價寫入報告，之後 `ret_since_pct` 與 `hit` 都以這個定格價計算，不再隨現價浮動。前端不重算，只依三個欄位決定狀態欄：

| 狀態 | 條件 | 桌面 | 手機 |
|---|---|---|---|
| 未到期 | `matured = false` | `PROVISIONAL`（`accent-yellow`）＋剩餘時間，下一行「到期 {maturity_at} TPE」 | `PROVISIONAL`＋「到期 MM-DD HH:mm」 |
| 已定格 | `matured` 且 `frozen` | `MATURED [FROZEN]`（`[FROZEN]` 用 `primary`）；價格欄主值為「定格價 price_at_maturity」，下方小字現價供參考 | `[FROZEN]`，漲跌旁加「定格價 …」 |
| 待定格 | `matured` 且未 `frozen` | `MATURED [PENDING]`（`accent-yellow`、虛線底線）；`[PENDING]` 是按鈕形式的 Radix Tooltip 觸發點，滑鼠移入或鍵盤聚焦顯示「到期 K 線尚未收盤或抓取失敗，暫用現價」，並以 `aria-describedby` 讀出；價格欄仍是現價 | `[PENDING]`（整筆是連結，不能再放按鈕，說明放在 `title` 與 sr-only 文字） |

- 兩種已到期狀態的下一行都顯示到期時間（TPE）。只要明細中有已到期項目，表格下方就顯示一行圖例說明 `[FROZEN]` 與 `[PENDING]`，觸控裝置看不到 tooltip 時靠它說明。
- 價格欄的 `aria-label`：已定格時讀「定格價 … USDT，現價 … USDT」，否則讀「現價 … USDT」。
- 相容舊後端：`maturity_at` 缺少時以 `created_at + horizon_hours` 推算；`frozen` 缺少視為未定格，所以後端尚未更新時畫面與 v0 相同，只多了到期時間。

## 連結的決策數（契約 v0.13）

`ScoreItem.decision_count` 是連結到該報告的決策數（所有使用者）。大於 0 時：

- 桌面：交易對那一行在 `[MOCK]` 後面加 `DECISIONS n`（`badge badge-tag`，hover 轉 `primary`），是連到 `/decisions?report={report_id}` 的 `Link`（篩選由 frontend-core 在決策頁實作）。整列的點擊處理本來就略過 `a`、`button`，連結再加 `stopPropagation`，點標籤只會進決策頁，不會開報告。`aria-label`「查看連結報告 #id 的 n 筆決策」。
- 手機：卡片整筆是連到報告的連結，不能再巢狀連結，所以在卡片第三行顯示純文字 `DECISIONS n`（`t-data-sm`、`ink-muted`），卡片的 `aria-label` 也補上「，n 筆決策」。
- 等於 0 或欄位缺少（舊後端）時不顯示。

## 狀態

| 狀態 | 呈現 |
|---|---|
| 載入 | 數據磚、分組表、明細都是骨架 |
| 錯誤（沒有任何資料） | 明細面板內 `ErrorState`；404 時說明後端端點尚未提供 |
| 錯誤（已有舊資料） | 保留舊資料，明細下方小型錯誤列與重試 |
| 空 | 分組表與明細顯示 `// NO SIGNAL — …`；有篩選時引導「清除篩選」，沒有篩選時引導「到看板產生深度報告」 |
| 樣本不足 | 見上方數據磚與 `[LOW SAMPLE]` |

## 驗證

`npm run lint`、`npm run build`。決策數截圖：`.screenshots/scoreboard-decisions-{desktop,mobile}.png`（fixture 4 筆有決策）。v1 截圖：`.screenshots/scoreboard-v1-{desktop,mobile}.png`（明細面板，fixture 同時含未到期、已定格、待定格與缺價格）、`scoreboard-v1-*-full.png`（整頁）、`scoreboard-v1-desktop-tooltip.png`（`[PENDING]` 鍵盤聚焦時的 tooltip）、`scoreboard-v1-real-*.png`（真實後端）。v0 截圖在 `.screenshots/scoreboard-*.png`：`real`（真實後端）以及用 Playwright `page.route` 餵 fixture 的 `data`（樣本不足）、`big`（樣本足夠）、`empty`、`error`、`loading`，各有 desktop（1440×900）與 mobile（390×844）。fixture 只放在測試腳本旁，不進 repo。
