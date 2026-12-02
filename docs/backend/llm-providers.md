# LLM 供應商與 key 管理（backend-llm）

報告引擎（`services/reports.py`）只認得一個介面：`Provider.generate(LlmRequest) -> LlmResult`。這份文件說明四個實作（mock、gemini、anthropic、openai）、key 怎麼存與怎麼解析、各家結構化輸出怎麼做，以及錯誤怎麼變成使用者看得懂的訊息。

## 1. 模組地圖

| 檔案 | 職責 |
|---|---|
| `llm/providers/base.py` | `Provider` protocol、`LlmRequest`、`LlmResult`、`ProviderError`（backend-core 擁有） |
| `llm/providers/mock.py` | 規則式 mock（backend-llm 擁有；規則概念見 `report-pipeline.md` 的 Mock 段落） |
| `llm/providers/registry.py` | `build_provider(name, *, api_key, model)`；共用常數（逾時、重試次數、供應商顯示名稱）與錯誤轉換 helper |
| `llm/providers/gemini.py` | `GeminiProvider`，官方 `google-genai` |
| `llm/providers/anthropic.py` | `AnthropicProvider`，官方 `anthropic` |
| `llm/providers/openai_provider.py` | `OpenAIProvider`，官方 `openai`（檔名避開與套件同名） |
| `llm/keys.py` | key 解析、`resolve_provider`、credential CRUD、`llm_status` |
| `routers/llm.py` | `/api/llm/status`、`/api/llm/credentials` |

`registry.py` 在 `build_provider` 內才 import 各家 SDK 模組，所以只用 mock 時不會載入 `google-genai` 等大型套件。

## 2. 供應商介面

```
LlmRequest(step, system, user, schema_name, schema, context)
        │  system = llm/prompts/system/base.md（固定前綴）
        │  user   = SKILL.md 本文＋Task Context＋Evidence＋Upstream
        │  schema = strict_json_schema(SkillOutput | ReportOutput)
        ▼
Provider.generate()  ──►  LlmResult(text, data, model, input_tokens, output_tokens)
```

- `context` 只給 mock 用；真實供應商**不會**送出 `context`（測試有檢查）。
- `text` 是模型輸出的原始 JSON 文字，寫進 `llm_calls.output`；`data` 是解析後的 dict，報告引擎會再用 Pydantic 驗證一次。
- `model` 盡量回報實際服務的模型：Gemini 用 `modelVersion`、Anthropic 用回應的 `model`（發生 fallback 時是備援模型）、OpenAI 用回應的 `model`（含日期版本）。
- 所有失敗一律丟 `ProviderError`，訊息為繁體中文、可直接顯示給使用者，且不含 API key。

## 3. Key 解析與儲存

### 解析順序（CONTRACTS §3.7）
```
resolve_provider(db, user, provider=None)
  name = provider 參數 or SNIFFALPHA_LLM_PROVIDER
  mock → MockProvider（不需要 key）
  其他 → 該使用者的 user key → org key → 環境變數（GEMINI_API_KEY 等）
         找不到 → ProviderError「尚未設定 X 的 API key。請到「設定」頁面…」
  build_provider(name, api_key, model=settings.model_for(name))
```
- `provider` 參數給 `POST /api/reports` 的 `provider` 欄位使用；沒帶就用環境設定的預設供應商。
- 只會用到**自己的** user key；別人的 user key 永遠不會被拿來用。
- `key_source()` 與 `resolve_key()` 走同一套查詢，但 `key_source()` 不解密，`/api/llm/status` 用它。

### 儲存
- 一個「槽位」只有一把 key：user 槽位是 (user, provider)，org 槽位是 (provider)。PUT／POST 同一槽位會覆寫（加密值、`key_last4`、`created_by`、`created_at` 一起更新，`id` 不變）。
- 加密用 `security.encrypt_secret`（Fernet，主金鑰 `SNIFFALPHA_MASTER_KEY`）。`key_last4` 是去頭尾空白後的末四碼，明文另存只為了遮罩顯示。
- 輸出一律經過 `credential_out()`，只有 `id`、`scope`、`provider`、`key_last4`、`created_at`、`created_by`。

### 權限
| 動作 | 規則 |
|---|---|
| 設定 user key | 任何登入者，只能設定自己的 |
| 設定 org key | 只有 admin（其他角色 403） |
| 列表 | 自己的 user key＋全部 org key |
| 刪除 | user key：本人或 admin；org key：admin |

非安全方法（PUT／POST／DELETE）的 CSRF 檢查由 `main.py` 的 middleware 處理，router 不重複實作；`tests/test_llm_keys.py` 用 `create_app()` 驗證沒帶 `X-Requested-With` 時回 403 `csrf_failed`。

### `/api/llm/status`
`default_provider` 是 `SNIFFALPHA_LLM_PROVIDER` 的設定值（不會因為缺 key 自動改成 mock，避免畫面顯示的供應商和實際報告失敗原因對不上）。`providers` 依序列出 mock、gemini、anthropic、openai；mock 永遠 `available: true`、`key_source: null`。

## 4. 各家結構化輸出

三家都直接吃 `strict_json_schema()` 產生的 schema：內嵌（無 `$ref`）、每個物件 `additionalProperties: false`、所有欄位 required、可為 null 的欄位用 `anyOf [..., {"type": "null"}]`。

### Gemini（`google-genai`）
- `client.aio.models.generate_content(model, contents=user, config=GenerateContentConfig(system_instruction=system, response_mime_type="application/json", response_json_schema=schema))`。
- 用 `response_json_schema`（標準 JSON Schema）而不是舊的 `response_schema`（OpenAPI 子集，不支援 `additionalProperties`）。
- 模型取 `GEMINI_MODEL`，預設 `gemini-flash-latest`。thinking 用模型預設值。
- 輸出 token = `candidatesTokenCount + thoughtsTokenCount`（thinking token 也計費）。
- 拒絕：`promptFeedback.blockReason` 有值，或 `finishReason` 為 SAFETY、RECITATION、BLOCKLIST、PROHIBITED_CONTENT、SPII、LANGUAGE。`MAX_TOKENS` 視為截斷。
- Gemini 對無效 key 回 HTTP 400 `INVALID_ARGUMENT`「API key not valid」，這裡轉成和 401 一樣的「key 無效」訊息。

### Anthropic（`anthropic`，依 claude-api skill 文件）
- 用 `client.beta.messages.create`，因為要開啟伺服器端 refusal fallback：`betas=["server-side-fallback-2026-07-01"]`、`fallbacks="default"`。被政策拒絕時，API 會在同一個呼叫內改用 Anthropic 建議的備援模型重跑；不支援 fallback 的模型會直接照原模型執行。
- 結構化輸出：`output_config={"format": {"type": "json_schema", "schema": schema}}`，取所有 `text` block 串接後解析。
- 系統 prompt 放在最前面，以 block 形式加 `cache_control: {"type": "ephemeral"}`，base.md 在同一份報告的十幾次呼叫間可以命中快取。`input_tokens` 回報的是 未快取＋寫入快取＋讀取快取 三者總和。
- `thinking={"type": "adaptive"}`：Claude Opus 5.5 的 thinking 永遠開著，明確寫出 adaptive 也讓 `ANTHROPIC_MODEL` 換成較舊的模型時行為一致。不傳 `temperature`、`top_p`、`top_k`。
- 模型取 `ANTHROPIC_MODEL`，預設 `claude-opus-5-5`；`max_tokens` 16000（含 thinking）。
- 先看 `stop_reason` 再讀內容：`refusal` → `ProviderError`（訊息帶 `stop_details.category`，例如 `cyber`）；`max_tokens` → 截斷錯誤。
- SDK 2.x 以 `Authorization: Bearer` 送出 API key（不是 `x-api-key`），這是 SDK 行為。
- **effort**：官方 SDK 的參數位置是 `output_config.effort`（`low`／`medium`／`high`／`xhigh`／`max`，GA，不需 beta header；SDK 型別 `BetaOutputConfigParam.effort`）。它控制 thinking 深度與整體 token 花費，和 `format` 放在同一個 `output_config` 物件裡。
  - 預設：`DEFAULT_STEP_EFFORT = {"report-writer": "high"}`。最後的整合報告最需要推理品質，所以固定用 `high`；其他 skill 不送 `effort`，沿用 API 預設（Claude Opus 5.5 的預設是 `medium`），行為與改版前相同。
  - 建構子參數：`effort`（套用到沒有個別設定的 step）與 `step_effort`（step 名稱 → 等級，傳入時**取代**預設對照；傳 `{}` 代表 report-writer 也不送）。step 名稱就是 `LlmRequest.step`（skill 名稱）。不在五個等級內的值在建構時就丟 `ValueError`，不會等到呼叫 API 才 400。
  - 目前 `registry.build_provider` 不傳這兩個參數，所以線上行為是「report-writer `high`、其餘 API 預設」。之後要做成設定項時，從 registry 傳入即可，不用改 provider。

### OpenAI（`openai`）
- Responses API：`client.responses.create(model, instructions=system, input=user, store=False, text={"format": {"type": "json_schema", "name": schema_name, "schema": schema, "strict": True}})`。
- `store=False`：研究內容不留存在 OpenAI 的 response 儲存。
- 模型取 `OPENAI_MODEL`，預設 `gpt-5.5`。不傳 `temperature`（推理模型不接受非預設值）。
- 拒絕：輸出 message 內出現 `refusal` content；`status == "incomplete"` 時依 `incomplete_details.reason` 分成 `content_filter`（內容政策）與其他（截斷）。

## 5. 逾時、重試與安全

- **逾時**：`GENERATION_TIMEOUT_S = 120`。SDK 層設定同樣的 request timeout，外層再用 `asyncio.wait_for` 包住整個 `generate()`（含 SDK 內部重試），保證單次生成最多約 120 秒就結束，不會無限等待。
- **重試**：`MAX_RETRIES = 2`，交給各 SDK 內建機制（連線錯誤、408、429、5xx）。Gemini 對應 `HttpRetryOptions(attempts=3)`。測試以建構子參數 `max_retries=0` 關閉。
- **固定 base URL**：三家都明確指定官方端點（`api.anthropic.com`、`api.openai.com/v1`、`generativelanguage.googleapis.com`），所以 `ANTHROPIC_BASE_URL`、`OPENAI_BASE_URL`、`GOOGLE_GEMINI_BASE_URL` 之類的環境變數不會把使用者的 key 導到別的主機。要接代理或私有閘道時，請改這三個常數並更新本文件。
- **key 不外洩**：
  - provider 物件只把 key 交給 SDK client，自己只留一份用來遮罩錯誤訊息（`scrub()` 把 key 換成 `***`）。
  - 錯誤訊息只帶 HTTP 狀態、固定中文說明，或已遮罩、截斷到 300 字的 API 回傳內容；連線錯誤只帶例外類別名稱。
  - provider 不寫 log；`llm_calls.input` 只存 system、user 與 schema 名稱。
  - 不要在正式環境開 `ANTHROPIC_LOG=debug` 這類 SDK 除錯 log。

### 錯誤對照
| 狀況 | 訊息（節錄） |
|---|---|
| 401／403（Gemini 的「API key not valid」400 也算） | `X API key 無效或沒有權限，請到「設定」頁面更新 key` |
| 404 | `X 找不到模型 …，請確認模型名稱設定` |
| 429 | `X 超過速率或額度限制，請稍後再試` |
| ≥ 500（含 Anthropic 529） | `X 服務暫時無法使用（HTTP …）` |
| 其他 4xx | `X 請求失敗（HTTP …）：<遮罩後的細節>` |
| 逾時 | `X 超過 120 秒未完成，已中止` |
| 連線失敗 | `X 連線失敗：ConnectError` |
| 拒絕／安全政策 | `Claude 拒絕回應這個請求（cyber）…` 等 |
| 截斷 | `X 輸出超過長度上限，內容被截斷` |
| 非 JSON／不是物件／空白 | `X 回傳的不是合法 JSON（第 n 行第 m 欄）` 等 |

## 6. 切換到 Gemini（或其他供應商）

1. 拿到 key 後，二擇一：
   - 在網頁「設定」頁新增個人 key，或由 admin 新增公司 key（建議，key 加密存在資料庫）。
   - 或在 `apps/api/.env` 設 `GEMINI_API_KEY=...`（優先序最低）。
2. 預設供應商改成 Gemini：`.env` 設 `SNIFFALPHA_LLM_PROVIDER=gemini`，重啟 API。也可以不改預設，只在 `POST /api/reports` 帶 `"provider": "gemini"`。
3. 要換模型：`GEMINI_MODEL=gemini-2.5-pro` 之類，重啟即可。
4. 確認：`GET /api/llm/status` 的 gemini 列應為 `available: true`，`key_source` 顯示 key 來源；狀態列不再顯示 `[MOCK]`。

Anthropic、OpenAI 同理（`ANTHROPIC_API_KEY`／`ANTHROPIC_MODEL`、`OPENAI_API_KEY`／`OPENAI_MODEL`）。

## 6.5 Mock 的展示延遲
- `MockProvider(delay_s=None)`：`delay_s` 沒給時讀環境變數 `SNIFFALPHA_MOCK_DELAY_SECONDS`（預設 0）。每次 `generate` 先 `asyncio.sleep(delay_s)` 再回答，讓展示時看得到「生成中」畫面。
- 延遲是**每次呼叫**的：一份深度報告約 10 次呼叫，但同一階段的 skill 平行執行，所以總延遲大約是「階段數 × delay」（目前 3 個階段），不是呼叫數 × delay。
- 非數字、負數、NaN 視為 0；上限 30 秒，避免誤設讓報告卡住。建構時讀一次環境變數，改設定後要重啟 API。
- 測試不受影響：沒設環境變數時是 0；延遲的測試把 `asyncio.sleep` 換成假的函式，不會真的等待。

## 7. 測試

```
cd apps/api
uv run pytest tests/test_llm_providers.py tests/test_llm_keys.py tests/test_mock_provider.py
```

- 三家 SDK 底層都是 `httpx2`（不是 `httpx`），`respx` 攔不到，所以測試用 `httpx2.MockTransport` 做假的 API，透過 provider 建構子的 `http_client` 參數注入。這樣測到的是 SDK 真正送出的 HTTP 請求（URL、header、JSON body），而不只是我們傳給 SDK 的參數。
- `test_llm_providers.py`：請求形狀（模型、schema、system 位置與 cache_control、fallback 設定、沒有 temperature、不送 context）、成功解析、token 計數、拒絕、截斷、非 JSON、HTTP 錯誤、連線錯誤、逾時、暫時性錯誤重試，以及錯誤訊息不含 key。
- `test_llm_providers.py` 另測 Anthropic effort：預設只有 report-writer 送 `high`、其他 step 不送；`effort`／`step_effort` 可覆寫；非法等級在建構時拒絕。
- `test_mock_provider.py`：mock 的 OI 用詞依 derivatives-positioning SKILL 門檻（BTC/ETH 24h 3%／8%、7d 10%／20%；山寨幣 24h 5%／15%、7d 20%／40%），未達門檻寫「增加但未達明顯變動」而不是「沒有明顯變化」；延遲的預設值、環境變數解析與上限。
- `test_llm_keys.py`：解析順序、只用自己的 user key、加密存放、同槽位覆寫、只回 `key_last4`、org key 限 admin、刪除權限、缺 key 的錯誤訊息、`/api/llm/status` 形狀、主 app 掛載與 CSRF。測試用記憶體 SQLite 與自己的 FastAPI app，不依賴 `conftest.py`。
