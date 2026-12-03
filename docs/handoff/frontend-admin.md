# 交接檔：frontend-admin

最後更新：2026-12-03 00:23 UTC

## 目前任務：Sprint 01.13 記分板連結決策數（截止 00:40 UTC，00:23 已交付）
- 契約：`docs/CONTRACTS.md` v0.13 §3.9 `decision_count`（連結到該報告的決策數，所有使用者）。
- 擁有：同 Sprint 01.11（`src/components/scoreboard/**`、`src/app/(app)/scoreboard/**`、`docs/frontend/scoreboard.md`）。決策頁 `?report=` 篩選由 frontend-core 做。
- 已完成：
  - `types.ts`：`ScoreItem.decision_count: number`。
  - `score-table.tsx`：`DecisionsLink`（桌面，`badge badge-tag` 的 `Link` 到 `/decisions?report={id}`，`stopPropagation`，0 或缺欄位不顯示）；手機卡片第三行純文字 `DECISIONS n`，卡片 `aria-label` 補「，n 筆決策」。
  - 驗證：lint、build 通過；`scratchpad/fixtures/scoreboard-v13.json`（v1 fixture 加 `decision_count`，#40=2、#37=1、#34=3、#32=1）＋`scratchpad/sb-v13.js`：桌面點 `DECISIONS 1` 進到 `/decisions?report=37`（沒有開報告）；手機沒有巢狀連結、卡片仍連 `/reports/37`；1440／390 不溢出；無 console error。
  - 截圖：`.screenshots/scoreboard-decisions-{desktop,mobile}.png`。
- 下一步（若有人接手）：後端與決策頁篩選上線後，用真實資料確認數字與篩選結果一致。

## 前一任務：Sprint 01.11 記分板 v1 定格價格（截止 00:30 UTC，00:03 已交付，主管已提交）
- 契約：`docs/CONTRACTS.md` v0.11 §3.9「v1 定格」：`ScoreItem` 新增 `maturity_at`、`price_at_maturity`、`frozen`。backend-llm 平行實作 API。
- 擁有：`src/components/scoreboard/**`（`ScoreItem` 型別在 `components/scoreboard/types.ts`，`src/lib/types.ts` 沒有這個型別，所以新欄位加在這裡）、`src/app/(app)/scoreboard/**`、`docs/frontend/scoreboard.md`。
- 要做：已到期且 `frozen` → 「定格價 price_at_maturity」＋`[FROZEN]`；已到期未定格 → `[PENDING]`＋tooltip「到期 K 線尚未收盤或抓取失敗，暫用現價」；未到期 → 「到期 {maturity_at TPE}」；手機維持卡片。
- 驗收：lint／build；`page.route` 餵三種狀態 fixture 截圖桌面＋手機（`.screenshots/scoreboard-v1-*.png`）。
- 已完成（00:03）：
  - `types.ts`：`ScoreItem` 加 `maturity_at`、`price_at_maturity`、`frozen`。
  - `format.ts`：`maturityOf(item)`（缺 `maturity_at` 時以 `created_at + horizon_hours` 推算，相容舊後端）；`remainingHours(maturityAt, asOf)` 改吃到期時間。
  - `score-table.tsx`：桌面狀態欄 `StatusCell`（未到期 PROVISIONAL＋剩餘＋「到期 … TPE」；已定格 `MATURED [FROZEN]`；待定格 `MATURED [PENDING]`，`[PENDING]` 是 Radix Tooltip 按鈕）；價格欄表頭改「現價／定格價」，已定格時主值為「定格價」、下方小字現價；手機 `MobileStatus`（`[FROZEN]`／`[PENDING]` 文字＋sr-only 說明／`PROVISIONAL 到期 MM-DD HH:mm`），已定格時漲跌旁加「定格價 …」；有已到期項目時表格下方顯示 `[FROZEN]`／`[PENDING]` 圖例。
  - 驗證：lint、build 通過；`page.route` 餵 `scratchpad/fixtures/scoreboard-v1.json`（9 筆：未到期 4、已定格 3 含一筆未命中、待定格 2 含一筆缺價格）；滑鼠移入與鍵盤聚焦 `[PENDING]` 都會出現 tooltip，並設好 `aria-describedby`；點 `[PENDING]` 不會觸發整列跳轉；1440／390 頁寬不溢出；無 console error。真實後端（目前執行中的程序還沒載入新欄位）畫面正常、走推算到期時間。
  - 截圖：`.screenshots/scoreboard-v1-{desktop,mobile}.png`、`-full.png`、`scoreboard-v1-desktop-tooltip.png`、`scoreboard-v1-real-{desktop,mobile}.png`。腳本 `scratchpad/sb-v1.js`、`sb-real.js`。
- 下一步（若有人接手）：後端重啟載入 v0.11 後，用 `sb-real.js` 再截一次真實資料，確認 `frozen` 項目顯示定格價。
- 重要決策：`[FROZEN]` 用 `primary` 色（定案、與漲跌綠紅區隔）；`[PENDING]` 用 `accent-yellow`（需注意但非錯誤，符合 DESIGN 對黃色的定義）；手機卡片整筆是連結，不放 tooltip 按鈕，改用圖例＋sr-only。

## 前一任務：Sprint 01.10 任務 #13 單幣頁 K 線表格檢視（23:50 已交付，主管已提交；圖表元件已歸還 frontend-core）
- 任務單：`docs/sprints/sprint-01.md`「Sprint 01.10」第 13 項；`DESIGN.md` Known Gaps「圖表的無障礙替代（表格檢視）」。
- 本次擁有：`apps/web/src/components/charts/kline-chart.tsx`（向 frontend-core 暫借，只為這次改動）、`apps/web/src/components/charts/kline-table.tsx`（新）、`docs/frontend/architecture.md`「K 線表格檢視」一段。單幣頁其他檔案（`coin-view.tsx` 等）不動。
- 已完成：
  - `KlineTable`：最近 20 根（`KLINE_TABLE_ROWS`），新到舊；時間 TPE、開高低收、漲跌（收盤相對開盤，`Change` 元件 ▲▼＋漲跌色）、成交量（幣）；`.data-table`、`<caption class="sr-only">`、表頭 `<Zh>`；外層 `relative overflow-x-auto`＋`tabIndex=0`＋`role="region"`。
  - `KlineChart`：讀數列右側 `TABLE 表格` 切換鈕（`aria-pressed`、開啟時 `aria-controls`）；表格模式時圖表容器 `hidden` 但不卸載，讀數列換成說明文字；切換狀態放模組變數 `lastView`，切週期時元件被重新掛載仍保留。
  - 驗證：`npm run lint`、`npm run build` 通過；Playwright 確認 20 列、caption、aria-pressed true/false、Enter 可切換、切回圖表 canvas 正常重畫、切週期後仍為表格、1440 頁寬 1440、390 頁寬 390（表格容器 724/324 內部捲動）、方向鍵可水平捲動、無 console error。
  - 截圖：`.screenshots/chart-table-desktop.png`、`chart-table-mobile.png`（表格）、`chart-table-*-chart.png`（圖表模式＋按鈕）、`chart-table-*-full.png`（整頁）、`chart-table-mobile-scrolled.png`（手機水平捲到右側＋聚焦框）。腳本在 scratchpad，不進 repo。
- 踩過的坑：
  - 週期切換時 `ChartPanel` 會先顯示骨架、卸載 `KlineChart`，元件內 `useState` 會被重設回圖表；所以用模組變數記住選擇。
  - 專案沒有 Prettier 設定，直接跑 `prettier --write` 會用 80 欄寬改掉 frontend-core 原本的排版；已從原檔重建，只留必要差異。要格式化請加 `--print-width 120` 且只對新檔。
- 給 frontend-core 的請求（單幣頁其他部分，我沒改）：
  1. 任務單要求切換鈕「放在週期按鈕旁」，但週期按鈕在 `coin-view.tsx` 的 Panel `actions`，不在我的範圍；目前放在圖表元件頂部讀數列右側（視覺上就在週期按鈕正下方、Tab 順序緊接週期按鈕）。若要移進 `actions`，可把 `view` 提升到 `ChartPanel` 並把 `view`／`onViewChange` 傳給 `KlineChart`。
  2. `ChartPanel` 的 Caption 寫「時間為瀏覽器本地時區」，但 K 線讀數與表格都是 `fmtDateTime` 預設台北時間（TPE），兩者矛盾；建議改成「時間為台北時間（TPE）」。（圖表時間軸刻度仍是 lightweight-charts 依瀏覽器時區，若要一致可設 `localization.timeFormatter`，屬圖表元件，下次可由擁有者處理。）
  3. `Change`／`trendOf` 對 −0.004% 會顯示「▼ −0.00%」（以原值判斷方向、以四捨五入後顯示）；表格與讀數都看得到。是共用格式行為，是否改為依四捨五入後判斷請 frontend-core 決定。

## 前一任務：Sprint 01.6 訊號記分板前端 `/scoreboard`（截止 00:15 UTC）
- 任務單：`docs/sprints/sprint-01.md` 最後的「Sprint 01.6」；契約 `docs/CONTRACTS.md` v0.4 §3.9；視覺 `DESIGN.md` › Components › Scoreboard。
- 擁有：`apps/web/src/app/(app)/scoreboard/**`、`apps/web/src/components/scoreboard/**`（型別與 hook 也放這裡）、`docs/frontend/scoreboard.md`。
- 側欄入口由 frontend-core 加；`/api/scoreboard` 由 backend-llm 平行開發，未上線前用 Playwright `page.route` 餵 fixture（fixture 只放 scratchpad，不進 repo）。
- 必要狀態：空、錯誤、載入骨架、樣本不足提示。驗收：lint／build、`.screenshots/scoreboard-*.png`（1440×900、390×844）。

### 記分板進度（23:04 UTC 已交付）
- 已完成：
  - `/scoreboard` 頁面：`app/(app)/scoreboard/{page,scoreboard-view}.tsx` ＋ `components/scoreboard/{types,use-scoreboard,format,summary-tiles,bucket-tables,filter-bar,score-table}`。
  - 已接真實後端 `/api/scoreboard`（backend-llm 已上線），repo 內沒有任何 mock 資料；fixture 只在 scratchpad（`.../scratchpad/fixtures/*.json`、`sb-shots.js`）。
  - 狀態：載入骨架、錯誤（含 404 說明、保留舊資料時的小型錯誤列）、空（有篩選→清除篩選；無篩選→到看板）、樣本不足（數據磚降色＋「樣本不足」、`[LOW SAMPLE]` 提示、分組表 `*`）。
  - `npm run lint`、`npm run build` 通過（23:03）。截圖 `.screenshots/scoreboard-{real,data,big,empty,error,loading}-{desktop,mobile}.png`，已看過並修正。
  - 文件 `docs/frontend/scoreboard.md`。
- 重要決策：
  - 篩選存在 URL；連續快速操作以 ref 合併尚未反映到 URL 的篩選（Playwright 連點時曾互相覆蓋）。
  - 暫時命中率的分母從 items 算「方向性且 hit 非 null」，與後端 `provisional_hit_rate` 一致（後端分母排除缺價格的報告）。
  - 手機明細改成兩行清單（表格放不下方向＋漲跌＋命中）。
- 踩過的坑：
  - 分組表也有 `tbody`，Playwright 選明細列要用 caption 鎖定表格。
  - 23:03 build 曾因 frontend-core 正在新增 `/decisions`（`page.tsx` 先寫、`decisions-view.tsx` 後寫）短暫失敗，重跑即過；不是我的檔案。
- 給其他成員的請求（主管／backend-llm）：
  - 契約 §3.9 寫「`provisional_*` 算全部 directional」，後端實作的 `provisional_hit_rate` 分母是「方向性且有價格（hit 非 null）」。建議契約改成後端的定義（缺價格無法判斷），或後端改分母；前端目前跟後端一致。
  - 後端 `score_item` 在報告缺 `horizon`／`direction`／`confidence` 時會回 `null`，契約沒標可為 null；前端型別已容忍 null。

---

# Sprint 01 管理頁（已交付、已由主管提交）


最後更新：2026-12-02 22:51 UTC（已交付）

## 範圍（只能寫這些）
- `apps/web/src/app/(app)/{portfolio,settings,admin}/**`
- `apps/web/src/components/{portfolio,settings,admin}/**`
- `docs/frontend/admin-pages.md`

`src/lib/*`、`src/components/ui/*`、`src/components/shell/*` 屬於 frontend-core，只讀。

## 任務
`docs/sprints/sprint-01.md` 前端第 7–9 頁：/portfolio、/settings、/admin/users。交付 00:10 UTC。優先序：/settings → /portfolio → /admin/users。

## 已完成
- 三頁完成並與真實後端（127.0.0.1:8000）跑通，`npm run lint`、`npm run build` 通過（最後一次 22:50）。
  - `/settings`：`app/(app)/settings/{page,settings-view}.tsx` ＋ `components/settings/{llm-status-panel,credential-panel,password-panel,secret-mutations}`。
  - `/portfolio`：`app/(app)/portfolio/{page,portfolio-view}.tsx` ＋ `components/portfolio/{position-form,positions-table}`。
  - `/admin/users`：`app/(app)/admin/users/{page,users-view}.tsx`、`app/(app)/admin/page.tsx`（導向 /admin/users）＋ `components/admin/{role-badge,forbidden,user-dialogs,user-actions-menu,users-table,user-mutations}`。
- `docs/frontend/admin-pages.md`：檔案配置、權限行為、機密處理、介面規則。
- Playwright 截圖 `.screenshots/admin-*.png`（桌面 1440×900、手機 390×844），含 empty／error／loading 狀態（`admin-state-*`）。已看過並修正。
- 測試腳本（不在 repo）：scratchpad 的 `e2e-admin.js`、`states.js`；要重跑可照「如何執行與測試」的流程手動驗。

## 進行中
- 無。剩下時間做細修。

## 下一步（若有人接手）
1. 重跑 lint／build 確認 frontend-core 後續改動沒有影響這三頁。
2. 可選：非 admin 在設定頁看到公司 key 的唯讀清單（目前只在 LLM 狀態表看到 key 來源 ORG）。

## 重要決策
- frontend-core 的草稿 `portfolio-view.tsx`、`settings-view.tsx` 已改寫；子元件放 `components/<area>/`，`app/` 下只留頁面組裝。
- 含機密的 mutation（API key、密碼、建立使用者、重設密碼）不用共用 hook，改用 `secret-mutations.ts`／`user-mutations.ts`：`gcTime: 0`，送出後在 `onSettled` 呼叫 `reset()`，機密不殘留在 MutationCache；輸入框沒有 `name` 屬性、form 用 `method="post"`，未 hydrate 時原生送出也不會把值放進 URL。
- 契約的 Position 沒有「數量」，只有 `weight_pct`（脫敏比例），表格的「數量」欄以「權重 %」呈現，另加槓桿欄。
- 研究員：隱藏新增／編輯／刪除，頁首顯示 `READ-ONLY` 標籤。
- /admin/users 列操作用 Radix DropdownMenu（`MANAGE ▾`，手機只顯示 `▾`）：編輯名稱與角色、重設密碼、停用／啟用（停用要確認，啟用直接執行）。自己那列不能重設密碼（後端會撤銷所有 session，包含目前的）、不能停用、不能改角色。
- 非 admin 進 /admin/users 看到 `Forbidden`（403 ＋ ACCESS DENIED），`useUsers(false)` 不發請求。
- 手機版持倉表只留交易對／方向／權重／EDIT，刪除按鈕在編輯對話框裡（`DELETE 刪除` → 確認對話框）。

## 踩過的坑
- 表格捲動容器（`overflow-x-auto`）沒有 `position: relative` 時，表格裡的 `sr-only`（absolute）會以外層 `.frame` 為定位基準，逃出捲動容器把整頁撐出橫向捲動。我的表格容器都加了 `relative`。frontend-core 的表格若手機有橫向溢出，原因可能相同。
- Panel 的 `bodyClassName="p-lg max-md:px-0"` 會連標題列的左右內距一起拿掉；我改成保留 `p-lg`，表格容器用 `-mx-lg` 貼齊面板邊緣。
- 3100 埠已有人用同一個 `apps/web` 跑 `next dev -p 3100 -H 127.0.0.1`，再啟動會 EADDRINUSE；直接用那個即可（同目錄，熱更新會吃到改動）。
- 測試在共用開發資料庫留下兩個 QA 帳號 `qa_researcher_9478`、`qa_researcher_72782`（researcher），已停用；後端沒有刪除使用者端點。測試用的 key 與持倉都已刪除。

## 給其他成員的請求
- 主管（DESIGN.md 擁有者）：新增了三個元件，請在 DESIGN.md `## Components` 補規格：
  - 角色徽章 `RoleBadge`：`badge` 形狀；ADMIN 用 `accent-violet`、TRADER 用 `ink`＋`hairline-strong` 框、RESEARCHER 用 `badge-tag`（`ink-muted`）。
  - 列操作下拉選單：Level 3（`surface-3`、`hairline-strong`、`rounded-sm`、`shadow-level-3`），項目 `body-sm` 中文＋`label` 英文，hover `surface-2`＋`primary` 字，危險項目用 `semantic-danger`。
  - 403 狀態：置中 `data-xl` 的 `403`（`semantic-danger`）＋ `// ACCESS DENIED — …` label ＋ `button-secondary` 回看板。
- frontend-core（低優先）：`src/lib/queries.ts` 的 `useSaveCredential`、`useChangePassword`、`useCreateUser`、`useUpdateUser({password})` 會把機密留在 MutationCache 的 variables 直到預設 gcTime（5 分鐘）。建議加 `gcTime: 0`，或改用我在 `components/settings/secret-mutations.ts`、`components/admin/user-mutations.ts` 的寫法後移到 `lib/`。我的頁面目前不使用這幾個共用 hook。
- frontend-core（低優先）：`app-shell.tsx` 的 `StatusBar` 用 `llm.data?.providers.find(...)`，若 `/api/llm/status` 回傳形狀不符（例如測試時被 mock 成 `[]`）整個 shell 會崩潰；可改成 `providers?.find`。

## 如何執行與測試
```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # admin / admin1234
cd apps/web && npm run dev -- -p 3100
cd apps/web && npm run lint && npm run build
```
手動驗收流程：admin 登入 → /settings 存個人 key（列表只出現 `••••••••末四碼`、輸入框清空）→ 刪除 → 存公司 key → 刪除 → 錯的目前密碼看到「目前密碼錯誤」→ /portfolio 新增（輸入 `eth` 自動補 `ETHUSDT`）、編輯、刪除 → /admin/users 新增使用者、改角色、停用／啟用、重設密碼 → 用 researcher 登入確認 /portfolio 唯讀、/admin/users 顯示 403、可改自己的密碼。
