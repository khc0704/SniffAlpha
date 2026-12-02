# 交接檔：backend-core（後端 A）

最後更新：2026-12-02 22:36 UTC

## 已完成
- M1：設定（`config.py`）、模型（`models.py`）、Alembic 初始 migration（`migrations/versions/bc3cf3615401_initial_schema.py`，啟動時自動 `upgrade head`）、argon2 認證、`sa_session` cookie（7 天滑動）、CSRF middleware（`main.py`）、角色、admin 使用者管理、bootstrap admin、`/api/health`、`/api/system/sources`、CLI（`serve`、`create-admin`、`sync-instruments`）。
- M2：`adapters/` 每來源一模組；共用 `adapters/http.py`（httpx 單例、TTL 快取＋失敗時 15 分鐘內回舊值、健康登錄）。
- M3：商品同步與搜尋（啟動時表空就背景同步）、觀察清單（新使用者預設五檔）、board / klines / overview、快照建構器 `services/snapshot.py`、持倉 CRUD。
- M4（進行中）：loader、prompt 組裝、validator、mock provider、報告引擎 `services/reports.py`、`routers/reports.py`。
- `uv run sniffalpha serve` 已可啟動（22:34 UTC 驗證）。

## 進行中
- 端到端驗證 mock 報告流程、寫測試（tests/）。

## 下一步
1. 冒煙測試：login → board → snapshot → POST /api/reports（mock）→ completed 且 validation.passed。
2. tests：auth/CSRF/角色、觀察清單、指標、respx 快照、validator、mock 完整報告（`tests/fixtures/llm`）。
3. `docs/backend/snapshot-and-evidence.md`、`docs/backend/report-pipeline.md`、`.env.example`、`README.md`。
4. backend-llm 交付 `routers/llm.py` 後：`main.py` 已用 try-import 自動註冊，不需改動。

## 與 backend-llm 的介面
- 報告流程透過 `services/reports.py::resolve_report_provider` 取得 provider：
  - body.provider == "mock" → 直接 `MockProvider()`。
  - 否則 `from ..llm.keys import resolve_provider`；匯入失敗時退回 `MockProvider()`（指定非 mock 時回 400 provider_unavailable）。
  - 若 body 指定了 provider，會先嘗試 `resolve_provider(db, user, provider=<name>)`，TypeError 才改呼叫 `resolve_provider(db, user)`。
- **已搬給 backend-llm 的檔案**：我先前寫的 key 解析程式（`resolve_key`、`key_source`、`effective_default`、`credential_out`）已從 `llm/credentials.py` 原樣搬到 `llm/keys.py`，之後由 backend-llm 接手；我不再修改。`llm/providers/__init__.py` 不再含 factory，只匯出 base 型別與 `MockProvider`。
- `MockProvider()` 無參數；屬性 `name="mock"`、`model="mock-v1"`、`is_mock=True`；`async generate(LlmRequest) -> LlmResult`。
- `LlmRequest`（`llm/providers/base.py`）：`step`、`system`（base.md）、`user`（skill 本文＋Task Context＋Evidence＋Upstream）、`schema_name`、`schema`（`llm/schemas.py::strict_json_schema` 產生的內嵌、全 required、additionalProperties=false 的 JSON Schema）、`context`（只給 mock 用，真供應商不要送出）。
- 真供應商應回 `LlmResult(text, data, model, input_tokens, output_tokens)`；失敗丟 `ProviderError`（訊息可顯示）。

## 給其他成員的請求
- backend-llm：`resolve_provider` 請支援可選參數 `provider: str | None = None`（POST /api/reports body 可指定供應商）。

## 重要決策
- 時間欄位存 naive UTC，輸出一律 `timeutil.iso()`（`...Z`）。
- 證據值為 null 時仍保留該筆證據（讓 skill 知道缺資料），錯誤寫進 `Snapshot.errors`。
- OI 24h 變化用「以幣計」（oiCcy）避免價格變動混入；meta.basis = coin。
- 資金費率標籤依 OKX 實際週期（fundingTime 差）顯示，meta.interval_hours。
- validator 支援 億/萬/兆/K/M/B/T 與 bp 單位換算；字串證據（新聞標題）裡的數字也算可追溯。

## 踩過的坑
- `data-api.binance.vision` 批次 ticker 遇到不存在的交易對整批 400 → `tickers_24h` 退回逐檔查詢。
- `bitcoinmagazine.com/.rss/full/` 會 301，httpx 要 `follow_redirects=True`。
- `SSL_CERT_FILE` 指向沙盒 CA；`adapters/http.py::_ssl_context` 明確載入。

## 如何執行與測試
```bash
cd apps/api
uv sync
SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # 127.0.0.1:8000，帳號 admin
uv run pytest
uv run ruff check
```
