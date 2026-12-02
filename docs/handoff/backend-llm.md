# 交接：backend-llm（後端 B）

最後更新：2026-12-02 22:39 UTC

## 任務範圍
見 `docs/sprints/sprint-01.md`「人力與檔案擁有權」。只擁有：
`apps/api/src/sniffalpha/llm/providers/{gemini,anthropic,openai_provider,registry}.py`、`llm/keys.py`、`routers/llm.py`、
`tests/test_llm_providers.py`、`tests/test_llm_keys.py`、`docs/backend/llm-providers.md`。

## 已完成
- 讀完契約、任務單與 backend-core 現有程式（`base.py`、`mock.py`、`schemas.py`、`models.py`、`security.py`、`config.py`、`deps.py`、`services/reports.py`、`main.py`）。

- registry（`build_provider`、共用 JSON 解析／錯誤轉換 helper）、`keys.py`（resolve_provider、CRUD、llm_status）、`routers/llm.py`；`tests/test_llm_keys.py` 28 項通過。
- gemini / anthropic / openai 三個 provider 初版已寫好（可 import），尚未有 provider 測試。

## 進行中
- `tests/test_llm_providers.py`：用 `httpx2.MockTransport` 注入各 SDK 的 http client 測請求形狀與錯誤轉換。

## 下一步
- `docs/backend/llm-providers.md`；ruff；最終回報。

## 重要事實
- `llm/keys.py` 原本由 backend-core 寫了雛形（resolve_key、key_source、effective_default、credential_out），現在歸我；保留這些函式名稱以免破壞相依。
- `services/reports.py` 以 `resolve_provider(db, user, provider=requested)` 呼叫（有 TypeError 後備），所以 `resolve_provider` 要接受選填 `provider` 關鍵字。
- `main.py` 已用 try/except ImportError 嘗試 include `routers.llm`；檔案存在後就會自動註冊。
- `schemas.py` 已有 `CredentialIn`（scope、provider 限 gemini/anthropic/openai、api_key 8–512）與 `CredentialOut`。
- `LlmRequest.schema` 已是 `strict_json_schema()` 的結果（無 $ref、全部 required、additionalProperties=false）。

## 踩過的坑
（尚無）

## 如何執行與測試
```
cd apps/api
uv run pytest tests/test_llm_providers.py tests/test_llm_keys.py
uv run ruff check
```

## 給其他成員的請求
（尚無）
