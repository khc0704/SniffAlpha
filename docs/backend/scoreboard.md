# 訊號記分板 v0（backend-llm）

`GET /api/scoreboard` 回答一個問題：**報告當時判斷的方向，事後有沒有被價格驗證？** 契約見 `docs/CONTRACTS.md` §3.9。這一版不新增資料表，每次請求都由既有的 `reports`、`snapshots` 與即時價格現算。

## 資料流
```
GET /api/scoreboard?days=&symbol=&provider=&include_mock=
  routers/scoreboard.py ─► services/scoreboard.build_scoreboard()
    1. 查 reports：type = coin_deep_dive、status = completed、created_at ≥ now − days
       （可選：symbol、provider、排除 is_mock），新到舊，一併載入 snapshot
    2. 所有報告的交易對去重 → current_prices(symbols)：一次 Binance 批次 ticker
    3. 每份報告 score_item() → ScoreItem
    4. _Tally 彙總 → summary、by_confidence、by_provider
```

## 欄位來源
| 欄位 | 來源 |
|---|---|
| `direction`、`confidence` | `reports.direction`／`reports.confidence`（完成時由報告引擎寫入），缺值時讀 `output` |
| `horizon` | `reports.output.horizon`；`horizon_hours`：intraday 24、swing 168、position 720 |
| `price_at_report` | 報告快照中 `price.last` 證據的值 |
| `price_now` | `adapters/binance_spot.tickers_24h()` 的 `lastPrice` |

## 判定規則
- `ret_since_pct = (price_now / price_at_report − 1) × 100`，四捨五入到 2 位。任一價格缺值或 `price_at_report ≤ 0` → `null`。
- `matured`：現在距 `created_at` 已滿 `horizon_hours`。只看時間，和價格無關。
- `hit`：bullish 且漲（> 0）、bearish 且跌（< 0）為 `true`；其他方向性情況為 `false`，**包含剛好 0.00%**（沒動就不算命中）；neutral 或 `ret_since_pct` 為 `null` → `null`。未到期的報告也有 `hit`，代表暫時結果。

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

## 現價與失敗處理
- 一次請求只呼叫一次 `tickers_24h(symbols)`（交易對已去重），不會每份報告各打一次。adapter 有 10 秒 TTL 快取，前端輪詢不會打爆 Binance。
- `tickers_24h` 的既有行為：批次請求因為某個交易對無效而失敗時，會改成逐一查詢每個**交易對**（不是每份報告）。
- 抓價失敗（`SourceError`）→ 所有 `price_now` 為 `null`，`ret_since_pct`、`hit` 跟著 `null`，API 照常回 200。
- 測試用 `monkeypatch` 替換 `services.scoreboard.current_prices`，或用 respx 攔 Binance ticker。

## 已知限制（v0）
- 只比「報告當下 vs. 現在」，到期後仍用現價，不是用到期當下的價格。到期後價格繼續變動，結果也會跟著變。之後要固定結果，需要在到期時記錄價格（新資料表或排程）。
- 只看方向，不考慮幅度、波動或交易成本。
- 每次請求都重算；報告量大時再考慮快取或落表。
