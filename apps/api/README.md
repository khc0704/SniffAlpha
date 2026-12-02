# SniffAlpha API

FastAPI ＋ SQLAlchemy 2 ＋ Alembic（SQLite WAL），以 uv 管理。介面契約見 `docs/CONTRACTS.md`，設計說明見 `docs/backend/`。

## 執行
```bash
cd apps/api
uv sync
SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve     # http://127.0.0.1:8000，帳號 admin
uv run sniffalpha create-admin --username admin --password <pw>          # 建立或重設管理員
uv run sniffalpha sync-instruments                                       # 同步 Binance 現貨 USDT 交易對
```
啟動時自動執行 `alembic upgrade head`。手動操作 migration：`uv run alembic upgrade head`、`uv run alembic revision --autogenerate -m "..."`。

環境變數見 `.env.example`（也可放在 `apps/api/.env`）。LLM key 建議在設定頁輸入；環境變數優先序最低（解析順序：使用者 key → 公司 key → 環境變數，見 `docs/backend/llm-providers.md` §6）。

## 測試
```bash
uv run pytest
uv run ruff check
```
外部 API 以 respx 搭配 `tests/fixtures/sources/` 的真實錄製回應測試；報告流程用 `tests/fixtures/llm/` 的 skill 與 agent 定義及 mock 模型，不依賴 repo 根目錄的 `llm/`。

## 目錄
| 路徑 | 內容 |
|---|---|
| `src/sniffalpha/main.py` | app、CSRF 與 session cookie middleware、lifespan |
| `src/sniffalpha/routers/` | REST 路由（契約 §3） |
| `src/sniffalpha/adapters/` | 每個資料來源一個模組；`http.py` 共用快取與健康狀態 |
| `src/sniffalpha/services/` | 使用者、商品、看板、指標、快照建構器、報告引擎 |
| `src/sniffalpha/llm/` | skill／agent 載入、prompt 組裝、輸出 schema、檢查器、供應商 |
| `migrations/` | Alembic |
