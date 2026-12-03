# 報告流程（backend-core）

## 流程
```
POST /api/reports ─► routers/reports.py
   1. 驗證 type / symbol（coin_deep_dive 需要 symbol）
   2. llm.keys.resolve_provider(db, user, provider=body.provider)（backend-llm）；
      ProviderError（例如找不到 key）→ 400 provider_unavailable
   3. 讀 agent yaml，預先建立 steps（全部 pending）
   4. 寫入 reports（status=queued）→ asyncio.create_task(run_report) → 回 202
run_report（services/reports.py，自己的 DB session）
   snapshot → 各 parallel 階段（asyncio.gather）→ synthesis（report-writer）→ validation
```
- `type → agent`：`coin_deep_dive → coin-deep-dive`、`daily_brief → daily-brief`。agent 的 `scope` 決定快照類型。
- 每個步驟開始與結束都 commit，前端輪詢 `GET /api/reports/{id}` 即可看到進度。
- 找不到 `SKILL.md` → 該步驟 `skipped`，報告繼續。單一 skill 失敗 → 該步驟 `error`，報告繼續。
- report-writer 的 `SKILL.md` 不存在時使用後端內建的簡短指示（`llm/prompt.py::FALLBACK_WRITER_BODY`），版本記為 `builtin`。
- report-writer 失敗或 agent 不存在 → 報告 `failed`，`error` 為可顯示訊息；尚未執行的步驟標成 `skipped`。
- 伺服器重啟時，仍是 `queued` / `running` 的報告會被標成 `failed`（`recover_interrupted_reports`）。

## Prompt 組裝（CONTRACTS §6.3）
- `system`：`llm/prompts/system/base.md`（固定前綴，利於快取）。
- `user`：`SKILL.md` 本文 → `## Task Context`（report_type、scope、symbol、快照時間）→ `## Evidence`（依 `evidence_groups` 篩選，含 id、label、value、unit、source、as_of、meta；`evidence_groups` 空白代表全部）→ `## Upstream Skill Outputs`（`inputs_from_skills` 指定者；report-writer 未指定時給全部）→ `## Output`。
- 證據的 `meta`（CONTRACTS v0.7 §6.3）：skill 需要 meta 判斷數值可不可信，例如資金費率百分位的 `samples`／`ties`／`coverage_days`、爆倉的 `records`／`coverage_from`／`truncated`、新聞的 `summary`。`llm/prompt.py::PROMPT_META_EXCLUDE` 列出依 group 從 prompt 拿掉的 meta 鍵：目前只有新聞的 `url`（對判讀沒有用，只會佔 token，也避免模型把網址寫進報告）。只過濾送進 prompt 的副本，快照與報告保存的證據 meta 不變（前端仍拿得到 url）。meta 裡的數字不可寫進報告，檢查器只比對 `value`。
- `schema`：`llm/schemas.py::strict_json_schema(SkillOutput | ReportOutput)`，內嵌、無 `$ref`、全部欄位 required、`additionalProperties: false`，三家供應商的結構化輸出都可直接使用。
- 供應商輸出一律再用 Pydantic 驗證；不符 schema 視為該步驟失敗。

## 稽核
每次呼叫寫一筆 `llm_calls`：`report_id`、`step`、`provider`、`model`、`input`（system、user、schema 名稱）、`output`（原始 JSON 文字）、token 數、`latency_ms`、`status`、`error`。

## Mock 模型（`llm/providers/mock.py`，backend-llm 擁有）
mock 是沒有 API key 時的示範與測試用模型。它不呼叫任何 LLM，而是把各 SKILL 的判讀規則寫成程式，目標是讓 demo 報告讀起來像交易員寫的，並且通過自動檢查（`validation.passed` 且 0 個 warning）。

**基本性質**
- 無網路、無隨機性：同一快照必定產出同一報告。建構子沒有必填參數（`MockProvider()`）。
- 只引用快照中存在的證據編號；數字一律用 `Ev.f()` 照抄證據值（不換算「億」、不加千分位），所以數字都能追溯。
- 標題含數字的新聞不引用原標題（避免 `news_number` 警告），改寫成「某類 N 則，原文請看證據標籤」。
- 晨報（market 快照）的證據帶 `btc.` / `eth.` 前綴：`Ev(evidence, prefix)` 先找帶前綴的編號，找不到才退回無前綴（`market.*`、`news.*`、`portfolio.*`）。price、deriv、cross、options 都對 BTC、ETH 分開判讀，finding 開頭標明幣種。

**第一階段 skill 如何模仿規則**
- price-structure：「多頭排列」只在 MA20 > MA50 > MA200、「空頭排列」只在 MA20 < MA50 < MA200；價格跌破各均線但 MA50 仍在 MA200 之上時寫「均線尚未形成空頭排列」。另列最近的壓力與支撐（從 24h 高低點、各均線、30 日高低點中取離現價最近者）。RSI 超買超賣只列為風險，不當反轉訊號。
- derivatives-positioning（1.2.0）：價格×OI 四象限（24h 以 1 倍 ATR、7d 以 2 倍 ATR 判定價格持平；OI 門檻照 SKILL 表格放在 `OI_THRESHOLDS`：BTC/ETH 24h 3%／8%、7d 10%／20%，山寨幣 24h 5%／15%、7d 20%／40%，分「未達明顯／明顯／劇烈」三級，未達門檻寫「增加但未達明顯變動」，只有價格與 OI 都明顯時才命名象限）是第一條 finding；資金費率用「絕對水準 × 30 日百分位」，並依 `meta.samples`、`meta.ties`、`meta.coverage_days` 判斷百分位可信度（低：不用百分位，只看絕對水準；中：只用極端區）；爆倉在 `meta.truncated` 時只寫「最近一段時間」，不作組合的必要條件；實作「多頭尚未投降」「去槓桿接近完成」「槓桿推動的上漲」組合，以及「多單爆倉為主＋負基差 → 偏空」。risks 一定寫哪一邊的連環清算風險較高與觸發價位。衍生品信心度最多 medium。
- cross-market-premium（1.2.0）：以扣匯差 Coinbase 溢價為主，缺少時退回原始溢價；USDT/USD 只寫一次；晨報比較 BTC 與 ETH 溢價方向（不寫差值），兩者方向相反且都明顯時為 `mixed`。
- options-sentiment（1.2.0）：DVOL 以 30 日百分位為主、絕對水準為輔；24h 變化搭配價格判斷 spot-vol；DVOL 對照 30 日實現波動率只比高低；P/C 一律附註「全到期日存量、缺 skew 與期限結構」。
- news-triage：以標題關鍵字分類；排除 cryptography／後量子這類誤判，駭客類只保留提到本幣（晨報為主流幣、交易所、DeFi 等）的標題。
- market-context：只寫變化率與恐懼貪婪；極度恐懼是反向偏多參考，不當偏空證據。

**訊號維度列（`signal_rows`）**
交叉驗證矩陣、key_evidence、反方論點與 confidence_reason 都從同一組「訊號維度列」推導：價格趨勢、RSI、相對 BTC、資金費率、OI 與價格、爆倉、基差、多空帳戶比、主動買賣、美國現貨需求、選擇權、市場風險偏好、市場情緒、消息面（晨報另加 ETH 趨勢與 ETH 的非中性衍生品列）。每列有方向（bullish／bearish／neutral），超過 10 列時從尾端刪中性列；持倉不入矩陣。因為同一列只會有一個方向：
- key_evidence 只放與報告方向相同的列（另確保至少一項衍生品證據）。
- counter_arguments 只放與報告方向相反的列，再加一條有證據的「失敗情境」（偏空：收盤站回最近的上方均線且 OI 24h 轉負；偏多：跌破最近的下方均線且資金費率轉負）。資料限制寫進 confidence_reason，不放反方。
- confidence_reason 寫出支持的 skill、主要矛盾（反向列）與資料缺口。

**第二階段與 report-writer**
- 交叉驗證：主要假說取第一階段 skill 的加權方向，notes 第一句「主要假說：bullish/bearish」；價格結構或衍生品與假說一致時 stance 才是該方向，否則 `mixed`。另依 cross-validation SKILL「必查組合」表前五種偵測核心矛盾（`core_contradictions`）：槓桿驅動 vs 現貨驅動、健康的現貨上漲、空單回補行情、頑固多單、空方擁擠。條件用各 SKILL 已定義的門檻（價格與 OI 的「明顯」沿用 derivatives-positioning 的 ATR 與 OI 門檻、資金費率偏熱＝多方擁擠判定、溢價「接近零」＝cross-market-premium 的雜訊範圍、放量＝price-structure 的 z ≥ 2）。任何一種的含意與主要假說相反就判 `mixed`，信心度最多 medium，findings 寫「核心矛盾：…」，risks 寫解除條件。矩陣另有「成交量」列（`price.volume_zscore_24h`：放量時跟隨價格方向、價漲量縮偏空、其他中性），以及「避險中的上漲」（價漲但 Put/Call > 0.75 且 DVOL 上升）時選擇權列為反向。
- 反方：findings 是反向列，risks 是失敗情境，notes 第一句「主流觀點：…；反方強度：…」（反向列 ≥ 3 為 high）。
- 方向採 report-writer 的加權規則（price 3、deriv 2、cross 1.5、market／options／news 1、portfolio 0，乘信心度 1／0.7／0.4，需超過總權重三分之一，且價格結構與交叉驗證不反向）；信心度從交叉驗證起算，反方強度 high 或核心 skill 缺資料時降級，high 需要價格結構與衍生品同向且信心度不為 low，neutral 最多 medium。
- 情境名稱依方向（偏空：空方延續／基準：低檔整理／反彈：站回均線；偏多：多方延續／基準：高檔整理／回檔：多單去槓桿；中性：區間整理／上破／下破），觸發價位用 24h 高低點與最近的均線；含意只寫結構，不寫操作建議（加碼、停損、區間操作等）。
- 失效條件都可觀察且方向明確（例如「轉為負值」「轉為明顯正值」），不寫「方向反轉」。
- portfolio_impact：沒有持倉或總曝險為 0 時為 null；每個部位寫出與報告方向的關係（相反需要重新檢視、一致、或其他幣種可能形成對沖並註明假設）。晨報「持倉檢視」不加判讀標籤；「今日關注」列 BTC、ETH 離現價最近的價位、資金費率百分位與 OI 是否同時轉向、需要後續確認的消息。
- 區塊依報告類型排列（深度報告：價格結構、衍生品與槓桿、跨市場與資金流、消息面、選擇權（只在有 `options.*` 證據時）、市場情緒與總經；晨報：市場總覽、BTC、ETH（各含價格、衍生品、跨市場、選擇權）、消息面、今日關注、持倉檢視）。免責聲明使用 SKILL 原文（`mock.DISCLAIMER`）。
- 驗收：`mock_compat.py --live`（backend-quality 的腳本）對 BTC、ETH、SOL 深度報告與晨報、以及 skill evals 檢查 0 warning；`tests/test_reports.py` 檢查區塊標題、免責聲明、無「億」等。

## 自動檢查（`llm/validator.py`，CONTRACTS §4.3；檔案由 backend-quality 擁有）
- 報告流程只呼叫 `validate_report(output, evidence) -> dict`，結果原樣存進 `reports.validation`（含 v0.2 的 `warnings`），不影響報告狀態。
- 規則細節見契約 §4.3 與 backend-quality 的文件。
- mock 的寫作配合檢查器：數字一律取自證據值、不引用含數字的新聞標題、不在「跌、減少」等方向詞後面緊接數字。
