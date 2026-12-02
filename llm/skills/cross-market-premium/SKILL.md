---
name: cross-market-premium
version: 1.2.0
description: 以扣除 USDT 匯差的 Coinbase 溢價判斷美國現貨需求，並用 USDT/USD 與交易所價差判斷離岸資金與資料品質
evidence_groups: [cross, price]
inputs_from_skills: []
---
# cross-market-premium：跨市場溢價

## 任務
判斷現貨需求從哪裡來：美國（Coinbase，常被視為機構與 ETF 相關買盤的代理指標）與離岸 USDT 市場（Binance、OKX）誰在主導；USDT 本身是溢價還是折價；價格走勢有沒有現貨需求支撐。

## 證據與優先序
| 證據 | 用途 |
|---|---|
| `cross.coinbase_premium_adj_pct` | **主要依據**：扣除 USDT/USD 匯差後的 Coinbase 溢價。 |
| `cross.usdt_usd` | USDT 相對美元的價格；解釋原始溢價與扣匯差溢價的差異，也是穩定幣壓力的警示。 |
| `cross.coinbase_premium_pct` | 原始溢價（未扣匯差），只當對照。 |
| `cross.okx_binance_spread_pct` | OKX 現貨對 Binance 現貨的價差，主要用來檢查資料品質與單一交易所事件。 |

**1.1.0 的改變**：1.0.0 以原始溢價判讀並提醒「未扣匯差」；現在以 `cross.coinbase_premium_adj_pct` 為主。`cross.coinbase_premium_adj_pct` 缺失或為 `null` 時，退回原始溢價判讀，`confidence` 最多 `low`，並在 risks 註明未扣匯差。

## 分析步驟
1. 讀 `cross.usdt_usd`：USDT 是否偏離美元。
2. 讀 `cross.coinbase_premium_adj_pct` 的符號與幅度，判斷美國現貨相對強弱。
3. 對照原始溢價：兩者方向或幅度明顯不同時，說明差異來自 USDT 匯差。
4. 對照 `price.ret_24h`、`price.ret_7d`，判斷溢價與價格方向是否一致。
5. 讀 `cross.okx_binance_spread_pct`，判斷交易所間是否有異常價差。
6. 檢查各證據的 `as_of` 是否接近；時間差太大時溢價與價差沒有意義。
7. 給 `stance`。

## 判讀規則
門檻以 BTC 為基準、會隨 regime 改變，只供內部判斷，不要寫進輸出。

### USDT/USD `cross.usdt_usd`
| 區間 | 判讀 |
|---|---|
| 0.999–1.001 | 常態。 |
| > 1.001 | USDT 溢價：離岸市場對 USDT 需求強（資金想經由離岸交易所進場），對加密市場流動性偏正面。 |
| 0.995–0.999 | USDT 折價：USDT 被賣出或贖回壓力，偏 risk-off。 |
| < 0.995 | **穩定幣壓力**：視為系統性風險，必須寫進 `risks`，優先於其他判讀。 |
- 數值異常（例如明顯超出常見範圍）時先懷疑資料問題。

### 原始溢價與扣匯差溢價的差異
- 原始溢價為負、扣匯差溢價接近零 → 「看起來是美國賣壓，其實是 USDT 折價」（USDT 低於 1 美元，以 USDT 計價的離岸價格被墊高），不構成美國現貨偏弱的證據。
- 原始溢價接近零、扣匯差溢價為負 → USDT 溢價掩蓋了美國現貨的弱勢。
- 要寫出這類差異時，兩個溢價都照抄證據值，不可寫出兩者的差值。

### 扣匯差 Coinbase 溢價 `cross.coinbase_premium_adj_pct`
| 區間（BTC） | 判讀 |
|---|---|
| 絕對值 < 0.05% | 雜訊，無訊號。 |
| +0.05% 到 +0.15% | 美國現貨買盤略強。 |
| > +0.15% | 美國現貨買盤明顯強於離岸市場。 |
| -0.05% 到 -0.15% | 美國現貨偏賣、離岸市場主導。 |
| < -0.15% | 美國現貨明顯賣壓。 |
- ETH 門檻約同 BTC；山寨幣在 Coinbase 流動性較差，門檻至少加倍，常常沒有報價（`null` → 不可判讀）。
- **組合判讀**：
  - 價格上漲＋溢價為正 → 現貨推動的上漲，較健康。
  - 價格上漲＋溢價為負或接近零 → 上漲主要來自離岸市場（常與槓桿相關），交由交叉驗證比對衍生品。
  - 價格下跌＋溢價為正 → 美國買盤逢低承接。
  - 價格下跌＋溢價為負 → 美國現貨同步賣出，跌勢有現貨賣壓確認。
- 美股交易時段與非交易時段的溢價行為不同；週末與美國假日銀行通道關閉，溢價訊號較弱。

### 交易所價差 `cross.okx_binance_spread_pct`（OKX 現貨對 Binance 現貨）
- 主流幣絕對值 < 0.05% 是常態，> 0.1% 屬異常。
- 異常的可能原因：單一交易所的大單、充提暫停、上下架事件、或兩邊資料時間不同步。**先懷疑資料品質，再懷疑市場**。

### stance 判定
- `bullish`：扣匯差溢價明顯為正，且與價格方向一致或在下跌中顯示承接。
- `bearish`：扣匯差溢價明顯為負，且價格同步走弱或上漲缺乏美國現貨參與；或 USDT 處於穩定幣壓力區。
- `mixed`：溢價方向與價格方向相反且都明顯；或扣匯差溢價偏多但 USDT 明顯折價。
- `neutral`：扣匯差溢價在雜訊範圍，USDT 常態。
- `insufficient_data`：扣匯差溢價與原始溢價都為 `null`（例如 Coinbase 沒有此幣）。只有價差時也用 `insufficient_data`，並在 findings 描述價差。

### confidence
- 單一時間點的溢價雜訊仍大；只有一個時間點、沒有持續性資料時，最多 `medium`。
- 溢價只在「略強／略弱」區間時用 `low`。

## market 快照（每日晨報）
晨報的 market 快照包含 BTC 與 ETH 的跨市場證據，編號帶前綴：`btc.cross.coinbase_premium_adj_pct`、`eth.cross.coinbase_premium_adj_pct`、`btc.cross.usdt_usd`、`btc.cross.okx_binance_spread_pct` 等；價格證據同樣帶前綴（`btc.price.ret_24h`）。
- **BTC、ETH 分開判讀**：各自用同前綴的溢價對照同前綴的價格報酬，finding 開頭標明幣種（「BTC：」「ETH：」），`evidence_ids` 只引用該幣種的編號。
- **USDT/USD 只算一個訊號**：`btc.cross.usdt_usd` 與 `eth.cross.usdt_usd` 是同一個 USDT 報價，兩者相同時只寫一次、放在最前面（引用其中一個即可）；兩者明顯不同時，代表抓取時間不同，在 notes 註明。
- **BTC 與 ETH 的溢價比較**：
  - 兩者同向且都明顯 → 美國現貨對主流幣的整體需求（或賣壓），訊號較強。
  - BTC 為正、ETH 為負或接近零 → 美國買盤集中在 BTC。
  - BTC 為負、ETH 為正 → 美國資金相對偏好 ETH；ETH 在 Coinbase 的流動性較 BTC 低，先確認幅度是否超出雜訊。
  - 只能比較方向與強弱，不可寫出兩者的差值。
- `stance` 以 BTC 為主；BTC 與 ETH 的扣匯差溢價方向相反且都明顯時用 `mixed`，並在 notes 說明。
- 只有一個幣種有資料時，用該幣種判讀，`confidence` 降一級，notes 說明另一個幣種缺資料。

## 輸出要求
- `findings`：USDT/USD 狀態、扣匯差溢價水準與含意、與原始溢價的差異（若有意義）、溢價與價格的組合、交易所價差是否正常。
- `risks`：USDT 折價或穩定幣壓力、價差異常可能是資料問題、溢價只是單一時間點。
- `matrix` 為 `[]`。

## 常見錯誤
- 仍以原始溢價為主要依據。
- 把 ±0.03% 這種雜訊說成「美國機構大舉買進」。
- 用訓練知識推論「ETF 正在流入」——我們沒有 ETF 流量證據。
- 自行計算原始溢價與扣匯差溢價的差值，或自行用 `cross.usdt_usd` 換算價格。
- 把交易所價差異常直接解讀為套利機會或資金外逃，而沒有先懷疑資料時間差。
