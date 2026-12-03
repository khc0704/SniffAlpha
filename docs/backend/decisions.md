# 決策紀錄（Decision Log v0）

程式：`apps/api/src/sniffalpha/services/decisions.py`、`routers/decisions.py`　模型：`models.py::Decision`　
migration：`migrations/versions/1f8ab3823784_decision_log.py`　測試：`tests/test_decisions.py`　契約：`docs/CONTRACTS.md` §3.10

## 1. 目的

交易員記錄「做了什麼決定、為什麼、什麼情況代表我錯了」，可連到某份報告。系統在建立時寫入當下價格，讀取時算出事後漲跌，讓團隊之後能檢討「報告 → 決策 → 結果」。它是日誌，不是下單系統：沒有刪除、不能改寫論點。

## 2. 資料表 `decisions`

| 欄位 | 型別 | 說明 |
|---|---|---|
| `symbol` | String(32)、索引 | 正規化後的交易對（`BTCUSDT`） |
| `action` | String(16) | `open_long` `open_short` `add` `reduce` `close` `hold` `stand_aside` |
| `report_id` | FK `reports.id`、可為 null、`ON DELETE SET NULL` | 連結的報告 |
| `thesis` | Text | 必填，1–2000 字（去頭尾空白後計算） |
| `invalidation` | Text、可為 null | 失效條件 |
| `review_at` | String(10)、可為 null | `YYYY-MM-DD`，台北時區語意，不做時區換算 |
| `tags` | JSON list | 最多 8 個、每個 1–24 字，去頭尾空白、去重、保留順序 |
| `price_at_decision` | Float、可為 null | 建立時的 Binance 現貨最新價 |
| `status` | String(16)、索引 | `open` / `closed` / `invalidated`，建立時一律 `open` |
| `outcome_note` | Text、可為 null | 事後備註 |
| `created_by_id` | FK `users.id`、索引 | 建立者 |
| `created_at` / `updated_at` | DateTime（naive UTC） | `created_at` 有索引，列表依它排序 |

`price_now`、`ret_since_pct`、`report_title`、`report_direction` 不存，讀取時計算或從報告帶出，所以報告標題日後更新時決策會跟著顯示新值。

`review_at` 用字串而不是 `Date`：契約要求存 `YYYY-MM-DD`，而且這樣 `models.py` 只需在檔尾加類別、不必改 import（本 sprint 的擁有權限制）。輸入仍用 pydantic `date` 驗證，格式錯誤回 422。

## 3. 價格

- 建立：`services/scoreboard.py::current_prices([symbol])` 取最新價寫入 `price_at_decision`。`current_prices` 會把來源錯誤變成空 dict；`decisions.fetch_prices` 再包一層，任何例外都記 log 並回空 dict，所以抓價失敗只會讓價格為 null，不會擋下建立。
- 讀取：列表把結果中所有 symbol 去重排序後**一次**呼叫 `current_prices`（Binance 批次 ticker，`symbols=[...]`）；單筆 GET、PATCH 回應也走同一函式。POST 回應直接用建立時抓到的價格當 `price_now`，不再抓第二次。
- `ret_since_pct` 用 `scoreboard.return_pct`，與 §3.9 同定義：`price_now / price_at_decision − 1`，以 % 表示、四捨五入 2 位；任一價格缺漏時為 null。注意它是**價格**漲跌，不依 `action` 換算成多空損益（`open_short` 價格上漲時仍是正值）。
- ticker 有 10 秒 TTL 快取（`adapters/http.py`），批次與單一 symbol 的快取鍵不同，同一時刻列表與單筆的 `price_now` 可能差一點。

## 3.1 報告結果 `report_outcome`（契約 v0.13）

- 只有連結到 `coin_deep_dive` 報告時才有值，形狀為 `{direction, hit, ret_since_pct, frozen, matured}`。沒有連結、或報告是晨報等其他類型時為 null，而且不會去算。
- 計算交給 `scoreboard.outcome_of(report, price_now, now)`（backend-llm 維護）。它內部走 `score_item`，所以和記分板的 `ScoreItem` 同一套算法：
  - 起算價是報告快照的 `price.last`。
  - 已定格（`maturity_price` 有值）時用定格價，忽略 `price_now`。
  - `matured` 依 horizon 判斷是否到期。
  - `hit` 用 `judge` 判定。
- 這裡沒有呼叫 async 的 `report_outcome(db, report)`，因為那會讓每份報告各打一次 ticker。`decisions.present` 把以下兩組 symbol 去重後放進**同一次**批次 ticker，結果同時當作 `price_now` 和報告結果的現價：
  - 決策的 symbol。
  - 連結報告中「未定格的 coin_deep_dive」的 symbol。

  這樣整個列表仍然只有一次價格請求；已定格的報告不需要現價。
- 列表中同一份報告只算一次：先以 `report_id` 去重成一張表，再對應回每筆決策。
- POST 回應沿用建立時抓到的價格；只有報告 symbol 和決策不同、且報告未定格時，才會再補抓一次（批次）。
- `outcome_of` 丟出任何例外時記 log，該筆回 null，API 不會回 500。回傳值只保留契約列的 5 個欄位。
- 查詢以 `selectinload(Decision.report).selectinload(Report.snapshot)` 一次載入報告與快照，避免逐筆 lazy load。

## 4. 權限與驗證

| 動作 | 允許 | 其他 |
|---|---|---|
| GET 列表／單筆 | 所有登入者 | 未登入 401 |
| POST | admin、trader（`deps.require_writer`） | researcher 403 |
| PATCH | `require_writer` 且（建立者或 admin） | researcher 403；其他 trader 403 |
| DELETE | 不提供 | 405 |

- `symbol`：去空白、轉大寫、去掉 `-` `/`，沒有 `USDT` 結尾就補上；之後必須**完全相等**地存在於 `instruments` 表（任何狀態），否則 422 `unknown_symbol`。與 `services/instruments.resolve_symbol` 不同：那個函式在商品表為空時會放行、錯誤是 404；決策依契約一律 422。
- `report_id` 有值時必須存在，否則 422 `unknown_report`。不檢查報告的 symbol 是否與決策相同（晨報沒有 symbol，交易員也可能依 BTC 報告決定 ETH 部位）。
- POST 與 PATCH 的 body 都是 `extra="forbid"`：多送欄位回 422 `validation_error`。PATCH 只收 `status`、`outcome_note`、`review_at`、`invalidation`；`status` 不可為 null；其餘三個送 null 或空白字串代表清除。
- 建立者或 admin 都可以把 `status` 改成任一值（含 `invalidated`）。契約「admin 可把 status 改為 invalidated」解讀為：admin 即使不是建立者也能把錯誤紀錄標成失效，作為不提供刪除的替代；建立者本人也可以標記自己的論點失效。
- PATCH 一律更新 `updated_at`。

## 5. 列表查詢

`GET /api/decisions?symbol=&status=&mine=false&report_id=&limit=100`

- `symbol` 用同一套正規化（`btc` → `BTCUSDT`），不檢查商品表。
- `status` 必須是三個值之一，否則 422。
- `mine=true` 只列自己建立的。
- `report_id`（v0.13）只列連結到該報告的決策，須為正整數，否則 422；報告不存在時回空陣列，不回 404。可以和其他條件同時使用，條件之間都是 AND。
- `limit` 1–500，預設 100。
- 排序：`created_at` 新到舊，同時間再依 `id` 新到舊。

## 6. Migration

`1f8ab3823784`（down_revision `bc3cf3615401`）只新增 `decisions` 表與五個索引，不動既有表。`tests/test_decisions.py` 驗證：

- 空資料庫 `upgrade head` 後有 `decisions` 表，且 `alembic.autogenerate.compare_metadata` 對這張表沒有差異。
- 既有資料庫：先升到前一版並寫入使用者與商品，再 `upgrade head`，舊資料保留、可寫入決策；`downgrade` 回前一版會移除表且不影響其他資料，再升回 head 成功。

## 7. 已知限制

- 沒有分頁游標，只有 `limit`。
- `price_at_decision` 是建立當下的最新成交價，不是交易員實際成交價；之後也不能修改（PATCH 不收這個欄位）。
- 抓價失敗時 `price_at_decision` 永遠是 null，不會補抓。
- `report_outcome` 的起算價是**報告**快照的價格，不是決策的 `price_at_decision`；它評的是報告準不準，不是這筆決策的損益。
