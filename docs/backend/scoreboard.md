# 訊號記分板 v1（backend-llm）

`GET /api/scoreboard` 回答一個問題：**報告當時判斷的方向，事後有沒有被價格驗證？** 契約見 `docs/CONTRACTS.md` §3.9（含 v0.11「v1 定格」、v0.13 `decision_count`）與 §3.10 `report_outcome`。不新增資料表；只在 `reports` 加一個 `maturity_price` 欄位（migration `7c4e2a9d5b10`，接在 `1f8ab3823784_decision_log` 之後），其餘每次請求由 `reports`、`snapshots` 與即時價格現算。

## 資料流
```
GET /api/scoreboard?days=&symbol=&provider=&include_mock=
  routers/scoreboard.py ─► services/scoreboard.build_scoreboard()
    1. 查 reports：type = coin_deep_dive、status = completed、created_at ≥ now − days
       （可選：symbol、provider、排除 is_mock），新到舊，一併載入 snapshot
    2. freeze_matured()：到期 K 線已收盤、尚未定格、不在失敗冷卻中的報告（最舊的先，最多 20 筆）
       → maturity_close() 抓到期那根 1h K 線收盤價 → 寫入 reports.maturity_price 並 commit
    3. 所有報告的交易對去重 → current_prices(symbols)：一次 Binance 批次 ticker
    4. decision_counts()：一次 GROUP BY 查詢，算出每份報告連結的決策數
    5. 每份報告 score_item() ＋ decision_count → ScoreItem
    6. _Tally 彙總 → summary、by_confidence、by_provider
```

## 欄位來源
| 欄位 | 來源 |
|---|---|
| `direction`、`confidence` | `reports.direction`／`reports.confidence`（完成時由報告引擎寫入），缺值時讀 `output` |
| `horizon` | `reports.output.horizon`；`horizon_hours`：intraday 24、swing 168、position 720 |
| `price_at_report` | 報告快照中 `price.last` 證據的值 |
| `price_now` | `adapters/binance_spot.tickers_24h()` 的 `lastPrice` |
| `maturity_at` | `created_at + horizon_hours`；`horizon_hours` 為 null 時為 null |
| `price_at_maturity` | `reports.maturity_price`（定格後寫入，之後不變）；未定格為 null |
| `frozen` | `reports.maturity_price` 不是 null |
| `decision_count` | `decisions.report_id` 指向這份報告的決策數，所有使用者都算（v0.13） |

## 判定規則
- `ret_since_pct = (比較價 / price_at_report − 1) × 100`，四捨五入到 2 位。比較價：`frozen` 時用 `price_at_maturity`，否則用 `price_now`。任一價格缺值或 `price_at_report ≤ 0` → `null`。`price_now` 在定格後仍回傳，只供參考。
- `matured`：現在距 `created_at` 已滿 `horizon_hours`。只看時間，和價格無關。
- `hit`：bullish 且漲（> 0）、bearish 且跌（< 0）為 `true`；其他方向性情況為 `false`，**包含剛好 0.00%**（沒動就不算命中）；neutral 或 `ret_since_pct` 為 `null` → `null`。未到期的報告也有 `hit`，代表暫時結果。

## decision_count（v0.13）
- `decision_counts(db, report_ids)`：`SELECT report_id, count(id) FROM decisions WHERE report_id IN (...) GROUP BY report_id`。整個請求只有這一次查詢，不會每份報告各查一次；沒有報告時不查。
- 沒有決策的報告是 0。不分使用者、不看決策 status（`invalidated` 也算，因為日誌不可刪）。
- 報告被刪時 `decisions.report_id` 會設成 NULL（FK `ondelete=SET NULL`），那些決策就不再計入。

## 單一報告結果（report_outcome，v0.13）
決策紀錄（§3.10 `Decision.report_outcome`）要顯示「連結的報告後來準不準」，而且要和記分板一模一樣。所以三個函式都直接呼叫 `score_item()`，再取 `OUTCOME_FIELDS` 這 5 個欄位：`direction`、`hit`、`ret_since_pct`、`frozen`、`matured`。這樣定格價、0.00% 算未命中等規則都自動一致。

| 函式 | 用途 | 網路 |
|---|---|---|
| `outcome_of(report, price_now, now)` | 純函式；呼叫端已有價格時用 | 無 |
| `report_outcomes(db, reports, *, now, fetch_prices)` | 多份報告；回 `{report_id: outcome}` | 未定格報告的 symbol 去重後打一次批次 ticker |
| `report_outcome(db, report, *, now, fetch_prices)` | 單一報告 | 已定格不打；未定格打一次 ticker（`current_prices([symbol])`） |

- report 為 None 或 `type != coin_deep_dive` → `None`。
- **不會觸發定格**、不寫 DB、不 commit。已到期但還沒定格的報告，照記分板 v0 的做法暫用現價，`frozen = false`；等有人打開記分板時才會定格。
- 抓價失敗時 `price_now` 為 null，`hit`、`ret_since_pct` 跟著是 null，不丟例外。
- `db` 參數目前沒有用到，保留是為了讓介面穩定。
- 決策紀錄（backend-quality）用的是 `outcome_of`：把決策 symbol 和未定格報告的 symbol 合併成同一次 ticker 請求，再把 `prices.get(report.symbol)` 傳進來。所以決策列表仍然只有一次 ticker 請求。`outcome_of` 的名稱和簽名已經對外承諾，改動前要先通知他們。

## 彙總定義
契約沒有寫死的部分照下面的定義，讓「命中率 = 命中 ÷ 已到期」（DESIGN.md 數據磚的寫法）永遠成立：

| 欄位 | 計算 |
|---|---|
| `total` | 篩選後的報告數（含 neutral 與缺價格） |
| `directional` | bullish＋bearish 的報告數 |
| `matured` | 方向性、已到期、**且 `hit` 不是 `null`** 的報告數 |
| `hits` | 上一列中 `hit = true` 的數量 |
| `hit_rate` | `hits / matured`；分母 0 → `null` |
| `provisional_hits` | 方向性且 `hit = true`（不論是否到期） |
| `provisional_hit_rate` | `provisional_hits /`（方向性且 `hit` 不是 `null`）；分母 0 → `null` |

- rate 是 0–1 的小數，四捨五入到 4 位。
- 缺價格的報告不進分母：現價抓不到時，不會把「不知道」算成「沒命中」。這時 `matured` 會是 0，前端會顯示「樣本不足」。
- `by_confidence` 固定有 high／medium／low 三個 Bucket；`by_provider` 只列出篩選結果中有出現的供應商，依名稱排序。Bucket 的 `matured`、`hits`、`hit_rate` 定義同上。

## 到期定格（v1）
- **為什麼**：v0 到期後仍用現價，命中率會隨價格每天變動。v1 在到期時把價格定下來，之後的結果就固定了。
- **用哪個價格**：Binance 現貨「包含 `maturity_at` 的那根 1h K 線」的收盤價。`GET data-api.binance.vision/api/v3/klines?symbol=…&interval=1h&startTime=<該小時開盤 ms>&limit=1`。
- **什麼時候才定格**：
  - 現在還沒過那根 K 線的收盤時間（開盤＋1 小時）→ 不進入待定格清單、不打 API、不佔名額，也不算失敗（`candle_closed()`）。`maturity_close()` 內仍保留同樣的檢查。
  - 回傳的 K 線開盤時間和要求的不同、`close_time` 不早於現在、收盤價缺值或 ≤ 0 → 不定格。
  - HTTP 錯誤、格式錯誤或任何例外 → 不定格，也不讓 API 失敗（`frozen = false`，暫用現價，同 v0）。下次請求會再試，但受下方失敗冷卻限制。
- **每次請求最多 20 筆**（`FREEZE_BATCH`），依 `created_at` 由舊到新挑選；並行上限 5。超過的部分下次請求再補，所以累積很多到期報告時，連續幾次請求後才會全部定格。
- **失敗冷卻**（backlog #32）：永久抓不到收盤價的報告（例如交易對下架）原本每次都佔用 20 筆名額之一，而且因為最舊的先處理會一直排在前面。現在同一份報告**連續失敗 3 次**（`FREEZE_MAX_FAILURES`）就**跳過 1 小時**（`FREEZE_COOLDOWN`）。
  - 「失敗」＝抓取回 `None` 或丟例外；K 線還沒收盤的報告不會被抓，所以不會被算成失敗。
  - 冷卻中的報告在挑選前就排除，**不佔名額**，後面的報告可以補上。
  - 冷卻結束後重試一次：成功就定格並清掉計數；失敗時連續次數仍 ≥ 3，立刻再冷卻 1 小時。所以永久失敗的報告每小時只佔一次名額。
  - 成功時清掉該報告的計數與冷卻時間。
  - 狀態只存在行程記憶體（`services.scoreboard.freeze_failures`，`FreezeFailures` 以 report id 為鍵），不寫 DB；重啟 API 後歸零，最壞情況是重新再試 3 次。多個 worker 時各自計數。
  - 常數 `FREEZE_BATCH`、`FREEZE_CONCURRENCY`、`FREEZE_MAX_FAILURES`、`FREEZE_COOLDOWN` 都放在 `services/scoreboard.py` 開頭。
- **寫入時機**：在 GET 請求裡寫 DB（同一個 session，最後 commit 一次）。定格後不再抓取，第二次請求不會打 K 線 API。
- K 線請求走 `adapters/http.fetch`（60 秒 TTL 快取），不改 `binance_spot` adapter。
- 測試替換 `services.scoreboard.maturity_close`（服務層測試直接用 respx 攔 `/api/v3/klines`）。冷卻測試直接呼叫 `freeze_matured(..., failures=FreezeFailures())` 並傳入假的 `now`（假時鐘）；`tests/test_scoreboard.py` 每個測試前後都會清空全域的 `freeze_failures`，因為每個測試都是新 DB，report id 會重複。

## 現價與失敗處理
- 一次請求只呼叫一次 `tickers_24h(symbols)`（交易對已去重），不會每份報告各打一次。adapter 有 10 秒 TTL 快取，前端輪詢不會打爆 Binance。
- `tickers_24h` 的既有行為：批次請求因為某個交易對無效而失敗時，會改成逐一查詢每個**交易對**（不是每份報告）。
- 抓價失敗（`SourceError`）→ 所有 `price_now` 為 `null`，`ret_since_pct`、`hit` 跟著 `null`，API 照常回 200。
- 測試用 `monkeypatch` 替換 `services.scoreboard.current_prices`，或用 respx 攔 Binance ticker。

## 已知限制
- 定格只在有人打開記分板（GET）時才發生，沒有排程。到期很久才第一次打開也沒關係，因為抓的是到期那根 K 線，不是當下價格。
- 永久抓不到的報告靠失敗冷卻降到每小時佔一次名額，但不會永久放棄；失敗計數不持久化，重啟後重新累計。
- 定格前 `hit` 仍是用現價算的暫時結果。
- 只看方向，不考慮幅度、波動或交易成本。
- 每次請求都重算；報告量大時再考慮快取或落表。
