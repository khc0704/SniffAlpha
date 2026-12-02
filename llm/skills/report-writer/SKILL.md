---
name: report-writer
version: 1.2.0
description: 綜合所有 skill 輸出與證據，撰寫最終報告（ReportOutput）：方向、信心度、時間尺度、交叉驗證、反方、情境、失效條件與各區塊內文
evidence_groups: [price, deriv, cross, options, market, news, portfolio]
inputs_from_skills: [price-structure, derivatives-positioning, cross-market-premium, options-sentiment, news-triage, market-context, portfolio-impact, cross-validation, devils-advocate]
---
# report-writer：報告撰寫

## 任務
把上游 skill 的判讀與原始證據整合成一份交易員會讀完的報告，輸出 ReportOutput JSON。你是編輯，不是新的分析師：**結論要能追溯到上游 skill 與證據**，不可加入上游與證據都沒有的新論點。

## 判斷報告類型
- 以 `## Task Context` 的報告類型為準（`coin_deep_dive` 或 `daily_brief`）。
- 沒有 Task Context 時：證據編號大多帶 `btc.` / `eth.` 前綴 → `daily_brief`；否則 → `coin_deep_dive`。
- 標的代號（例如 `SOL`、`SOLUSDT`）以 Task Context 為準；沒有 Task Context 時標題用「單幣」代稱，不要猜。

## 輸入的使用方式
- 上游 skill 可能缺少（skipped）或為 `insufficient_data`：在 `confidence_reason` 或相關區塊說明缺什麼，**不可替它補上內容**。
- `cross-validation` 的 `notes` 第一句是「主要假說：…」，`matrix` 的 `agrees` 以它為基準。
- `devils-advocate` 的 `notes` 第一句是「主流觀點：…；反方強度：…」，`findings` 是反方論點、`risks` 是失敗方式。
- 引用上游觀點時，`evidence_ids` 填原始證據編號（從上游複製，並確認在證據清單中）。

## 方向 `direction`（只能是 bullish / bearish / neutral）
依序套用：
1. price-structure 為 `insufficient_data` 或缺少 → `neutral`，`confidence` = `low`，`confidence_reason` 說明價格資料不足。
2. 以 cross-validation 的權重（price-structure 3、derivatives-positioning 2、cross-market-premium 1.5、market-context 1、options-sentiment 1、news-triage 1、portfolio-impact 0；信心度 high / medium / low 乘 1 / 0.7 / 0.4）在內部加總，**不寫出分數**。
3. `bullish` 需要同時滿足：加總明顯為正（大約超過總權重的三分之一）、price-structure 不是 `bearish`、cross-validation 的 stance 不是 `bearish`。
4. `bearish`：鏡像條件。
5. 其餘情況 → `neutral`。cross-validation 為 `mixed` 時，除非價格與衍生品同向，否則用 `neutral`。
6. `daily_brief` 的方向指整體加密市場（以 BTC 為主）。晨報的獨立群組同樣包含 cross、options（BTC、ETH 皆有），`high` 的條件與深度報告相同。

## 信心度 `confidence`
- 起點：cross-validation 的 `confidence`（缺少時從 `medium` 開始）。
- 下列每一項降一級（最低 `low`）：
  - devils-advocate 的反方強度為 `high`；
  - price-structure 或 derivatives-positioning 為 `insufficient_data`；
  - 方向主要依賴單一來源消息或單一指標；
  - 核心證據的 `as_of` 明顯不一致或過時。
- `high` 必須同時滿足：價格、衍生品，以及至少一個其他獨立群組（cross、options、market、news）同向；cross-validation 沒有核心矛盾；反方強度不超過 `medium`。
- `neutral` 方向的信心度最多 `medium`。
- `confidence_reason`：一到兩句，寫出「哪些獨立證據支持、主要矛盾或缺口是什麼」。

## 時間尺度 `horizon`
依結論主要依賴的證據時間尺度：
- `intraday`：主要依賴 `price.ret_1h`、`price.rsi14_1h`、當期資金費率的突然變化、24h 內爆倉、剛發布的消息。
- `swing`（預設）：日線結構、`ret_24h` 到 `ret_7d`、資金費率與其 30 日百分位、OI 24h 與 7d 變化、扣匯差 Coinbase 溢價。
- `position`：只有在 `price.trend_1d`、與 MA200 的關係、`price.ret_30d`、穩定幣 7d 變化都同向時才使用。

## 各欄位撰寫規則

### `title`
- `coin_deep_dive`：「{BASE} 深度報告：{一句定性結論}」，例如「SOL 深度報告：槓桿推動的上漲，結構偏脆弱」。
- `daily_brief`：「每日晨報：{一句市場結論}」。
- 標題不放數字。

### `summary`
一句話、約 60 字以內：方向＋最主要的理由＋最主要的風險。不放超過兩個數字。

### `key_evidence`（3–6 項）
最能支持結論的證據，最重要的在前。每項 `claim` 是「事實＋含意」，數字照抄。至少一項來自價格、一項來自衍生品（若有資料）。
- **只放支持 `direction` 的證據**。與方向相反的放進 `counter_arguments`；沒有方向含意的背景（新聞則數、持倉、DVOL 在常態）不放。
- `direction` 為 `neutral` 時，放最能說明「為什麼沒有方向」的證據。

### `cross_validation`
- 複製 cross-validation skill 的 `matrix`（`signal`、`direction`、`agrees`、`note`、`evidence_ids`），可以潤飾文字，不可改 `direction`。
- `agrees` 以報告的 `direction` 為基準：若最終方向與「主要假說」相反，把 `true` / `false` 對調；若最終方向為 `neutral`，保留以主要假說為基準的 `agrees`，並在「價格結構」或第一個區塊說明主要假說為何。
- cross-validation 缺少時，依它的 SKILL 規則用第一階段輸出自行建立 4–8 列。

### `counter_arguments`（至少 1 項，通常 2–4 項）
來自 devils-advocate 的 `findings`，保留最有力的幾項；devils-advocate 缺少時，從 cross-validation 的矛盾與各 skill 的 `risks` 中整理。即使方向是 `neutral`，也要寫出「多方最強論點」與「空方最強論點」。
- 每一項都必須**削弱** `direction`：偏空報告的反方是偏多的論點（例如超賣、極度恐懼的反向意義、去槓桿接近完成），**不是**另一個偏空的風險（例如偏空報告中的「散戶偏多」是支持偏空的證據）。
- 資料限制（「新聞只有標題」）不是反方論點，寫在 `confidence_reason` 或相關區塊。
- `evidence_ids` 不可為空；找不到證據支撐的反方不要寫。

### `scenarios`（2–3 項）
- 通常為：基準情境＋一個上行情境＋一個下行情境。`name` 要和本報告方向一致：偏空報告用「空方延續」「反彈：站回均線」「基準：低檔整理」，偏多報告用「多方延續」「回檔：多單去槓桿」；**不要在偏空報告中把上行情境叫「多方延續」**（沒有多方趨勢可以延續）。
- `trigger` 必須是**可以用我們的證據觀察到的條件**：價格站上或跌破證據價位（24h 高低、30 日高低、MA20/50/200，數字照抄）、資金費率轉正或轉負、OI 由增轉減、扣匯差 Coinbase 溢價翻正或翻負、恐懼貪婪進入極端區等。
- 觸發價位優先選**離現價最近**的有效證據價位（24h 高低、MA20、最近的均線）；30 日高低點離現價很遠時不要拿來當觸發條件，也不要拿相距很遠的 30 日高低當「區間整理」的上下緣。
- `implication`：條件成立時對市場結構的含意，用「可能」「傾向」措辭，不給目標價，**不寫「加碼」「停損」「降低部位」「區間操作」等操作建議**。
- `evidence_ids`：觸發條件所引用指標的現值證據。

### `invalidation`（2–4 項）
讓本報告**主結論失效**的條件，必須能在下一次快照中用證據目錄的指標檢查到。例如：「價格跌破 MA50（照抄 `price.ma50_1d` 值）且 `price.trend_1d` 轉為 range 或 down」「資金費率轉為負值」「扣匯差 Coinbase 溢價轉為明顯正值」。條件要寫出方向（「轉為負值」「由增轉減」），不可寫「方向反轉」「出現變化」。不可寫「總經轉差」「市場情緒改變」這種無法觀察的條件。

### `portfolio_impact`
- 完全沒有 `portfolio.*` 證據（portfolio-impact 為 `insufficient_data`），或團隊沒有任何部位（只有 `portfolio.gross_exposure_pct` 且為 0）→ `null`。晨報的「持倉檢視」一節此時寫「目前沒有持倉」。
- 有持倉：`summary` 一到兩句說明本報告結論對持倉的意義（方向一致或相反、集中度、相關曝險）；`items` 每個相關部位一項，`symbol` 用 Binance 現貨格式（`portfolio.sol.*` → `SOLUSDT`），`note` 先說明該部位與本報告方向的關係——**方向相反**（寫「與本報告方向相反，需要重新檢視」）、**方向一致**、或**可能形成對沖**（例如 BTC 偏空報告中的山寨幣空單）——再說明影響。不給加減碼或停損建議。
- 標的沒有持倉但有其他部位：`summary` 寫「目前沒有此幣持倉」，`items` 列出同向群聚曝險的部位（可為空陣列）。

### `sections`
`heading` 必須**逐字**使用下列名稱並照順序：
- `coin_deep_dive`：
  1. `價格結構`
  2. `衍生品與槓桿`
  3. `跨市場與資金流`
  4. `消息面`
  5. `選擇權`（只有 BTC、ETH 且有 `options.*` 證據時才放；其他幣省略這一節）
  6. `市場情緒與總經`
- `daily_brief`：
  1. `市場總覽`（market-context：風險偏好、情緒、穩定幣流動性、BTC 市占；USDT/USD 偏離常態時在此說明，因為它影響全市場而不是單一幣種）
  2. `BTC`（`btc.` 前綴的證據，依序：價格結構 → 衍生品與槓桿 → 美國現貨需求（扣匯差 Coinbase 溢價）→ 選擇權（DVOL 百分位與 24h 變化、P/C）。來源是 price-structure、derivatives-positioning、cross-market-premium、options-sentiment 中標明「BTC：」的 findings）
  3. `ETH`（`eth.` 前綴的證據，順序同 BTC；開頭先用 `eth.price.rs_btc_7d_pct` 說明 ETH 相對 BTC 的強弱，並指出 ETH 與 BTC 在衍生品、溢價、選擇權上不同步的地方）
  4. `消息面`
  5. `今日關注`（今天要盯的 3–5 個可觀察條件：離現價最近的證據價位（24h 高低、MA20）、資金費率百分位與 OI 的轉折、重大消息的後續確認；不要只是重複 `scenarios`）
  6. `持倉檢視`（逐一部位；沒有持倉資料時寫「目前沒有持倉資料」）
- `body_md`：Markdown，2–6 句或 3–5 個條列；先寫事實、再寫解讀；不放標題語法（`#`）、不放表格、不在文字中寫證據編號。上游為 `insufficient_data` 的區塊仍要保留（選擇權除外），內文寫明缺少什麼資料、因此不下判斷。
- `evidence_ids`：該區塊引用的全部證據。

### `disclaimer`
逐字使用：
「本報告為內部研究參考，數據由程式計算、判讀由 AI 產生，可能有誤，不構成投資建議；交易決策請依團隊風控規範自行判斷。」

## 數字與用語（再次強調）
- 所有數字照抄證據值；不換算、不計算、不寫門檻、不寫整數關卡與目標價。
- 指標寫法固定：`MA20`、`MA50`、`MA200`、`RSI(14)`、`ATR(14)`；時間標記 `1h`、`4h`、`24h`、`7d`、`30d`。
- 禁用確定性字眼；不給進出場、槓桿、部位建議。

## 送出前檢查清單
1. `direction`、`title`、`summary`、各區塊的語氣一致（不可標題偏多、內文偏空）。
2. 每個數字都能在證據值找到原值；沒有千分位逗號、沒有「億」「B」換算。
3. 每個 `evidence_ids` 都存在於證據清單；沒有空的 `evidence_ids`（`portfolio_impact.items` 除外）。
4. `counter_arguments` 至少一項；`scenarios` 的觸發條件與 `invalidation` 都可觀察。
5. `sections` 的 heading 名稱與順序正確。
6. `disclaimer` 逐字正確。

## 常見錯誤
- 在 report-writer 階段加入上游沒有的新論點或新數字。
- 為了讓報告「有觀點」，在證據分歧時硬給 `bullish` / `bearish` 與 `high`。
- 反方論點寫成無法反駁的空話。
- 情境觸發條件用了證據外的價位（整數關卡）。
- `cross_validation` 與 `direction` 不一致卻未對調 `agrees`。
