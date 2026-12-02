# 交接檔：backend-quality（後端 C）

最後更新：2026-12-02 22:50 UTC

## 範圍
- 擁有：`apps/api/src/sniffalpha/llm/validator.py`、`apps/api/tests/test_validator.py`、`docs/backend/validator.md`。
- 任務：依 CONTRACTS v0.2 §4.3 收緊數字檢查（移除截斷比對）、加 `warnings`（`direction`、`news_number`），並保證 mock 報告仍 `passed=True`。

## 已完成
- 讀完 CONTRACTS v0.2、sprint-01 擁有權、RESEARCH_NOTES §0 #10。
- 接手時 validator.py 已有一版未提交的改動（22:42，疑為 backend-core 在移交前所做）：截斷比對已移除、已有 warnings 雛形。以此為基礎繼續。

- M1（22:48）：`validator.py` 依 §4.3 v0.2 重寫完成並通過 ruff：
  - 比對只剩三種：完全相等、證據值在「數字自己的單位」（億/萬/K/M/B/bp）四捨五入（ROUND_HALF_UP、Decimal）到數字的小數位後相等、相對誤差 ≤ 1%。截斷已移除。
  - 候選值保留來源：`Candidate(value, evidence_id, unit, label)`；數值證據與文字證據分開收集。
  - `warnings`：`direction`（子句 12 字元、方向詞、明確正負號）與 `news_number`；同一筆警告去重。
  - 公開介面：`validate_report`、`find_numbers`、`extract_numbers`、`evidence_numbers`（回到 HEAD 版的相容簽名）。
- mock 相容性（22:49）：scratchpad 腳本 `mock_compat.py` 用 eval case 與真實 API 快照（BTC/ETH/SOL 深度、晨報）跑 MockProvider，全部 `passed=True`、0 警告。

## 進行中
- 補 `tests/test_validator.py`、寫 `docs/backend/validator.md`。

## 下一步
1. 補測試：三個漏洞、正確寫法不誤報、子句邊界、news_number。
2. 跑 `uv run pytest` 全套並記錄。

## 給其他成員的請求
（無）

## 重要決策

## 踩過的坑

## 如何執行與測試
```bash
cd apps/api
uv run pytest tests/test_validator.py
uv run ruff check src/sniffalpha/llm/validator.py tests/test_validator.py
uv run pytest tests/test_reports.py   # mock 端到端，validation.passed 必須為 true
```
