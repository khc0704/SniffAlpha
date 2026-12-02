# 報告流程（backend-core）

## 流程
```
POST /api/reports ─► routers/reports.py
   1. 驗證 type / symbol（coin_deep_dive 需要 symbol）
   2. resolve_report_provider()：body.provider == mock → MockProvider；
      其他走 backend-llm 的 llm.keys.resolve_provider(db, user[, provider=])；
      找不到 key → 400 provider_unavailable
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
- `user`：`SKILL.md` 本文 → `## Task Context`（report_type、scope、symbol、快照時間）→ `## Evidence`（依 `evidence_groups` 篩選，只含 id、label、value、unit、source、as_of；`evidence_groups` 空白代表全部）→ `## Upstream Skill Outputs`（`inputs_from_skills` 指定者；report-writer 未指定時給全部）→ `## Output`。
- `schema`：`llm/schemas.py::strict_json_schema(SkillOutput | ReportOutput)`，內嵌、無 `$ref`、全部欄位 required、`additionalProperties: false`，三家供應商的結構化輸出都可直接使用。
- 供應商輸出一律再用 Pydantic 驗證；不符 schema 視為該步驟失敗。

## 稽核
每次呼叫寫一筆 `llm_calls`：`report_id`、`step`、`provider`、`model`、`input`（system、user、schema 名稱）、`output`（原始 JSON 文字）、token 數、`latency_ms`、`status`、`error`。

## Mock 模型（`llm/providers/mock.py`）
- 無網路、無隨機性：同一快照必定產出同一報告。
- 每個已知 skill 有一組規則（例如資金費率 ≥ 0.01% 且 OI 24h ≥ +3% → 多方擁擠；主動買賣比 ≥ 1.05 → 偏多），未知 skill 列出前幾筆證據。
- 只引用快照中存在的證據編號；數字透過 `Ev.f()` 直接取證據值格式化（大金額轉「億」），所以自動檢查會通過。
- 交叉驗證：以第一階段 stance 多數決為共識，逐 skill 填 `matrix`；檢查「衍生品偏多但現貨溢價不跟」（槓桿驅動）與「價格結構與衍生品相反」。
- 反方：收集各 skill 的 risks 與反向 findings，加上共識最可能的失敗方式。
- report-writer：方向採 `llm/skills/report-writer/SKILL.md` 的加權規則（price 3、deriv 2、cross 1.5、market／options／news 1、portfolio 0，乘信心度 1／0.7／0.4，需超過總權重三分之一，且價格結構與交叉驗證不反向）；信心度從交叉驗證起算，依 SKILL 的降級條件調整，neutral 最多 medium；情境與失效條件用 30 日高低點、20 日均線、資金費率；區塊依報告類型排列（深度報告：價格結構、衍生品與槓桿、跨市場與資金流、消息面、選擇權（只在有 `options.*` 證據時）、市場情緒與總經；晨報：市場總覽、BTC、ETH、消息面、今日關注、持倉檢視）。免責聲明使用 SKILL 原文（`mock.DISCLAIMER`，也是 `ReportOutput.disclaimer` 預設值）。

## 自動檢查（`llm/validator.py`，CONTRACTS §4.3；檔案由 backend-quality 擁有）
- 報告流程只呼叫 `validate_report(output, evidence) -> dict`，結果原樣存進 `reports.validation`（含 v0.2 的 `warnings`），不影響報告狀態。
- 規則細節見契約 §4.3 與 backend-quality 的文件。
- mock 的寫作配合檢查器：數字一律取自證據值、不引用含數字的新聞標題、不在「跌、減少」等方向詞後面緊接數字。
