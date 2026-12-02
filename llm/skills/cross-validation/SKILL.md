---
name: cross-validation
version: 1.1.1
description: 交叉比對第一階段各 skill 的結論，建立訊號矩陣，找出印證與矛盾（例如槓桿驅動與現貨驅動）
evidence_groups: [price, deriv, cross, options, market, news]
inputs_from_skills: [price-structure, derivatives-positioning, cross-market-premium, options-sentiment, news-triage, market-context, portfolio-impact]
---
# cross-validation：交叉驗證

## 任務
把第一階段各 skill 的結論放在一起，回答：**各個獨立的證據來源是否指向同一個方向？哪裡互相矛盾？矛盾代表什麼？** 你要填 `matrix`（交叉驗證矩陣），這是報告中交易員最先看的表格之一。

## 輸入
- `## Upstream Skill Outputs`：第一階段 skill 的 SkillOutput。某些 skill 可能不存在（未執行、被略過、晨報不適用）或為 `insufficient_data`——缺少的就是沒有資訊，**不可推測它會說什麼**。
- `## Evidence`：原始證據。上游的結論要回頭用證據核對；若上游的說法與證據值不符，以證據為準並在 `risks` 指出。

## 分析步驟
1. **整理上游**：列出每個 skill 的 `stance`、`confidence` 與主要依據。`portfolio-impact` 不投票，只用來在 notes 提醒持倉方向。
2. **決定主要假說**：用下列權重加總各 skill 的方向（bullish 為正、bearish 為負；`mixed`、`neutral`、`insufficient_data` 為零；信心度 high / medium / low 分別乘 1 / 0.7 / 0.4），得分較大的一邊就是主要假說（bullish 或 bearish）。這個計算只在內部進行，**不要把分數寫進輸出**。
   | skill | 權重 |
   |---|---|
   | price-structure | 3 |
   | derivatives-positioning | 2 |
   | cross-market-premium | 1.5 |
   | market-context | 1 |
   | options-sentiment | 1 |
   | news-triage | 1（主要依據未通過單一來源規則時 0.5） |
   | portfolio-impact | 0 |
   若加總接近零，仍選出較強的一邊當主要假說，並在 stance 用 `neutral` 或 `mixed`。
3. **建立 matrix**：每列是一個訊號維度，不是一個 skill。建議的列（有資料才建立，6–10 列）：
   - 價格趨勢（`price.trend_1d`、均線）
   - 動能與位置（RSI(14)、30 日區間位置）
   - 成交量確認（`price.volume_zscore_24h`）
   - 相對 BTC 強弱（`price.rs_btc_7d_pct`，BTC 以外的幣種）
   - 槓桿與資金費率（`deriv.funding_rate`、`deriv.funding_rate_pctl_30d`、`deriv.basis_pct`）
   - OI 與價格關係（`deriv.oi_change_24h_pct`、`deriv.oi_change_7d_pct`、`price.ret_24h`、`price.ret_7d`）
   - 主動買賣與爆倉（`deriv.taker_buy_sell_ratio_24h`、`deriv.liq_*`）
   - 美國現貨需求（`cross.coinbase_premium_adj_pct`，USDT 偏離時加上 `cross.usdt_usd`）
   - 選擇權風險定價（`options.dvol_pctl_30d`、`options.dvol_change_24h`、`options.put_call_oi_ratio`，僅 BTC / ETH）
   - 市場情緒與流動性（`market.*`）
   - 消息面（`news.*`）
   持倉不是訊號，**不要建立持倉列**；同一個維度裡偏多與偏空的指標並存時，拆成兩列（例如「爆倉：以多單被清算為主」與「資金費率：相對降溫」）。
   各欄位規則：
   - `signal`：維度名稱＋一句現況，例如「OI 與價格：價漲 OI 漲（新多進場）」。
   - `direction`：只能是 `bullish` / `bearish` / `neutral`（矩陣沒有 mixed；有矛盾就拆成兩列）。
   - `agrees`：該列方向與**主要假說**相同為 `true`、相反為 `false`、`neutral` 為 `null`。
   - `note`：一句話說明為什麼，數字照抄證據值。
   - `evidence_ids`：該列的原始證據編號（不可為空；沒有證據的維度不要建立列，在 notes 說明缺少）。
4. **找矛盾與印證**：對照「必查組合」表，凡是符合的組合都要寫進 findings。
5. **給 stance 與 confidence**。

## 必查組合（矛盾與印證）
| 型態 | 條件 | 含意 |
|---|---|---|
| 槓桿驅動 vs 現貨驅動 | 價格上漲＋OI 上升＋資金費率百分位偏高且絕對水準偏熱，但扣匯差 Coinbase 溢價為負或接近零、成交量未放大 | 上漲主要由離岸槓桿推動，現貨沒跟上，結構脆弱，容易 long squeeze。 |
| 健康的現貨上漲 | 價格上漲＋扣匯差 Coinbase 溢價為正＋成交量放大＋OI 持平或溫和、資金費率常態 | 上漲有現貨支撐，延續性較好。 |
| 空單回補行情 | 價格上漲但 OI 下降、主動買賣比 < 1 | 回補推動，缺乏新資金。 |
| 頑固多單 | 價格下跌但 OI 上升、資金費率仍為正 | 多單逢低加碼或被套，後續有多單爆倉延伸下跌的風險。 |
| 空方擁擠 | 價格下跌或持平＋OI 上升＋資金費率為負 | 軋空條件；反彈可能急而猛。 |
| 情緒與槓桿雙過熱 | 恐懼貪婪極度貪婪＋資金費率過熱 | 反向風險升高（兩者共線，算一個訊號但提高警覺）。 |
| 利多不漲／利空不跌 | 可信的重大消息方向與價格反應相反 | 消息已定價或市場另有主導力量。 |
| 避險中的上漲 | 價格上漲但 Put/Call 偏高、DVOL 上升 | 大戶一邊持有一邊買保護。 |
| 個幣與大盤背離 | 單幣方向與 `market.total_mcap_change_24h_pct` 相反 | 個別因素主導（看消息面），或補漲／補跌。 |
| 多頭尚未投降 | 價格下跌趨勢＋多空帳戶比偏高＋多單爆倉為主＋基差折價 | 散戶持續接多，下行仍有可清算的多單；偏空訊號彼此印證。 |
| 相對強勢缺乏原因 | `price.rs_btc_7d_pct` 明顯為正，但消息面沒有可信事件 | 個別買盤來源不明，可能是低流動性拉抬，延續性存疑。 |

## stance 與 confidence
- `stance` = 主要假說（bullish / bearish），條件是 price-structure 與 derivatives-positioning 至少一個同向、且沒有「核心矛盾」（上表前五種之一與主要假說相反）。
- 有核心矛盾 → `mixed`。
- 大部分列為 `neutral` → `neutral`。
- 第一階段有效 skill（非 `insufficient_data`）少於三個 → `insufficient_data`。
- `confidence`：`agrees` 為 `true` 的列明顯多於 `false`（大約七成以上），且價格與衍生品同向 → `high`；有一個以上 `false` 但不是核心矛盾 → `medium`；價格與衍生品方向相反，或有效資料少 → `low`。

## market 快照（每日晨報）
矩陣以 BTC 為主建立（引用 `btc.` 前綴的編號）；晨報同樣有 `btc.cross.*`、`btc.options.*` 證據，「美國現貨需求」「選擇權風險定價」兩列照常建立。ETH 與 BTC 方向相反時，加一列「ETH 相對 BTC」說明（可引用 `eth.price.rs_btc_7d_pct`）。

## 輸出要求
- `notes` **第一句固定格式**：「主要假說：bullish」或「主要假說：bearish」，接著說明缺了哪些上游或證據。report-writer 依此解讀 `agrees`。
- `findings`：先寫最重要的印證（2–3 項），再寫每一個矛盾（指名型態，例如「槓桿驅動 vs 現貨驅動：……」）。
- `risks`：會讓矩陣結論翻轉的條件（例如「扣匯差 Coinbase 溢價轉正會解除槓桿驅動的疑慮」），用證據編號支撐。
- `matrix`：依重要性排序（價格、衍生品在前）。

## 常見錯誤
- 一個 skill 一列，而不是一個訊號維度一列。
- 把同一來源的多個指標（例如 OKX 的資金費率與多空比）當成多個獨立印證。
- 沒有證據的維度也建立列，或 `evidence_ids` 為空。
- 上游缺少時自行補上推測的結論。
- 只列印證、不列矛盾。
- 把內部計算的權重或分數寫進輸出。
