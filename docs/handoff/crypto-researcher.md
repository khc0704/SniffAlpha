# 交接檔：crypto-researcher（Sprint 01）

最後更新：2026-12-02 22:40 UTC

## 已完成（全部任務單項目）
- `llm/prompts/system/base.md`
- 十個 skill：`llm/skills/{price-structure,derivatives-positioning,cross-market-premium,options-sentiment,news-triage,market-context,portfolio-impact,cross-validation,devils-advocate,report-writer}/SKILL.md`
- `llm/agents/coin-deep-dive.yaml`、`llm/agents/daily-brief.yaml`
- `llm/README.md`（交易員修改指南）
- evals：`llm/skills/derivatives-positioning/evals/case-1.json`（SOL 槓桿擁擠）、`llm/skills/cross-validation/evals/case-1.json`（BTC 槓桿驅動 vs 現貨驅動，含 7 個上游輸出與一則注入測試新聞）。evals 由腳本產生、label 與後端 `services/snapshot.py` 一致；`upstream` 是以 skill 名稱為鍵的物件（與 `services/reports.py` 相同）。
- `docs/RESEARCH_NOTES.md`：§0 契約建議（含後端現況）、(a) 證據目錄評論、(b) 事件雷達首批訊號、(c) LLM 報告陷阱與對策、附錄門檻表。
- 驗證：python yaml 解析所有 front matter 與 agent YAML、name 與資料夾一致；兩份 eval JSON 可解析、`must_cite` 與上游引用的編號都存在；用後端 `llm/validator.py` 測過 SKILL 要求的數字寫法可通過檢查。

## 進行中
- 無。待回報主管。

## 下一步（若有人接手）
1. 等主管決定 RESEARCH_NOTES §0 的建議，若契約改動（例如新聞 label 帶媒體名稱、新增證據），同步改 skill 並升版號。
2. 真實模型（Gemini / Claude）可用後，用兩份 eval 跑一次，依結果調整措辭。
3. 增加 eval：price-structure 上升趨勢中的超買、news-triage 單一來源傳聞、report-writer 晨報。

## 重要判斷與理由
- news-triage 的 evidence_groups 加 `price`（判斷是否已反映在價格）；options-sentiment 加 `price`（比較 DVOL 與實現波動率）。與任務單的 [news]、[options] 不同。
- 數字規則比檢查器嚴格：檢查器能辨識 億/B、千分位、比對絕對值、標題數字也算可追溯，但 skill 仍要求照抄、不換算、不寫門檻、不抄標題數字。理由：檢查通過不等於數字用對（見 RESEARCH_NOTES §0 第 10 項）。
- 指標寫法固定 MA20/MA50/MA200、RSI(14)、ATR(14)；時間標記 1h/4h/24h/7d/30d；不在文字中寫證據編號（介面用 evidence_ids 顯示證據標籤）。
- 後端的 prompt 區塊名稱是 `## Task Context`，skill 已全部改用這個名稱。
- cross-validation 的 notes 第一句固定「主要假說：bullish|bearish」，matrix 的 agrees 以它為基準；report-writer 依最終方向必要時對調。
- devils-advocate 的 notes 第一句固定「主流觀點：X；反方強度：Y」；stance＝反方方向、confidence＝反方強度。
- portfolio-impact 不投票：有持倉資料時 stance 固定 neutral；沒有任何部位（gross 為 0）或沒有 portfolio 證據時，report-writer 的 portfolio_impact 為 null。
- report-writer 的 sections heading 固定名稱與順序；「選擇權」一節只有 BTC/ETH 才放。
- daily-brief 不跑 cross-market-premium、options-sentiment（market 快照沒有 cross、options 證據）。
- 新聞目前看不到媒體名稱（label 只有「新聞 N」），news-triage 會把所有新聞當 C 級；這是刻意保守。

## 給其他成員的請求
- backend-core：
  1. 新聞 label 帶媒體名稱，例如「新聞 1（CoinDesk）」（或 prompt 對 news 群組多送 meta.source / meta.summary）。
  2. mock 的區塊名稱「選擇權（僅 BTC/ETH）」改為「選擇權」；mock 與 schemas.py 的 disclaimer 改用 report-writer SKILL.md 的原文。

## 尚未解決的問題
- 契約 §4.3、§5、§6.3 與後端實作有落差（Task Context、group 不加前綴、檢查器規則、OI 以幣計），已列在 RESEARCH_NOTES §0，待主管更新契約。
