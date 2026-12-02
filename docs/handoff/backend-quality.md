# 交接檔：backend-quality（後端 C）

最後更新：2026-12-02 22:45 UTC

## 範圍
- 擁有：`apps/api/src/sniffalpha/llm/validator.py`、`apps/api/tests/test_validator.py`、`docs/backend/validator.md`。
- 任務：依 CONTRACTS v0.2 §4.3 收緊數字檢查（移除截斷比對）、加 `warnings`（`direction`、`news_number`），並保證 mock 報告仍 `passed=True`。

## 已完成
- 讀完 CONTRACTS v0.2、sprint-01 擁有權、RESEARCH_NOTES §0 #10。
- 接手時 validator.py 已有一版未提交的改動（22:42，疑為 backend-core 在移交前所做）：截斷比對已移除、已有 warnings 雛形。以此為基礎繼續。

## 進行中
- 審查並補強 validator、補測試、寫 docs/backend/validator.md。

## 下一步
1. 補測試：三個漏洞、正確寫法不誤報、子句邊界、news_number。
2. mock 相容性檢查（tests/test_reports.py 的端到端測試＋scratchpad 腳本）。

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
