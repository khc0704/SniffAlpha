# 交接檔：crypto-researcher（Sprint 01）

最後更新：2026-12-02 22:36 UTC

## 已完成
- `llm/prompts/system/base.md`
- 十個 skill：`llm/skills/{price-structure,derivatives-positioning,cross-market-premium,options-sentiment,news-triage,market-context,portfolio-impact,cross-validation,devils-advocate,report-writer}/SKILL.md`
- `llm/agents/coin-deep-dive.yaml`、`llm/agents/daily-brief.yaml`
- evals：`llm/skills/derivatives-positioning/evals/case-1.json`（SOL 槓桿擁擠）、`llm/skills/cross-validation/evals/case-1.json`（BTC 槓桿驅動 vs 現貨驅動，含 7 個上游輸出與一則注入測試新聞）
- 已用 python yaml 驗證所有 front matter 與 agent YAML 可解析、name 與資料夾一致。

## 進行中
- `llm/README.md`

## 下一步（依序）
1. `docs/RESEARCH_NOTES.md`（證據目錄評論、事件雷達首批訊號、LLM 報告陷阱與對策、對契約的建議）
2. 最後檢查並回報主管（23:40 UTC 前）

## 重要判斷與理由
- news-triage 的 evidence_groups 加 `price`（判斷是否已反映在價格）；options-sentiment 加 `price`（比較 DVOL 與實現波動率）。與任務單的 [news]、[options] 不同，已在最終回報說明。
- 數字規則：輸出不可寫門檻值、換算值、整數關卡；大金額照抄原值不換算成億/B；指標寫法固定 MA20/MA50/MA200、RSI(14)、ATR(14)；時間標記 1h/4h/24h/7d/30d；不在文字中寫證據編號。
- cross-validation 的 notes 第一句固定「主要假說：bullish|bearish」，matrix 的 agrees 以它為基準；report-writer 依最終方向必要時對調。
- devils-advocate 的 notes 第一句固定「主流觀點：X；反方強度：Y」；stance＝反方方向、confidence＝反方強度。
- portfolio-impact 不投票：有持倉資料時 stance 固定 neutral；沒有 portfolio 證據時 insufficient_data，report-writer 的 portfolio_impact 為 null。
- report-writer 的 sections heading 固定名稱與順序；選擇權一節只有 BTC/ETH 才放。
- daily-brief 只跑 market 快照有資料的 skill（不跑 cross-market-premium、options-sentiment）。
- evals 的 `evidence` 是完整快照，執行時依 SKILL.md 的 evidence_groups 過濾（與引擎相同），`upstream` 是 SkillOutput 陣列。

## 給其他成員的請求（backend-core）
1. Prompt 加 `## Context` 區塊（report_type、scope、symbol、base、snapshot_created_at），放在 SKILL 本文之後、Evidence 之前。沒有它 skill 不知道分析哪個幣。
2. market 快照中 `btc.price.*` 的 Evidence.group 請維持 `price`（不加前綴），否則 evidence_groups 過濾會漏掉。
3. 新聞證據送進 prompt 時請一併帶 `meta.source`、`meta.published_at`、`meta.summary`（§6.3 目前只送 id/label/value/unit/source/as_of，news-triage 無法判斷媒體可信度）。
4. inputs_from_skills 指到本 agent 沒跑或被 skipped 的 skill 時，直接略過，不要讓步驟失敗（daily-brief 的 cross-validation 會遇到）。
5. 檢查器：把緊貼英文字母的數字（MA200、RSI(14)、ATR(14)、btc.price.ret_24h）與 `\d+(h|d)` 視為標記；比較時用絕對值、移除千分位逗號。
6. mock 的 report-writer 請使用 SKILL.md 定義的 sections heading 與 disclaimer 原文。

## 尚未解決的問題
- 檢查器實作細節未知；數字寫法規則是保守版本，檢查器定案後可放寬。
