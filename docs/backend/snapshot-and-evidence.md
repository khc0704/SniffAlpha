# 資料快照與證據（backend-core）

## 資料流
```
POST /api/snapshots ─► services/snapshot.py
   ├─ price_evidence   ← adapters/binance_spot（ticker/24hr、klines 1d×260、1h×721；非 BTC 另取 BTCUSDT ticker 與 1h×721）
   ├─ deriv_evidence   ← adapters/okx（funding、funding history×100、OI、OI history 1H×25 與 4H×43、多空比、taker、爆倉、mark、index）
   ├─ cross_evidence   ← adapters/coinbase（{BASE}-USD、USDT-USD）、adapters/okx（spot ticker）＋ Binance 最新價
   ├─ options_evidence ← adapters/deribit（DVOL 近 31 天 1h、book summary；僅 BTC / ETH，market 快照兩幣都抓）
   ├─ market_evidence  ← adapters/alternative_me、coingecko、defillama
   ├─ news_evidence    ← adapters/rss（五個 RSS，依 base 與幣名過濾）
   └─ portfolio_evidence ← positions 表 ＋ Binance ticker（算 pnl）
```
同一快照內的抓取都用 `asyncio.gather` 平行執行。每個 `*_evidence` 回傳 `EvidenceSet`（證據清單＋錯誤清單），最後合併存進 `snapshots` 表。

## 軟著陸
- 所有 HTTP 都走 `adapters/http.py::fetch`：httpx 單例（10 秒逾時、信任 `SSL_CERT_FILE`、跟隨轉址）、TTL 快取、同 key 併發去重。
- 失敗時：15 分鐘內有舊值就回舊值；否則丟 `SourceError`。
- 快照層用 `_safe()` 接住例外：該證據值設為 `null`、錯誤寫進 `Snapshot.errors`（`{"source","message"}`），快照本身永遠成功。
- 健康狀態（`/api/system/sources`）記錄每個來源最近一次呼叫的結果。RSS 只要有一個 feed 成功就記為 ok。

## 快取 TTL
| 資料 | TTL |
|---|---|
| Binance ticker | 10 秒 |
| Binance klines | 15m 20 秒、1h 30 秒、4h 60 秒、1d 120 秒 |
| Binance exchangeInfo | 1 小時 |
| OKX 資金費率、OI（含 `instId=ANY` 全市場批次） | 60 秒 |
| OKX 歷史／rubik 統計 | 5–10 分鐘 |
| Coinbase ticker | 15 秒 |
| Deribit（DVOL 31 天、book summary） | 5 分鐘 |
| alternative.me | 30 分鐘 |
| CoinGecko `/global`（keyless 限流） | 10 分鐘 |
| DefiLlama | 30 分鐘 |
| RSS | 5 分鐘 |

看板（`/api/market/board`）用 Binance 批次 ticker ＋ OKX `funding-rate?instId=ANY` 與 `open-interest?instType=SWAP` 全市場批次，所以不論觀察清單多長都只有三個請求。

## 已收盤日 K
日線指標只用已收盤的日 K：`closed_daily()` 丟掉「開盤時間 + 1 天 > 現在」的那一根（Binance 回傳的最後一根通常是當日未收 K）。適用 `ma20/50/200_1d`、`rsi14_1d`、`atr14_1d_pct`、`realized_vol_30d`、`high_30d`、`low_30d`、`trend_1d`、`volume_zscore_24h` 的歷史樣本；這些證據的 `as_of` 是最後一根已收 K 的收盤時間（例如 `...T23:59:59Z`），`meta.candles = "closed"`。

用即時價的證據：`price.last`、各報酬率、`dist_ma200_pct`（即時價對已收 K 的 MA200）、`pos_in_30d_range`（即時價在已收 K 30 日區間的位置，夾在 0–1）。`atr14_1d_pct` 的分母與 `trend_1d` 比較的價格都用最後一根已收 K 的收盤價，讓這兩個值在同一天內不會跳動。

## 計算規則
- 報酬率：`ret_1h/7d/30d` 用 1h K 線往回 1/168/720 根的收盤價；`ret_24h` 用 Binance `priceChangePercent`。
- 相對 BTC 強弱 `rs_btc_7d_pct`：本幣 `ret_7d` 與 BTC `ret_7d`（同樣以 BTCUSDT ticker 與 1h K 線計算）**各自四捨五入到 2 位後相減**，讀者可以用兩個報酬率驗算；BTC 本身為 `null`。`meta.btc_ret_7d_pct`、`meta.ret_7d_pct` 附上兩邊的值。BTCUSDT 的請求與 BTC 自己的價格證據共用快取 key，market 快照不會重複抓。
- 均線：已收盤日 K 收盤價的簡單均線。
- RSI(14)、ATR(14)：Wilder 平滑。
- 實現波動率：最近 30 個日對數報酬的樣本標準差 × √365。
- 成交額 z 分數：ticker 的 24h 成交額相對前 30 根「已收」日 K 成交額。
- 30 日區間：最近 30 根日 K 的最高／最低；位置 = (last − low) / (high − low)，夾在 0–1。
- 趨勢：`up` = 價 > MA20 > MA50 且 MA50 五日斜率 > 0；`down` 反之；其餘 `range`（規則寫在 `meta.rule`）。
- 資金費率：OKX 回傳的小數 ×100；週期由 `fundingTime` 與 `nextFundingTime` 推得（`meta.interval_hours`），年化 = 費率 × (24 / 週期) × 365。
- 7 日平均資金費率：近 7 日已結算的 `realizedRate` 平均。
- 資金費率 30 日百分位 `funding_rate_pctl_30d`：當期費率在近 30 日已結算費率中的 midrank 百分位 =（小於的筆數 + 0.5 × 相等的筆數）÷ 總筆數 × 100，取整數。用 midrank 是因為很多幣種的費率長期停在 0.01% 上限，用「小於等於」會把全部相等的情況算成 100。OKX 一次最多回 100 期：8 小時週期約 33 天；1 或 4 小時週期的幣種涵蓋不到 30 天。少於 10 期時為 `null`。`meta` 讓讀者判斷百分位可不可信：`samples`（用到的期數）、`ties`（與當期費率完全相同的期數；很多期都停在同一個值時，百分位只是 midrank 的中間值，參考價值低）、`coverage_days`（最舊一期距今天數，上限 30）。
- OI 24h 變化：OKX OI 歷史（1H）以幣計的 `oiCcy` 比較，避免價格漲跌混入（`meta.basis = coin`）。
- OI 7 日變化 `oi_change_7d_pct`：OKX OI 歷史 4H × 43 筆，最新一筆與 42 筆前（剛好 7 天）的 `oiCcy` 比較。1H 的 `limit` 上限是 100，涵蓋不到 7 天，所以改用 4H；代價是 `as_of` 最多落後 4 小時。`meta.compared_to` 是比較基準的時間。
- 主動買賣量比：最近 24 根 1H 的 buyVol 總和 ÷ sellVol 總和。
- 爆倉：OKX 公開爆倉單每頁最多 100 筆（`okx.LIQUIDATION_LIMIT`）。`okx.liquidations(base, since_ms)` 在整頁滿 100 筆且最早一筆仍在 24 小時內時，用 `after=<本頁最早一筆的 ts>` 往回翻頁（OKX 的 `after` 回傳早於該時間的資料，不含該毫秒），最多 3 頁（`okx.LIQUIDATION_MAX_PAGES`）；遇到不滿一頁或已超出 24 小時就停。取 24 小時內者，金額 = 張數 × ctVal × 破產價；`posSide=long` 計為多單爆倉。`meta.records` 是 24 小時內的筆數，`meta.coverage_from` 是所有頁中最早一筆的時間，`meta.truncated` 只在「3 頁都滿而且最早一筆仍在 24 小時內」時為 true，代表還有更早的爆倉沒拿到，金額只是下限。第 2、3 頁請求失敗時保留已取得的頁並標 `truncated=true`；第 1 頁失敗則整筆證據為 null。行情劇烈時 BTC 的 300 筆仍可能只涵蓋 2 小時左右（23:45 實測）。同一毫秒剛好跨頁的紀錄可能少算，影響可忽略。分頁請求走 OKX 公開端點限流（20 次／2 秒）與 120 秒快取。
- 基差：OKX 永續標記價 ÷ 現貨指數價 − 1。
- Coinbase 溢價（原始）`coinbase_premium_pct`：Coinbase `{BASE}-USD` 價 ÷ Binance `{BASE}USDT` 價 − 1，未扣 USDT/USD 匯差。
- USDT/USD `usdt_usd`：Coinbase `USDT-USD` ticker 的 `price`。
- 扣匯差溢價 `coinbase_premium_adj_pct`：Coinbase USD 價 ÷（Binance USDT 價 × `usdt_usd`）− 1。USDT 兌美元折價（< 1）時，Binance 的 USDT 報價在數字上偏高，原始溢價會偏負；扣匯差後這部分被抵銷。三個輸入值寫在 `meta`。
- 跨來源價格（契約 v0.12）：上面兩項溢價與 `okx_binance_spread_pct` 的各來源價格都用最佳買賣中價：Coinbase ticker `bid`/`ask`、OKX ticker `bidPx`/`askPx`、Binance `GET /api/v3/ticker/bookTicker`（`data-api.binance.vision`，快取 10 秒）。某一邊缺買賣價（或 bookTicker 失敗）時退回最新成交價（Coinbase `price`、OKX `last`、Binance 24hr ticker 的 `lastPrice`）。`meta.price_basis` 兩邊都是中價才是 `"mid"`，否則 `"last"`；`meta.as_of_gap_s` 是兩個來源回應的抓取時間差（秒，一位小數），取自 `adapters/http.py::fetched_at`（快取項目的寫入時間，所以命中快取時反映的是資料實際取得的時間）。Binance 退回成交價時沒有對應的抓取時間，`as_of_gap_s` 為 null。`cross.usdt_usd` 是單一來源，維持成交價、沒有 `as_of_gap_s`。
- DVOL：Deribit `get_volatility_index_data` 近 31 天、1 小時解析度（約 744 點，一次回完），`options.dvol` 取最新一根收盤值。
- DVOL 24h 變化 `dvol_change_24h`：最新一根與剛好 24 小時前那一根（以時間戳對齊）的收盤值，各自四捨五入到 2 位後相減，單位是指數點。找不到 24 小時前的點時為 `null`。
- DVOL 30 日百分位 `dvol_pctl_30d`：最新值在近 30 天（約 720 個小時點）收盤值中的 midrank 百分位，取整數；少於 480 點時為 `null`。
- Put/Call OI 比：Deribit 全部到期日 put OI 總和 ÷ call OI 總和。
- 穩定幣：DefiLlama `stablecoincharts/all` 最新一日 `totalCirculatingUSD` 各錨定幣別加總；7 日變化與 7 天前比較。
- 持倉：同 base 的多筆持倉以帶正負號權重合併；`pnl_pct` 只用有進場價的部位、以權重加權，未含槓桿。

## 四捨五入（報告檢查器依此比對）
| 類型 | 規則 |
|---|---|
| 價格（USDT） | 6 位有效數字 |
| 報酬率、距離、波動率、ATR% | 2 位小數 |
| 資金費率、7 日平均、基差、跨所價差、Coinbase 溢價（原始與扣匯差） | 4 位小數 |
| USDT/USD | 6 位有效數字 |
| 百分位（資金費率、DVOL） | 整數（JSON 為 `48.0`） |
| DVOL、DVOL 24h 變化、相對 BTC 強弱 | 2 位小數 |
| 年化資金費率 | 2 位小數 |
| ratio | 2–3 位小數 |
| RSI | 1 位小數 |
| 金額（USD/USDT 成交額、OI、市值、爆倉） | 整數 |

## 新聞
- 五個 RSS 平行抓取，依標題去重、新到舊排序；以 base 代號（區分大小寫）與幣名對照表（`adapters/rss.py::COIN_NAMES`，不分大小寫）過濾標題＋摘要。
- `news.item_N` 的 label 為「新聞 N（媒體名）」，`meta` 含 `url`、`source`（媒體顯示名）、`published_at`、`summary`。

## market 快照
`market` 快照的 BTC / ETH 的 price、deriv、cross、options 證據 id 都加小寫前綴（`btc.price.ret_24h`、`eth.deriv.oi_change_7d_pct`、`eth.price.rs_btc_7d_pct`、`btc.cross.coinbase_premium_adj_pct`、`eth.options.dvol_pctl_30d`；`btc.price.rs_btc_7d_pct` 為 `null`），`group` 不變（仍是 `price` / `deriv` / `cross` / `options`），所以 skill 的 `evidence_groups` 篩選照樣有效；`label` 前面加上幣名、`meta.base` 標示幣種。`btc.cross.usdt_usd` 與 `eth.cross.usdt_usd` 是同一個 Coinbase USDT-USD 報價（共用快取），各自保留是為了讓每個幣的扣匯差溢價都能在同前綴內追溯。

抓取順序：market、兩幣的 price／deriv／options、news、portfolio 先平行抓；cross 需要 Binance 最新價，等 price 完成後兩幣再平行抓。
