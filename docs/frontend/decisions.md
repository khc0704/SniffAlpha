# 決策紀錄（Decision Log v0）

契約：CONTRACTS.md §3.10。視覺：DESIGN.md「Decision Log」。

## 檔案
| 檔案 | 內容 |
|---|---|
| `src/lib/types.ts` | `Decision`、`DecisionInput`、`DecisionPatch`、`DecisionAction`、`DecisionStatus` |
| `src/lib/queries.ts` | `useDecisions(filters)`、`useDecision(id)`、`useCreateDecision`、`useUpdateDecision`；key `qk.decisions(filters)`、`qk.decision(id)` |
| `src/components/decisions/decision-meta.tsx` | 動作／狀態標籤與徽章、`REVIEW DUE` 判斷、權限判斷、標籤解析 |
| `src/components/decisions/log-decision.tsx` | `LogDecisionButton`、`LogDecisionDialog`（新增表單） |
| `src/components/decisions/decision-drawer.tsx` | 右側抽屜：完整內容＋更新表單 |
| `src/app/(app)/decisions/` | 列表頁 |

## 列表頁 `/decisions`
- URL query 保存狀態：`symbol`、`status`（open／closed／invalidated）、`mine=1`、`report`（v0.13，送出 `report_id`）、`id`（開啟抽屜的決策）。可直接分享 `/decisions?id=12`。
- `/decisions?report={id}`：只列連結該報告的決策，頁面上方顯示 `FILTER [REPORT #id ×]`，`REPORT #id` 連到報告頁，`×` 清除這個篩選（其他篩選保留）。記分板（frontend-admin）會連到這個網址。
- 桌面是時間軸表格：第一欄有一條垂直線和狀態色方點（OPEN primary、CLOSED ink-muted、INVALIDATED danger，REVIEW DUE 時改成 accent-yellow）。論點欄用 `w-full max-w-0` 撐滿剩餘寬度並單行截斷。<1280px 隱藏建立者欄。
- 手機（<768px）改成卡片列表：交易對、動作、狀態一列，論點兩行截斷，時間／建立者／價格／漲跌一列。
- 表格上方顯示筆數、OPEN 數、REVIEW DUE 數（依目前篩選結果計算）。
- 「結果」欄（v0.13 `report_outcome.hit`）：`✓` market-up（命中）、`✕` market-down（未命中）、`—` ink-faint（未連結報告、報告不是深度報告、neutral 或缺價格）。手機卡片在第一行右側顯示「結果 ✓／✕／—」（只在有 `report_outcome` 時）。
- 列表每 30 秒重新整理（`price_now` 與 `ret_since_pct` 是讀取時計算的）。

## 動作與狀態
- 動作徽章：`open_long` ▲ LONG（market-up）、`open_short` ▼ SHORT（market-down），其餘 `badge-tag`：ADD、REDUCE、CLOSE、HOLD、STAND ASIDE。中文（開多、開空、加碼、減碼、平倉、續抱、觀望）出現在選單與抽屜。
- 狀態徽章：OPEN、CLOSED、INVALIDATED。
- `REVIEW DUE`：`status === "open"` 且 `review_at <= 今天（台北日期）`。檢討日當天就標示。今天的日期用 `useSyncExternalStore` 只在 client 計算，server render 時為 `null`（不顯示），避免 hydration 不一致。
- 決策後漲跌顯示的是標的價格變化（▲▼＋market 色），不是決策損益；做空決策遇到上漲一樣顯示 ▲。

## 新增決策
- `LogDecisionButton` 只對 admin／trader 渲染；researcher 看不到按鈕，決策頁右上角改顯示 `READ ONLY 唯讀`。
- 入口與預填：
  - 報告頁回饋列右側（`button-primary`）：帶入報告的 symbol 與 report（id、標題、方向）。每日晨報沒有 symbol，交易對欄位可自行輸入。
  - 單幣頁按鈕列（`button-secondary`，DEEP DIVE 仍是唯一的 primary）：帶入 symbol 與該幣最新一份已完成的深度報告（與「近期報告」共用同一個查詢）。
  - 決策頁右上角：不預填。
- 有連結報告時，表單頂部顯示 `REPORT #id`、方向徽章、標題（新分頁開啟），可按 `UNLINK` 取消連結。
- 欄位：動作（必選，不預設，避免被報告方向帶著走）、論點（必填，≤2000 字，顯示字數）、失效條件、檢討日（`<input type="date">`，最早今天）、標籤（逗號或空白分隔，去重，最多 8 個、每個 ≤24 字）。
- 前端先檢查必填與長度；後端錯誤對應：`unknown_symbol` → 交易對欄位錯誤；`unknown_report` → 表單錯誤，請使用者取消連結；403 → 角色無權限；其他顯示 `detail`。
- 成功後關閉對話框並 toast `已記錄決策 #id`；決策頁上新增後會直接打開該筆的抽屜。

## 抽屜與更新
- Radix Dialog 做成右側抽屜（`surface-2`＋`hairline-strong` 左框，寬 560px，手機全寬），進場動畫 `drawer-in`，reduced motion 時關閉。
- 先用列表資料立即顯示，同時 `useDecision(id)` 取最新資料。
- 內容順序：價格三格（決策時價格、現價、決策後漲跌）→ 論點 → 失效條件 → 連結報告 → 檢討日＋標籤 → 事後備註 → 建立／更新時間 → 更新表單。
- 連結報告下方的 `RESULT 報告結果`（`report_outcome` 不為 null 時）：報告方向徽章、命中 `✓／✕／—`、報告後漲跌（共用 `Change`）、狀態：`frozen` → `[FROZEN]`；未到期 → `PROVISIONAL`（accent-yellow）；已到期但未定格 → `[PENDING]`，與記分板同一套語意。
- 更新表單只給 admin 或建立者（researcher 即使是建立者也不顯示）；其他人看到 `READ ONLY` 說明。可改：狀態、檢討日、失效條件、事後備註。只送出有變動的欄位，沒有變動時 SAVE 停用。清空文字欄位會送 `null`。
- 儲存成功後更新 `qk.decision(id)` 並讓所有決策列表失效；表單以 `updated_at` 為 key 重新初始化。
- 不提供刪除（契約：日誌不可抹除）。
