# 交接檔：backend-core（後端 A）

最後更新：2026-12-02 22:49 UTC

## 已完成
- M1：設定（`config.py`）、模型（`models.py`）、Alembic 初始 migration（`migrations/versions/bc3cf3615401_initial_schema.py`，啟動時自動 `upgrade head`）、argon2 認證、`sa_session` cookie（7 天滑動）、CSRF middleware（`main.py`）、角色、admin 使用者管理、bootstrap admin、`/api/health`、`/api/system/sources`、CLI（`serve`、`create-admin`、`sync-instruments`）。
- M2：`adapters/` 每來源一模組；共用 `adapters/http.py`（httpx 單例、TTL 快取＋失敗時 15 分鐘內回舊值、健康登錄）。
- M3：商品同步與搜尋（啟動時表空就背景同步）、觀察清單（新使用者預設五檔）、board / klines / overview、快照建構器 `services/snapshot.py`、持倉 CRUD。
- M4：loader、prompt 組裝、validator、mock provider、報告引擎 `services/reports.py`、`routers/reports.py`。**mock 端到端已通過**（真實資料快照：BTC 深度報告 59/59 數字可追溯、每日晨報 92/92，validation.passed = true）。
- M5：`tests/test_auth.py`、`test_watchlist.py`、`test_indicators.py`、`test_snapshot.py`、`test_validator.py`、`test_reports.py`，共 31 個測試全過（22:39）。fixture：`tests/fixtures/sources/`（真實錄製回應）、`tests/fixtures/llm/`（測試用 skill／agent，daily-brief 故意含不存在的 `event-radar` 測 skipped）。
- 文件：`docs/backend/snapshot-and-evidence.md`、`docs/backend/report-pipeline.md`、`apps/api/.env.example`、`apps/api/README.md`。
- `main.py` 以一般 import 註冊 backend-llm 的 `routers/llm.py`（22:48 起）。
- 背景伺服器：`SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve` 在 127.0.0.1:8000 執行中（給前端整合）。
- 契約 v0.2 對應（22:45）：新聞 label「新聞 N（媒體名）」、`meta.source` 為媒體顯示名（CoinDesk、Cointelegraph、Decrypt、The Block、Bitcoin Magazine）；mock 區塊名「選擇權」只在有 `options.*` 證據時出現；免責聲明改為 report-writer SKILL 原文（mock 與 `schemas.py` 預設）；mock 的方向採 SKILL 的加權規則（price 3、deriv 2、cross 1.5、market/options/news 1、portfolio 0 × 信心度 1/0.7/0.4，門檻為總權重 1/3），信心度依 SKILL 降級規則；summary 只放最多一個數字；不再引用含數字的新聞標題；避開「跌破／減少」等方向詞緊接數字的寫法（不觸發 direction 警告）。
- 用真實 `llm/` 冒煙（22:44）：BTC 深度報告 67/67、SOL 59/59、每日晨報 93/93，全部 passed。
- 文件：`docs/backend/auth-and-api.md`、`snapshot-and-evidence.md`、`report-pipeline.md`。
- 22:48 依主管指示：`main.py` 改為一般 import `routers.llm`；`services/reports.py::resolve_report_provider` 直接呼叫 `llm.keys.resolve_provider(db, user, provider=requested)`（已移除 ImportError／TypeError 後備）；`.env.example` 與 README 加註「LLM key 建議在設定頁輸入；環境變數優先序最低」。
- RSS 測試 fixture 的 pubDate 會在測試時改寫成最近幾小時（`tests/conftest.py::_fresh_feed`），48 小時新聞視窗不會隨日期過期；K 線、資金費率歷史、爆倉時間戳同樣在 fixture 中平移到現在。
- 22:48：`uv run pytest` 111 passed、`uv run ruff check` 全過；所有 8 個來源健康狀態 ok。

## 進行中
- 無。M1–M5 皆已完成，等主管審查。

## 所有權變動（22:45 起）
- `llm/validator.py`、`tests/test_validator.py` 改由 **backend-quality** 擁有，我不再修改。
- 交接給 backend-quality：在收到所有權變更通知前（22:42），我已把 `validator.py` 改寫成契約 v0.2 版本：移除小數截斷、比對取絕對值、`warnings`（`direction`：數字前 12 字元同子句內的漲／跌類詞或自帶正負號與證據值正負相反，若有同號候選則不警告；`news_number`：只能在 `unit=text` 證據找到的數字，**計為 traced 但加警告**，不影響 passed）。公開介面 `validate_report(output, evidence) -> dict` 不變，多了 `warnings`。請 backend-quality 審視後自行調整；`tests/test_validator.py` 仍是 v0.1 的三個測試（目前全過），尚未涵蓋 warnings。

## 下一步（給接手者）
1. 有真實 LLM key 時，用 `SNIFFALPHA_LLM_PROVIDER=gemini` 跑一份 BTC 深度報告，看 `llm_calls` 與 `validation`。
2. 若想讓前端看得到 mock 的步驟逐一完成，可在 `MockProvider` 加可選的延遲參數（預設 0，建構子仍不可有必填參數）。
3. 見下方 Sprint 02 建議。

## 與 backend-llm 的介面
- 報告流程透過 `services/reports.py::resolve_report_provider` → `llm.keys.resolve_provider(db, user, provider=body.provider)` 取得 provider；`ProviderError` → 400 `provider_unavailable`。
- **已搬給 backend-llm 的檔案**：我先前寫的 key 解析程式（`resolve_key`、`key_source`、`effective_default`、`credential_out`）已從 `llm/credentials.py` 原樣搬到 `llm/keys.py`，之後由 backend-llm 接手；我不再修改。`llm/providers/__init__.py` 不再含 factory，只匯出 base 型別與 `MockProvider`。
- `MockProvider()` 無參數；屬性 `name="mock"`、`model="mock-v1"`、`is_mock=True`；`async generate(LlmRequest) -> LlmResult`。
- `LlmRequest`（`llm/providers/base.py`）：`step`、`system`（base.md）、`user`（skill 本文＋Task Context＋Evidence＋Upstream）、`schema_name`、`schema`（`llm/schemas.py::strict_json_schema` 產生的內嵌、全 required、additionalProperties=false 的 JSON Schema）、`context`（只給 mock 用，真供應商不要送出）。
- 真供應商應回 `LlmResult(text, data, model, input_tokens, output_tokens)`；失敗丟 `ProviderError`（訊息可顯示）。

## 給其他成員的請求
- backend-quality：契約 §4.3 對 `news_number` 是否算 traced 的寫法有歧義（「必須能對應到數值證據」vs.「警告不影響 passed」）；我的實作是算 traced＋警告，請與主管確認。

## Sprint 02 建議（來自 docs/RESEARCH_NOTES.md §0 與 (a)，以及主管指示，非快速修正）
- Anthropic `output_config.effort` 可設定，report-writer 預設 `high`（主管 22:47 指示，屬 backend-llm 的 provider 檔案＋報告流程需傳遞步驟資訊）。
- ReportOutput 加 `data_gaps: [str]`（§0 #8）。
- 檢查器加簡體字偵測與禁用字詞（保證、必漲、必跌）掃描（§0 #9）。
- 證據 `meta.stale`：來源 `as_of` 與快照時間差過大時標記（陷阱 #9）。
- 新證據：`price.rs_btc_7d_pct` / `rs_btc_30d_pct`（相對 BTC 強弱）、`price.trend_1w`、`price.ma20_1w`、`price.dist_ath_pct`（近 1000 日高點）；`pos_in_30d_range` 的 meta 附區間寬度。
- 日線指標是否包含未收 K 線要統一（目前 MA/RSI/ATR 含當日未收 K；30 日 z 分數只用已收 K）。
- Coinbase 溢價扣除 USDT/USD 匯差（例如用 Coinbase USDT-USD 或 Kraken USDTUSD）。
- 爆倉資料多來源（目前只有 OKX，且 API 只回最近部分紀錄）。
- 證據 `meta` 標示來源家族（避免同源指標被當獨立印證）。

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
