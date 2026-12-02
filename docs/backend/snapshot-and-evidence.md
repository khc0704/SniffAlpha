# 資料快照與證據（backend-core）

## 資料流
```
POST /api/snapshots ─► services/snapshot.py
   ├─ price_evidence   ← adapters/binance_spot（ticker/24hr、klines 1d×260、1h×721）
   ├─ deriv_evidence   ← adapters/okx（funding、funding history、OI、OI history、多空比、taker、爆倉、mark、index）
   ├─ cross_evidence   ← adapters/coinbase、adapters/okx（spot ticker）＋ Binance 最新價
   ├─ options_evidence ← adapters/deribit（僅 BTC / ETH）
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
| Deribit | 5 分鐘 |
| alternative.me | 30 分鐘 |
| CoinGecko `/global`（keyless 限流） | 10 分鐘 |
| DefiLlama | 30 分鐘 |
| RSS | 5 分鐘 |

看板（`/api/market/board`）用 Binance 批次 ticker ＋ OKX `funding-rate?instId=ANY` 與 `open-interest?instType=SWAP` 全市場批次，所以不論觀察清單多長都只有三個請求。

## 計算規則
- 報酬率：`ret_1h/7d/30d` 用 1h K 線往回 1/168/720 根的收盤價；`ret_24h` 用 Binance `priceChangePercent`。
- 均線：日線收盤（含當日未收 K）的簡單均線。
- RSI(14)、ATR(14)：Wilder 平滑。
- 實現波動率：最近 30 個日對數報酬的樣本標準差 × √365。
- 成交額 z 分數：ticker 的 24h 成交額相對前 30 根「已收」日 K 成交額。
- 30 日區間：最近 30 根日 K 的最高／最低；位置 = (last − low) / (high − low)，夾在 0–1。
- 趨勢：`up` = 價 > MA20 > MA50 且 MA50 五日斜率 > 0；`down` 反之；其餘 `range`（規則寫在 `meta.rule`）。
- 資金費率：OKX 回傳的小數 ×100；週期由 `fundingTime` 與 `nextFundingTime` 推得（`meta.interval_hours`），年化 = 費率 × (24 / 週期) × 365。
- 7 日平均資金費率：近 7 日已結算的 `realizedRate` 平均。
- OI 24h 變化：OKX OI 歷史（1H）以幣計的 `oiCcy` 比較，避免價格漲跌混入（`meta.basis = coin`）。
- 主動買賣量比：最近 24 根 1H 的 buyVol 總和 ÷ sellVol 總和。
- 爆倉：OKX 公開爆倉單只回最近部分紀錄，取 24 小時內者，金額 = 張數 × ctVal × 破產價；`posSide=long` 計為多單爆倉。`meta.records`、`meta.coverage_from` 說明涵蓋範圍。
- 基差：OKX 永續標記價 ÷ 現貨指數價 − 1。
- Coinbase 溢價：Coinbase `{BASE}-USD` 價 ÷ Binance `{BASE}USDT` 價 − 1（未扣 USDT/USD 匯差）。
- Put/Call OI 比：Deribit 全部到期日 put OI 總和 ÷ call OI 總和。
- 穩定幣：DefiLlama `stablecoincharts/all` 最新一日 `totalCirculatingUSD` 各錨定幣別加總；7 日變化與 7 天前比較。
- 持倉：同 base 的多筆持倉以帶正負號權重合併；`pnl_pct` 只用有進場價的部位、以權重加權，未含槓桿。

## 四捨五入（報告檢查器依此比對）
| 類型 | 規則 |
|---|---|
| 價格（USDT） | 6 位有效數字 |
| 報酬率、距離、波動率、ATR% | 2 位小數 |
| 資金費率、7 日平均、基差、跨所價差 | 4 位小數 |
| 年化資金費率 | 2 位小數 |
| ratio | 2–3 位小數 |
| RSI | 1 位小數 |
| 金額（USD/USDT 成交額、OI、市值、爆倉） | 整數 |

## 新聞
- 五個 RSS 平行抓取，依標題去重、新到舊排序；以 base 代號（區分大小寫）與幣名對照表（`adapters/rss.py::COIN_NAMES`，不分大小寫）過濾標題＋摘要。
- `news.item_N` 的 label 為「新聞 N（媒體名）」，`meta` 含 `url`、`source`（媒體顯示名）、`published_at`、`summary`。

## market 快照
`market` 快照的 BTC / ETH price 與 deriv 證據 id 加小寫前綴（`btc.price.ret_24h`），`group` 不變（仍是 `price` / `deriv`），所以 skill 的 `evidence_groups` 篩選照樣有效；`label` 前面加上幣名、`meta.base` 標示幣種。
