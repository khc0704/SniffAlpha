# 事件雷達（Radar v0）

契約：CONTRACTS.md §3.11。視覺：DESIGN.md「Radar」。

## 檔案
| 檔案 | 內容 |
|---|---|
| `src/lib/types.ts` | `Radar`、`RadarEvent`、`RadarEvidence`、`RadarSeverity` |
| `src/lib/queries.ts` | `useRadar(symbols?)`，key `qk.radar(scope)`；scope 為 `"watchlist"` 或排序後以逗號串接的交易對 |
| `src/components/radar/radar-panel.tsx` | `RadarPanel`（看板與單幣頁共用）、`RADAR_DISCLAIMER` |

## 資料流
- 看板：`useRadar()` → `GET /api/radar`（後端掃描呼叫者的觀察清單）。單幣頁：`useRadar([symbol])` → `GET /api/radar?symbols=BTCUSDT`。
- 每 60 秒輪詢（後端也快取 60 秒）。不推播、不發通知。
- 觀察清單加入或移除後，`useAddWatch`／`useRemoveWatch` 讓 `qk.radar("watchlist")` 失效，雷達立即重掃新的幣種集合。

## 面板
- 標題 `RADAR 事件雷達`，右側 `SCANNED n · HH:MM:SS TPE`（`as_of`，台北時間；滑過顯示掃描的幣種清單）。
- 事件依後端排序顯示（severity 高到低，同級依 symbol）；前端只依 `severity` 決定樣式，不依 `signal` 分支（例如 `stablecoin_depeg` 可能是 high 或 medium）。每列：
  - severity 外框 badge：`HIGH` danger、`MED` accent-yellow、`LOW` ink-muted。
  - `ticker-chip`：交易對；`symbol = null` 的市場層級事件顯示 `MARKET`（`stablecoin_depeg`、v0.11 的 `exchange_hack:{交易所 slug}`），不可點。事件以 `id` 為 key，同一交易所只會有一筆。v0.13 的平台幣事件（`exchange_hack:{slug}:{SYMBOL}`，例如 BNBUSDT 的「平台幣曝險：Binance 疑似遭駭」）有 `symbol`，就是一般幣種列，可點進單幣頁。
  - 標題（body）＋ detail（body-sm、ink-muted）。
  - v0.13：detail 下方一行 `首次 HH:MM TPE`（`first_seen_at`）；`observed_at − first_seen_at` 超過 1 小時再加 `持續 Nh`（N 取整數小時）。欄位缺少或無法解析時不顯示這一行（舊後端相容）。後端重啟後 `first_seen_at` 會歸零。
  - `direction_hint`：小型徽章「▲ 風險方向：偏多／▼ 風險方向：偏空／◆ 風險方向：中性」，market 色＋三角形；null 不顯示。一律帶「風險方向：」前綴，不單獨顯示看多／看空字樣（CONTRACTS v0.9），滑過提示「這類異常通常意味的風險方向，不是交易建議」。
  - 標題與 detail 一律當純文字渲染（React 文字節點，不用 `dangerouslySetInnerHTML`）；`hack_news` 標題可能以「（待確認）」結尾、`range_break` 標題含「盤中」，照原樣顯示。
  - 證據標籤（`evidence-chip`，`<button>`）：
    - 桌面滑過或鍵盤聚焦顯示 Radix Tooltip（label 與值），行為不變。
    - 點按（含觸控）在該列證據下方展開一個內嵌框顯示 id、label、值，再按一次收合；同一列一次只展開一個（`aria-expanded`／`aria-controls`）。Radix Tooltip 在觸控時不會開，所以手機靠這個看數值。選內嵌展開而不是 Popover，是因為專案沒有 `@radix-ui/react-popover`，不必為此加依賴。
    - 點按標籤與展開框都會 `stopPropagation`，不會觸發整列的跳轉。
    - 雷達證據只有 id／label／value／unit，所以不沿用報告頁的 `EvidenceChip`（那個需要完整 `Evidence`）。
- 桌面一列四欄（severity、交易對、標題＋說明、方向＋證據）；手機改成堆疊：severity＋交易對＋方向一行，下面是標題、說明、證據。
- 看板上整列可點進單幣頁（`router.push`）；標題本身是 `<Link>`，鍵盤可用。市場層級事件不可點。單幣頁上的列不可點（已在該頁）。
- 只要有 `HIGH` 事件，面板外框改為 danger 1px（`[--frame-border:var(--color-semantic-danger)]`），不閃爍。
- `errors` 每筆一行小字：`[ERROR]`（danger）＋交易對＋訊息。
- 固定說明「雷達只標示異常，不是交易訊號。」永遠顯示在面板底部。

## 狀態
| 狀態 | 看板 | 單幣頁 |
|---|---|---|
| 載入中 | 兩條 skeleton | 不顯示面板 |
| 請求失敗（還沒有資料） | `ErrorState`（可重試） | 同左 |
| 輪詢失敗（已有上次結果） | 照常顯示上次結果，標題列加 `[STALE]`（accent-yellow） | 同左 |
| 沒有事件、沒有錯誤 | `// ALL CLEAR — 觀察清單目前沒有異常訊號`（semantic-success label，正常狀態） | 不顯示面板 |
| 沒有事件、部分幣種失敗 | `ALL CLEAR — 其餘幣種目前沒有異常訊號`＋`[ERROR]` 行 | — |
| 沒有事件、全部失敗 | 只顯示 `[ERROR]` 行（不顯示 ALL CLEAR，避免誤導） | 顯示面板與 `[ERROR]` 行 |
| 有事件 | 事件列表（＋`[ERROR]` 行） | 同左（含市場層級事件） |

## 測試
`SA_ONLY=radar node scripts/e2e-screenshots.cjs`：真實狀態截圖 → 以 `page.route` 改寫 `/api/radar` 取得 ALL CLEAR 與 HIGH 兩種狀態（`13-board-radar-*-stub`）→ 桌面滑過證據標籤看 tooltip → 點按（手機用 `tap()`，context 開 `hasTouch`）資金費率標籤，確認內嵌值出現且網址仍是 `/board`（`13-board-radar-chip-tap-stub`）→ 點 ETHUSDT 列確認進入單幣頁 → 單幣頁 stub（`14-coin-radar-stub`）。HIGH stub 含 `exchange_hack:binance`（MARKET 列）與平台幣 `exchange_hack:binance:BNBUSDT`（首次 3.4 小時前 → `持續 3h`）；腳本確認 MARKET 列、`持續 3h`，並點平台幣列確認進入 `/coins/BNBUSDT`。stub 只用於視覺審查。
