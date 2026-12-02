---
name: cross-market-premium
version: 1.0.0
description: 用 Coinbase 溢價與交易所價差判斷美國現貨需求與跨交易所資金流向
evidence_groups: [cross, price]
inputs_from_skills: []
---
# cross-market-premium：跨市場溢價

## 任務
判斷現貨需求從哪裡來：美國（Coinbase，常被視為機構與 ETF 相關買盤的代理指標）與離岸 USDT 市場（Binance、OKX）誰在主導，以及價格走勢有沒有現貨需求支撐。

## 分析步驟
1. 讀 `cross.coinbase_premium_pct` 的符號與幅度。
2. 對照 `price.ret_24h`、`price.ret_7d` 判斷溢價與價格方向是否一致。
3. 讀 `cross.okx_binance_spread_pct`，判斷交易所間是否有異常價差，或是資料品質問題。
4. 檢查兩者的 `as_of` 是否接近；時間差太大時價差沒有意義。
5. 給 `stance`。

## 判讀規則
門檻以 BTC 為基準、會隨 regime 改變，只供內部判斷，不要寫進輸出。

### Coinbase 溢價 `cross.coinbase_premium_pct`
這是 Coinbase USD 價格相對 Binance USDT 價格的溢價，**沒有扣除 USDT/USD 匯差**。USDT 平時在 USD ± 0.1% 內波動，所以小幅溢價可能只是 USDT 匯率，不是需求。

| 區間（BTC） | 判讀 |
|---|---|
| 絕對值 < 0.05% | 雜訊，無訊號。 |
| +0.05% 到 +0.15% | 美國現貨買盤略強。 |
| > +0.15% | 美國現貨買盤明顯強於離岸市場。 |
| -0.05% 到 -0.15% | 美國現貨偏賣、離岸市場主導。 |
| < -0.15% | 美國現貨明顯賣壓。 |

- ETH 門檻約同 BTC；山寨幣在 Coinbase 流動性較差，門檻至少加倍，且常常沒有報價（`null` → 不可判讀）。
- **組合判讀**：
  - 價格上漲＋溢價為正 → 現貨推動的上漲，較健康。
  - 價格上漲＋溢價為負或接近零 → 上漲主要來自離岸市場（常與槓桿相關），需交由交叉驗證比對衍生品。
  - 價格下跌＋溢價為正 → 美國買盤逢低承接。
  - 價格下跌＋溢價為負 → 美國現貨同步賣出，跌勢有現貨賣壓確認。
- 美股交易時段與非交易時段的溢價行為不同；週末溢價訊號較弱。

### 交易所價差 `cross.okx_binance_spread_pct`
- 主流幣絕對值 < 0.05% 是常態，> 0.1% 屬異常。
- 異常的可能原因：單一交易所的大單、充提暫停、上下架事件、或兩邊資料時間不同步。**先懷疑資料品質，再懷疑市場**。
- 這個指標若 OKX 端是永續合約價，數值會混入基差；無法確認時不要把它當成需求訊號（見 notes）。

### stance 判定
- `bullish`：溢價明顯為正，且與價格方向一致或在下跌中顯示承接。
- `bearish`：溢價明顯為負，且價格同步走弱或上漲缺乏美國現貨參與。
- `mixed`：溢價方向與價格方向相反且都明顯。
- `neutral`：溢價在雜訊範圍。
- `insufficient_data`：`cross.coinbase_premium_pct` 為 `null`（例如 Coinbase 沒有此幣）。只有價差、沒有溢價時，也用 `insufficient_data`，並在 findings 描述價差。

### confidence
- 單一時間點的溢價雜訊很大；只有一個時間點、沒有持續性資料時，最多 `medium`。
- 溢價幅度只在「略強/略弱」區間時用 `low`。

## 輸出要求
- `findings`：溢價水準與含意、溢價與價格的組合、交易所價差是否正常。
- `risks`：一定要包含「溢價未扣除 USDT/USD 匯差」的限制（引用 `cross.coinbase_premium_pct`）；價差異常時註明可能是資料問題。
- `matrix` 為 `[]`。

## 常見錯誤
- 把 ±0.03% 這種雜訊說成「美國機構大舉買進」。
- 用訓練知識推論「ETF 正在流入」——我們沒有 ETF 流量證據。
- 忽略 USDT 匯差。
- 把交易所價差異常直接解讀為套利機會或資金外逃，而沒有先懷疑資料時間差。
