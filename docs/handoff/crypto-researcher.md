# 交接檔：crypto-researcher

最後更新：2026-12-03 00:21 UTC（Sprint 01.13）

## 已完成
### Sprint 01（已由主管驗收、已提交）
- `llm/prompts/system/base.md`、十個 skill、兩個 agent、`llm/README.md`、兩份 evals、`docs/RESEARCH_NOTES.md`。

### Sprint 01.5（CONTRACTS v0.3）
- 升到 1.1.0：
  - `derivatives-positioning`：資金費率改為「絕對水準 × 30 日百分位」；新增 7d 的價格 × OI 四象限；新增「多頭尚未投降」「去槓桿接近完成」等組合。
  - `options-sentiment`：DVOL 以 30 日百分位為主；新增 24h 變化與 spot-vol 關係。
  - `cross-market-premium`：以 `cross.coinbase_premium_adj_pct` 為主；新增 `cross.usdt_usd` 判讀。
  - `price-structure`：新增 `price.rs_btc_7d_pct`（選 price-structure 而非 market-context，因為它本來就收 price 群組）；已收盤日 K 的影響；「多頭／空頭排列」用詞必須符合均線實際順序。
  - `cross-validation`：矩陣列改用新證據、禁止持倉列、新增兩個必查組合。
  - `report-writer`：依下方 mock 審閱的教訓收緊 key_evidence、counter_arguments、scenarios、invalidation、portfolio_impact 規則。
- devils-advocate 1.0.1（措辭改指扣匯差溢價與資金費率百分位）。未改版：news-triage、market-context、portfolio-impact 1.0.0；兩個 agent 1.0.0（stage 組成沒變）。
- 每個用百分位取代固定門檻的地方，SKILL 內都有「1.1.0 的改變」段落。新證據缺失時退回 1.0.0 的規則（SKILL 內已寫明）。
- evals 兩份都加入 v0.3 證據並更新 expected（`skill_version` 1.1.0）。產生腳本的邏輯：label 與後端一致，`upstream` 是以 skill 名稱為鍵的物件。
- `llm/README.md`：新增設計原則（百分位與絕對水準、扣匯差溢價）與「版本紀錄」。
- `docs/RESEARCH_NOTES.md` §0 改為「已採納／尚未採納」兩表，(a) 與附錄門檻表標註已採納項目。
- 驗證：後端 `llm/loader.py` 載入兩個 agent 成功、版本正確；eval JSON 可解析。

### Sprint 01.8（CONTRACTS v0.6）
- `llm/agents/daily-brief.yaml` 1.1.0：第一階段加入 cross-market-premium、options-sentiment。
- `cross-market-premium` 1.2.0、`options-sentiment` 1.2.0：新增「market 快照（每日晨報）」段落（前綴證據、BTC/ETH 分開判讀、兩幣比較；USDT/USD 只算一個訊號）。
- `derivatives-positioning` 1.2.0：依 `meta.samples` / `meta.ties` / `meta.coverage_days` 分級百分位可信度；`meta.truncated` 時爆倉只能寫「最近一段時間」、不作組合的必要條件、信心度最多 low；沒有 meta 時的保守規則；meta 數字不寫進輸出。
- `report-writer` 1.2.0：晨報「市場總覽」「BTC」「ETH」三節的內容與順序納入跨市場與選擇權。
- `cross-validation` 1.1.1：晨報矩陣同樣建立「美國現貨需求」「選擇權」列。`base.md` 1.0.1：meta 數字不可寫進輸出。
- 主管對 cross-market-premium 的 USDT 折價修正（1.1.1）已核對：BTC eval 是 USDT/USD 1.0006（溢價）、原始 -0.084%、扣匯差 -0.1439%，屬於第 46 行「USDT 溢價掩蓋美國現貨弱勢」的情況，上游文字與 expected 一致，不需修改。
- evals：新增 `llm/skills/derivatives-positioning/evals/case-2.json`（BTC 平靜期：百分位 90 期中 51 期同值、爆倉 truncated；`prompt_requirements` 註明需要 meta）；case-1 兩份加入 v0.6 的 meta（未截斷、同值很少），`skill_version` 更新。
- README 版本紀錄、RESEARCH_NOTES §0 採納表已同步。

### Sprint 01.9（CONTRACTS v0.8 §3.11 雷達 v0）
- `docs/RESEARCH_NOTES.md` 新增「雷達 v0 審閱」：拿掉持續時間條件的損失表、8 個訊號逐條審閱（門檻、severity、direction_hint、誤報情境）、title / detail 文字原則、5 項給主管決定的契約事項。
- 門檻建議已用 SendMessage 直接送 backend-core（agent `a278ff4afe256fe54`），共 8 項：funding 百分位分支加絕對值確認、年化分支小幣 100、OI 價格條件 0.5 倍日 ATR 與小幣 `price.quote_volume_24h` ≥ 2000 萬（原本寫 oi_usd，發現雷達 light 模式不抓 OI 後已更正並補送）、range_break 加 0.25 倍 ATR 突破幅度、溢價與價差小幣門檻放寬、DVOL 24h 變化 BTC ≥ 3 / ETH ≥ 4、hack_news 關鍵字與 24h 時間窗。stablecoin_depeg 門檻不變。
- RESEARCH_NOTES §0：meta 進 prompt 移到「已採納」（v0.7）；清掉一段重複的舊表格。
- 主管決定（契約 v0.9 §3.11）：只用現有證據的門檻與文字建議全部採納，加上 stablecoin severity 依方向分、hack_news 24h 與 BTC/ETH 最多 medium；中價與 `as_of`、`first_seen_at`、上下架公告、結算週期換算分別移到 `docs/sprints/sprint-02-backlog.md` #18–#21；stablecoin 過時資料抑制本輪不做。已記錄在 RESEARCH_NOTES §0「已採納」與「給主管決定的契約事項」表。

### Sprint 01.10（backlog #22 hack_news 回顧報導誤判）
- 規則與測試例句（3 句保留、3 句排除，另有 8 句額外例句）已用 SendMessage 送 backend-core（`a278ff4afe256fe54`）。
- 規則的 regex 原型：`/tmp/claude-0/-home-user-SniffAlpha/d7117ae4-2aca-550a-b156-afcef3c348e5/scratchpad/hack_rules.py`（scratchpad 可能被清掉；規則本身完整記在 RESEARCH_NOTES「hack_news：新事件與後續報導」）。執行方式：`python3 -I <該檔>`，14 句都符合預期。
- `news-triage` 升 1.1.0：新增「駭客新聞：新事件或後續報導」段落；步驟 2 與常見錯誤同步。`llm/README.md` 版本紀錄加一列。後端 `parse_skill` 解析為 1.1.0。
- RESEARCH_NOTES：新增上述段落；§0「尚未採納」加第 4 項市場層級 `exchange_hack`。
- 23:51：backend-core 已實作 `radar.classify_hack_headline`，見 `docs/backend/radar.md`。它比原型多兩處（A 類幣名接鏈詞仍算受害者；順帶提到須同一子句），我都同意。
- 我已請它把步驟 1 的 `audit*`、`disclos*`、`fixed` 收窄，並補 3 句保留例句、1 句排除例句。
- 23:52 已結案：三個詞已收窄，測試 266 passed。8 則被排除的真實新聞都不是被掃描幣種本身的新事件，沒有漏報；清單在 `docs/backend/radar.md`。

### Sprint 01.11（exchange_hack 與 eval 結構化）
- exchange_hack 的交易所清單、別名、受害者判定規則，以及正反例句各 3 句（另有 5 句額外例句），23:58 已用 SendMessage 送 backend-core。最終版本以 `docs/backend/radar.md` 為準，由我維護；摘要在 RESEARCH_NOTES「exchange_hack：交易所清單與受害者判定」。
- 三份 skill eval 的 `expected` 加上 `schema_version: 1`、`must_not_contain`、`must_not_match`、`notes_must_contain_any`、`risks_min_items`。我是直接改 JSON，scratchpad 的 `gen_evals.py` 已過時，之後以 JSON 檔為準。
- 欄位定義已送 backend-quality（`a6baeaafa2d29392b`），另補送一則 `rows_must_include` 的更正。
- 00:01：backend-core 已實作 exchange_hack，見 `docs/backend/radar.md`「exchange_hack」一節。
- 我已審過清單，並請它加入台灣交易所（BitoPro、MaiCoin／MAX、ACE）、6 家區域大所、中文與簡體別名、「Binance U.S.」，另附 2 句測試例句。下一位接手時，先確認 radar.md 的清單表格是否已更新。
- 00:03 已結案：清單已更新為 54 家，radar.md 表格同步，全套測試 289 passed。
- 00:05：backend-quality 的 eval runner 已照 schema v1 實作，規則在 `docs/backend/eval-runner.md` §4。用 mock 跑的結果：derivatives-positioning 兩份 PASS；cross-validation/case-1 FAIL，原因是 mock 給 bullish、沒有成交量那一列。我已確認 eval 的預期答案正確（核心矛盾「槓桿驅動 vs 現貨驅動」應判 `mixed`），並把 mock 需要的修正寫給 backend-quality，由它轉給 backend-llm。
- 主管決定：平台幣連動移到 backlog #29（Sprint 02，需要改契約）；報告層級 eval 在 Sprint 01.12 補上。

### Sprint 01.12（報告層級 eval）
- 新增兩份案例：
  - `llm/agents/coin-deep-dive/evals/case-1.json`：SOL 下跌趨勢加上空方擁擠，預期方向只接受 neutral，信心度 low 或 medium。
  - `llm/agents/daily-brief/evals/case-1.json`：極度恐懼加上穩定幣收縮，預期方向只接受 bearish。
  - 預期答案的設計理由寫在 RESEARCH_NOTES「報告層級 eval」。
- 產生方式：`python3 -I <scratchpad>/gen_agent_evals.py <scratchpad> /home/user/SniffAlpha`，底稿是同目錄的 `live_coin_SOLUSDT.json` 與 `live_market_None.json`。scratchpad 可能被清掉，之後以 JSON 檔為準。
- 驗證：`cd apps/api && uv run python -m sniffalpha.llm.eval_runner --only coin-deep-dive -v`（daily-brief 同樣用 `--only`），mock 跑兩份都 PASS。
- 路徑已送 backend-quality（`a6baeaafa2d29392b`）。
- 00:15 backend-quality 回報：全套 5 份 eval 用 mock 跑都 PASS，runner 也支援 `agent_version` 了。我核對過 `eval_runner.py`：報告的「全部文字」是走訪所有字串欄位，只排除 `NON_TEXT_KEYS`，所以 cross_validation 的 signal 與 note 也會被掃描。

### Sprint 01.13（exchange_hack 平台幣，契約 v0.13）
- 00:21 已把平台幣對照表送給 backend-core。
  - 收錄條件：平台幣在 Binance 現貨的 `{BASE}USDT` 必須是 TRADING。00:20 查詢結果只有 binance → BNB 符合。
  - 其餘不收錄的平台幣與原因都附在訊息中，並記在 RESEARCH_NOTES「exchange_hack 平台幣對照」。
  - 例句：正例 1 句（Binance 遭駭應出 BNB 事件）、反例 1 句（Bitget 遭駭不出平台幣事件）、額外 1 句（Binance.US）。
- 重新查詢上架狀態的方式：`GET https://data-api.binance.vision/api/v3/exchangeInfo`，看 `symbols[].symbol` 與 `status`。WRX 若恢復 TRADING，可以加回對照表。
- 00:23 已結案：backend-core 已實作 `hack_headlines.PLATFORM_TOKENS = {"binance": ("BNB",)}`，三句例句都寫成測試並通過，`docs/backend/radar.md` 新增「平台幣事件」一節。主管已裁定採用。

## 進行中
- 無。

## 下一步（若有人接手）
0. 雷達 v0 上線後，對照 `docs/backend/radar.md` 的常數與 RESEARCH_NOTES「雷達 v0 審閱」，用真實輪詢結果看哪些訊號長期掛著不消失（`coinbase_premium_extreme`、`funding_extreme` 年化分支最可能），再調門檻。
1. 後端實作 v0.3 證據後，重跑 BTC、SOL 深度報告與晨報，確認 mock 有引用新證據，再對照下方審閱清單逐項檢查。
2. 真實模型可用時，用兩份 eval 跑 1.1.0 版 skill。
3. 新增 eval：price-structure（盤中跌破但尚未收盤）、report-writer（偏空報告的反方論點）。

## 重要判斷與理由
- 資金費率擁擠要求「相對與絕對都高」：百分位反映 regime，但費率是實際持倉成本，絕對值有經濟意義；平靜期大量同值會讓百分位亂跳，所以中段百分位在常態區不解讀。
- DVOL 以百分位為主、絕對水準為長週期參考：DVOL 的常態水準隨年份移動很大。
- 大盤下跌時山寨幣相對 BTC 弱勢是預設，不是新利空；相對強勢才是訊號。
- 其餘 Sprint 01 的判斷（數字規則、固定格式、news-triage 與 options-sentiment 加 price 群組等）見 `llm/README.md` 與 `docs/RESEARCH_NOTES.md`。

## 給其他成員的請求

### backend-core（Sprint 01.9 雷達）
- 契約 v0.9 已定案（見 RESEARCH_NOTES「雷達 v0 審閱」的決定表）。後端實作後請把最終常數寫進 `docs/backend/radar.md`，我再對照。

### backend-core（Sprint 01.8，已於 v0.7 完成）
- ~~**把 `meta` 送進 prompt**：`apps/api/src/sniffalpha/llm/prompt.py` 的 `EVIDENCE_FIELDS` 加 `"meta"`。沒有它，derivatives-positioning 1.2.0 的百分位可信度與爆倉截斷規則都用不上（skill 目前依「沒有 meta」的規則保守判讀）。擔心長度的話，可以只對 deriv、news 群組帶 meta，或刪掉 news 的 `url`。~~ 已完成。

### backend-llm（mock.py 擁有者）
- daily-brief 1.1.0 開始在 market 快照跑 cross-market-premium、options-sentiment，但 `mock.py` 的 `generate()` 對這兩個 skill 用 `Ev(evidence)`（無前綴），晨報會找不到 `btc.cross.*` / `btc.options.*`，輸出 `insufficient_data`。options 的訊息「本幣種不適用」在晨報也不對。建議比照 price-structure 用 `_scored(skill, ..., evs, ...)` 分 BTC、ETH 判讀；report-writer 的晨報 BTC、ETH 兩節依 report-writer 1.2.0 納入跨市場與選擇權。
- derivatives 的 mock 規則可讀 `meta.ties` / `meta.truncated`（mock 拿得到完整證據），與 skill 1.2.0 一致：同值多時不用百分位，截斷時爆倉只寫「最近一段時間」。


### backend-core：mock 報告審閱（報告 #18 BTC 深度、#13 每日晨報，皆 22:4x UTC 產生）
`validation.passed` 都是 true，但下列地方交易員讀起來不對勁。依嚴重度排序；P1 是事實錯誤或違反 SKILL 規則。建議寫法中的數字都取自該報告的快照。

**P1：事實錯誤或違反規則**

| # | 欄位 | 原文 | 問題 | 建議寫法 |
|---|---|---|---|---|
| 1 | #18 `key_evidence[0]`、`cross_validation[0].note`、「價格結構」；#13「BTC」 | 「最新價 59,282.2 USDT 低於 20 日均線 61,657.7 USDT，均線呈空頭排列（50 日均線 72,015.5 USDT）」 | MA50 72,015.5 高於 MA200 71,369.9，**不是空頭排列**。只有 MA20 < MA50 < MA200 才能這樣寫（#13 的 ETH 1,723.79 < 2,069.97 < 2,093.26 才是）。 | 「最新價 59,282.2 跌破 MA20（61,657.7）、MA50（72,015.5）與 MA200（71,369.9）；MA50 仍在 MA200 之上，均線尚未形成空頭排列」。mock 依均線實際順序選用詞。 |
| 2 | #18、#13 `counter_arguments` | 「多空帳戶比 2.95，散戶帳戶明顯偏多，逆向來看不利多方」 | 這是**支持**偏空的證據，不是反方。 | 移到 `key_evidence` 或衍生品區塊。 |
| 3 | #18 `counter_arguments` | 「駭客與安全類新聞 2 則，例如〈FBI Warns Fake European Investors…〉」、「新聞僅取自 RSS 標題與摘要…」 | 前者不是反方（也和 BTC 無關），後者是資料限制。 | 刪除；資料限制寫進 `confidence_reason`。 |
| 4 | #18、#13 `counter_arguments[-1]` | 「空方最可能的失敗方式：情緒已極度悲觀，空方擁擠時一旦出現正面消息容易軋空」，`evidence_ids: []` | 沒有證據；而且與證據矛盾：資金費率為正（0.0042%）、散戶偏多（2.95），**空方並不擁擠**。 | 「若價格收盤站回 MA20 61,657.7 且未平倉量 24 小時變化轉負，代表空單回補推動反彈，偏空判讀失效」，引用 `price.ma20_1d`、`deriv.oi_change_24h_pct`。 |
| 5 | #13 `counter_arguments` | 「ETH：日線 ATR(14) 佔價格 5.62%，波動偏大，停損距離需放寬」 | 是操作建議（停損），也不是反方。 | 刪除。 |
| 6 | #18、#13 `scenarios[*].implication` | 「突破確認，趨勢單可順勢加碼…」「以區間操作為主，降低方向性部位」「新增空方部位推動下跌，多單應嚴守停損」 | 違反「不給操作建議」。 | 只寫結構含意，例如「空單回補推動的反彈，能否延續取決於扣匯差 Coinbase 溢價是否轉正」。 |
| 7 | #18、#13 「衍生品與槓桿」「市場情緒與總經」「市場總覽」 | 「未平倉量 19.96 億 USD」「加密貨幣總市值 20,632.01 億 USD」「穩定幣總市值 2,823.51 億 USD」 | 換算成「億」，違反 SKILL（任務單 01.5 第 3 項）。 | 只寫變化率：「未平倉量 24 小時變化 1.79%」「總市值 24 小時變化 -4.24%」；需要金額時照抄原值。 |
| 8 | #13「消息面」 | 「例如〈Bitcoin may stay in $60K–$90K range until inflation eases: CoinShares〉（Cointelegraph）」 | 把標題數字抄進內文，產生兩個 `news_number` 警告（任務單要求沒有警告）。 | 標題含數字時不引用原標題，改寫「總經類 1 則（Cointelegraph 轉述 CoinShares 對 BTC 價格區間與通膨的看法）」，讀者點證據標籤看原文。 |

**P2：判讀讀起來不對**

| # | 欄位 | 原文 | 問題 | 建議 |
|---|---|---|---|---|
| 9 | #18、#13 衍生品判讀 | 「判讀：中性（信心度 low）」 | 多單爆倉 841,681 USD 對空單 35,836 USD、基差 -0.0479%（永續折價）、散戶逆勢偏多 2.95、價跌 OI 漲：這是 derivatives-positioning 1.1.0 的「多頭尚未投降」，應**偏空**。ETH 更明顯（多單爆倉 3,619,161 對 6,861、多空比 3.57）。 | mock 實作「多頭尚未投降」組合；矩陣拆列：「爆倉：以多單被清算為主（偏空）」「基差：永續折價（偏空）」「多空帳戶比：散戶逆勢偏多（偏空，反向參考）」。 |
| 10 | #18 `key_evidence` | 「當期資金費率 0.0042%（年化 4.57%），低於 7 日平均 0.0047%」「DVOL…水準中等」「48 小時內與 BTC 相關的新聞共 38 則」；#13 另有持倉一項 | key_evidence 應只放支持方向的證據。0.0042 與 0.0047 幾乎相同，「低於」言過其實。 | 刪除中性項；資金費率改寫「資金費率 0.0042% 與 7 日平均 0.0047% 相近，都低於常態基準，多方沒有付費追價」並放在衍生品區塊。 |
| 11 | #18、#13 矩陣「市場情緒與總經」 | 「偏空：恐懼貪婪指數 12（Extreme Fear）」 | 極度恐懼在 market-context 規則中是**反向偏多**參考，不能當偏空的支持。 | 拆兩列：「風險偏好：總市值 24 小時變化 -4.24%（偏空）」與「情緒：極度恐懼（反向偏多，agrees=false）」；並列入反方論點。 |
| 12 | #18「選擇權」 | 「Put/Call 未平倉比 0.787，買賣權部位相對平衡」 | BTC 的常態是偏 call（約 0.45–0.75），0.787 是**略高於常態、避險需求偏高**，不是「平衡」。 | 「Put/Call 未平倉比 0.787，略高於常態，避險需求偏高」。v0.3 後加上 DVOL 百分位與 24h 變化。 |
| 13 | #18、#13 `cross_validation` | 「持倉影響」列 | 持倉不是訊號，矩陣不應有這一列（cross-validation 1.1.0 已禁止）。 | 刪除。 |
| 14 | #18、#13 `portfolio_impact.items` | 「BTC 持倉方向 long，權重 20%，未實現損益 -8.8%；本報告判讀偏空」「SOL 持倉方向 short，權重 5%；本報告判讀偏空」 | 沒說關係。BTC 多單與報告方向**相反**；SOL 空單與偏空方向**一致**，可能部分對沖。 | BTC：「BTC 多單（權重 20%、未實現損益 -8.8%）與本報告偏空方向相反，需要重新檢視」。SOL：「SOL 空單與 BTC 偏空方向一致，可能部分抵銷 BTC 多單的下行曝險（假設兩者同向波動）」。 |
| 15 | #18、#13 `scenarios`／`invalidation`／「今日關注」 | 「多方延續：價格站上 30 日高點 81,196…」「基準：在 30 日低點 55,130 與高點 81,196 之間來回」「重新站上 20 日均線 61,657.7 並挑戰 30 日高點 81,196」 | 偏空報告沒有多方趨勢可以「延續」；81,196 在現價上方約四成，55,130–81,196 的區間太寬，都不是有意義的觸發條件。 | 「空方延續：跌破 30 日低點 55,130 且 OI 24 小時變化為正（新空進場）」「基準：低檔整理，價格在 30 日低點 55,130 與 MA20 61,657.7 之間」「反彈：收盤站回 MA20 61,657.7」。今日關注改列近價位：24h 低點 58,973.4、24h 高點 60,751.1、MA20 61,657.6。 |
| 16 | #18、#13 `invalidation[1]` | 「資金費率（目前 0.0042%）方向反轉，代表槓桿結構改變」 | 「方向反轉」不明確：費率已經是正值，轉負反而是空方加碼。 | 「扣匯差 Coinbase 溢價轉為明顯正值（美國現貨轉為淨買）」或「價格上漲同時未平倉量增加、資金費率百分位回升（新多進場）」。 |
| 17 | #18、#13 `confidence_reason` | 「價格結構、跨市場溢價、市場情緒與總經支持偏空判讀；交叉驗證為「偏空」。」 | 沒寫主要矛盾，看不出為什麼是 medium。 | 「價格結構與美國現貨溢價支持偏空；主要矛盾是日線 RSI(14) 27.5 超賣與恐懼貪婪 12 的反向意義，反彈風險高，因此信心度為 medium。」 |
| 18 | #13「消息面」 | 「駭客與安全類新聞 2 則，例如〈FBI Warns Fake European Investors…〉」 | 兩則（news.item_4、news.item_10 Perplexity AI hacker）都與 BTC 或加密市場無關。news.item_2、item_5（NSA 後量子密碼）可能是 RSS 用 crypto 比對到 cryptography 的誤判。 | 歸為「無關」，不列出。RSS 過濾建議排除只命中 cryptography 的標題。 |
| 19 | #13「持倉檢視」 | 「判讀：中性（信心度 medium）」 | 持倉不是判讀對象。 | 刪除判讀標籤，逐項寫與報告方向的關係（同第 14 項）。 |
| 20 | 全部區塊 | 「日線趨勢為 down：最新價…」「BTC：日線趨勢為 down：…」 | 中英混用、雙冒號，讀起來像程式輸出。 | 「日線趨勢向下（down）；最新價…」。 |

### backend-core：其他
- v0.3 證據上線後，mock 跨市場判讀用 `cross.coinbase_premium_adj_pct`，並在 USDT/USD 偏離時說明原始溢價與扣匯差溢價的差異（見 cross-market-premium 1.1.0）。

## 尚未解決的問題
- RESEARCH_NOTES §0「尚未採納」表中的六項待主管決定。
