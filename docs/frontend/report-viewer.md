# 報告閱讀頁（/reports/[id]）

程式：`apps/web/src/app/(app)/reports/[id]/report-view.tsx`，證據元件在 `src/components/evidence/evidence.tsx`。規格來源：DESIGN.md「Report Viewer」、CONTRACTS §3.8、§4。

## 狀態機
`useReport(id)` 取 `GET /api/reports/{id}`，依 `status` 決定畫面：

| status | 畫面 | 輪詢 |
|---|---|---|
| `queued`／`running` | 生成中卡片（`Generating`） | 每 1.5 秒 |
| `failed` | `[ERROR]`＋`report.error`＋步驟日誌 | 停止 |
| `completed` 且有 `output` | 完整報告 | 停止 |
| `completed` 但 `output` 為 null | 錯誤狀態 | 停止 |

從看板、單幣頁或報告列表按「產生報告」時，`useGenerateReport` 先 `POST /api/reports`，把回傳的 `Report` 寫進 query cache，再導到本頁，所以第一個畫面就是生成中狀態。

## 生成中
- 外層 `glow-magenta`（洋紅 drop-shadow，切角面板用 box-shadow 會被切掉）＋洋紅邊框的 `frame-raised chamfer-lg`。
- 頂部 2px 品牌漸層進度條：寬度為已結束步驟比例（ok／skipped／error），條內漸層流動；reduced motion 時停止流動。
- 終端步驟日誌 `StepLog`：每個 `steps[]` 一行 `> running skill: <name> … OK 1.2s`，`kind` 決定動詞（building／running skill／synthesizing／validating），狀態色：WAIT 灰、RUN 洋紅、OK 綠、SKIP 黃、ERR 橘紅。
- 卡片內有一條緩慢掃過的洋紅掃描帶（`.scan-sweep`），reduced motion 時隱藏。

## 完成後的版面
桌面（≥1280px）12 欄：正文 8 欄＋證據欄 4 欄（sticky，可獨立捲動）。平板與手機：證據欄移到正文下方，預設收合，點證據標籤時自動展開。

正文順序（依 DESIGN.md）：
1. 頁首：`REPORT #id`、類型、交易對、狀態、`[MOCK]`（`is_mock`）、標題、時間／供應商／模型／建立者。
2. 檢查結果橫幅 `ValidationBanner`：通過 → `[VALIDATED] n/n numbers traced`；未通過 → 警告色邊框、列出 `untraced` 數字與 `unknown_evidence_ids`。
3. 結論卡：`frame-raised chamfer-lg`＋HUD 角框（切角那兩角不畫）、方向徽章、信心度徽章、時間尺度、`summary`（headline 字級）、信心度理由。
4. 關鍵證據 `key_evidence`。
5. 交叉驗證矩陣 `cross_validation`：語意化 `<table>`，欄位「訊號／方向／印證／證據」，`✓ 印證`（market-up）、`✕ 矛盾`（market-down）、`— 中性`。
6. 反方論點 `counter_arguments`：左側 2px 洋紅直線。
7. 情境與觸發條件 `scenarios`：兩欄卡片，`TRIGGER` 與影響分開。
8. 失效條件 `invalidation`。
9. 對持倉的影響 `portfolio_impact`（null 時不顯示）。
10. 分項分析 `sections[]`：標題、該節證據標籤、`body_md` 以 react-markdown＋remark-gfm 呈現（`.prose-report`：body-lg、行寬上限 72em、GFM 表格可橫捲）。Markdown 裡的 inline code 若剛好是快照中的證據編號，會渲染成證據標籤。
11. 資料時間與模型資訊：供應商、模型、agent 版本、快照編號、建立／完成時間、各 skill 版本、可展開的步驟日誌。
12. 免責聲明 `disclaimer`。
13. 回饋列：`有用`／`沒用`／`已採用` 三個 `button-secondary`，顯示計數；自己選過的用 `aria-pressed` 呈現實心。送出後重新抓報告更新計數。

## 證據標籤與證據欄
- `report.evidence` 轉成 `Map<id, Evidence>`，所有 `evidence_ids` 都經 `EvidenceChips` 呈現。
- `EvidenceChip` 是 `<button>`：hover／focus 顯示 Radix tooltip（編號、說明、數值＋單位、來源、資料時間）；快照中找不到的編號顯示為警告色並提示 `[UNKNOWN]`。
- 點擊：`onSelect(id)` → 展開證據欄 → 下一個 frame `scrollIntoView` 到 `#ev-<id>` → 該列播放 1.6 秒高亮（遞增 key 讓重複點擊也會重播）。reduced motion 時不平滑捲動、高亮改為靜態底色。
- 證據欄依 group 分段（price、deriv、cross、options、market、news、portfolio，其餘照字母），`market` 快照的帶前綴編號（`btc.price.ret_24h`）用 `Evidence.group` 分組。新聞列顯示標題連結（另開新頁）、媒體與發布時間。

## 數值格式
`fmtEvidenceValue(value, unit)`：`%` 小於 0.1 時 4 位小數、其餘 2 位；`USDT` 依大小決定小數位、千萬以上縮寫；`USD` 百萬以上縮寫為 `$1.99B`；`ratio` 3 位；`index`／`z` 2 位；`count` 整數；字串原樣。負號一律用 U+2212。
