# 交接：backend-llm（後端 B）

最後更新：2026-12-03 00:24 UTC（Sprint 01.13 decision_count／report_outcome 完成，待主管審查）

## 目前任務：Sprint 01.13 decision_count／report_outcome（截止 00:40 UTC）——已完成，待主管審查
- 契約：CONTRACTS v0.13 §3.9 `decision_count`、§3.10 `report_outcome`。
- `services/scoreboard.py`：
  - `decision_counts(db, report_ids)`：用一次 GROUP BY 查詢算每份報告連結的決策數（所有使用者都算）。`build_scoreboard` 把結果併進每個 ScoreItem 的 `decision_count`；沒有報告時不查。
  - `OUTCOME_FIELDS = (direction, hit, ret_since_pct, frozen, matured)`，三個函式都是「score_item 取這 5 欄」：
    - `outcome_of(report, price_now, now)`：純函式，不打網路。
    - `report_outcomes(db, reports, *, now, fetch_prices)`：未定格報告的 symbol 去重後打一次 ticker。
    - `report_outcome(db, report, *, now, fetch_prices)`：單筆；已定格時不打網路。
  - 三個函式都不觸發定格、不寫 DB；report 為 None 或 type 不是 coin_deep_dive 時回 None。
- 和 backend-quality 的約定：
  - 00:20 我先把介面傳給 backend-quality，對方回覆決策紀錄改用 `outcome_of`。
  - 他們把決策 symbol 和報告 symbol 合併在同一次 ticker 請求裡。
  - **`outcome_of` 的名稱與簽名已經對外承諾，不能改。**
  - 00:23 已回覆對方，確認介面定案。
- 測試 `tests/test_scoreboard.py`：
  - `TestDecisionCount`：跨使用者計數，並用 `before_cursor_execute` 確認只有一次 `FROM decisions` 查詢；空記分板。
  - `TestReportOutcome`：結果與 ScoreItem 一致（含定格）、不觸發定格、None／非 coin 報告、抓價失敗、批次只打一次 ticker、純函式。
  - 原本的欄位集合斷言加上 `decision_count`。
- 驗收（00:23 UTC）：`uv run pytest` 314 passed；`uv run ruff check` 通過。
- 文件：`docs/backend/scoreboard.md`，新增 decision_count 與 report_outcome 兩段，並更新資料流與欄位來源。

## 前一任務：Sprint 01.12 backlog #32 定格失敗冷卻（已完成並提交 4ce554e）
- 問題：永久定格失敗的報告（例如交易對下架）每次請求都佔用 20 筆名額之一。
- `services/scoreboard.py`：
  - 新增 `FreezeFailures` 與全域 `freeze_failures`，只存在行程記憶體、不寫 DB，以 report id 為鍵。
  - 連續失敗 3 次（`FREEZE_MAX_FAILURES`）後冷卻 1 小時（`FREEZE_COOLDOWN`）；成功時清掉計數與冷卻。
  - 冷卻結束後若再失敗，因連續次數仍 ≥ 3，會立刻再冷卻。
  - `pending_freeze(reports, now, failures)` 在切 20 筆之前就排除冷卻中的報告，所以不佔名額。
  - 新增 `candle_closed()`：到期 K 線未收盤的報告不進待定格清單，避免被算成失敗。
  - `freeze_matured(..., failures=None)` 預設用全域實例，測試可傳自己的實例。
  - 常數集中在檔案開頭：`FREEZE_BATCH`、`FREEZE_CONCURRENCY`、`FREEZE_MAX_FAILURES`、`FREEZE_COOLDOWN`。
- 測試 `tests/test_scoreboard.py`：
  - autouse fixture 每個測試前後清空 `sb.freeze_failures`，因為每個測試都是新 DB，id 會重複。
  - 新增 `TestFreezeCooldown` 4 項：連續 3 次失敗後跳過、冷卻結束後重試（假時鐘）、冷卻後再失敗立刻再冷卻且成功會清計數、未收盤不抓也不計數、冷卻中不佔名額讓其他報告補上（走 API）。
  - 已做 mutation 檢查：拿掉冷卻過濾或 `candle_closed` 時，對應測試會失敗。
- 驗收（00:15 UTC）：`uv run pytest` 298 passed；`uv run ruff check` 通過。
- 文件：`docs/backend/scoreboard.md` 到期定格段落（失敗冷卻）與已知限制。

## 前一任務：mock 交叉驗證核心矛盾（已完成並提交 f4c4044）
- 起因：eval runner（`python -m sniffalpha.llm.eval_runner --provider mock`）的 `cross-validation/case-1` 失敗，因為 mock 判 bullish（應為 mixed），也沒引用 `price.volume_zscore_24h`。
- `mock.py`：
  - 新增 `core_contradictions()`，依 cross-validation SKILL 1.1.1「必查組合」前五種偵測，門檻沿用各 SKILL 已定義的值。
  - 含意與主要假說相反時 stance=`mixed`、信心度最多 medium，findings 加「核心矛盾：…」，risks 加解除條件；notes 仍以「主要假說：…」開頭。
  - 矩陣新增「成交量」列（`_volume_row`），放在價格類之後，避免被中性列裁掉。
  - 「避險中的上漲」時選擇權列改為反向，並引用 `options.put_call_oi_ratio`。
- 驗收（00:06 UTC）：eval runner 3 個案例全部 PASS；`mock_compat.py --live` 全部 OK、0 warning；fuzz 0 問題；`uv run pytest` 289 passed；ruff 通過。
- 文件：`docs/backend/report-pipeline.md` Mock 段落的交叉驗證說明。

## 前一任務：Sprint 01.11 記分板 v1 定格（已完成並提交 fcd2a93）
- 契約：CONTRACTS v0.11 §3.9「v1 定格」，ScoreItem 新增 `maturity_at`、`price_at_maturity`、`frozen`。
- `models.py`：只加 `Report.maturity_price`（Float, nullable）。migration `migrations/versions/7c4e2a9d5b10_report_maturity_price.py`（down_revision `1f8ab3823784`，batch_alter_table，可 downgrade）。
- `services/scoreboard.py`：`maturity_close()`（1h K 線，startTime＝到期所在小時開盤，limit=1；未收盤、K 線不符、失敗都回 None）、`freeze_matured()`（每次最多 20 筆、最舊先、並行 5、例外不外拋、最後 commit 一次）、`score_item()` 定格時用 `price_at_maturity` 算 `ret_since_pct`／`hit`。
- 測試 `tests/test_scoreboard.py`：fixture 也替換 `maturity_close`；新增定格寫入 DB 且第二次不再抓、失敗不定格、超過 20 筆下次續補、summary 用定格結果、K 線未收盤／不符／失敗（respx）。舊的 respx 測試加上 klines 503 路由。
- 驗收（23:57 UTC）：`uv run pytest` 278 passed、`uv run ruff check` 通過；temp DB 上 `upgrade_db()`→ downgrade → upgrade 正常；live 抓 BTCUSDT 3 小時前的 K 線收盤 59657.89，當下這一小時回 None。
- 啟動流程：`main.py` lifespan 會呼叫 `upgrade_db()`（alembic upgrade head），重啟 API 即自動加欄位；我沒有動共用 DB，也沒有重啟 :8000（屬 backend-core）。
- 踩坑：舊測試裡已到期的報告會去抓 K 線；respx `assert_all_mocked` 未攔的請求會丟 AssertionError，所以 `freeze_matured` 對單筆抓取用 `except Exception` 吞掉並維持未定格。

## 前一任務：Sprint 01.10（已完成並提交）
- **#15 mock OI 用詞**：`mock.py` 新增 `OI_THRESHOLDS`（照 derivatives-positioning SKILL 表格：BTC/ETH 24h 3%／8%、7d 10%／20%；山寨幣 24h 5%／15%、7d 20%／40%）與 `oi_level`／`oi_phrase`。未達門檻寫「OI 增加但未達明顯變動」，明顯／劇烈照寫；只有價格（1 倍／2 倍 ATR）與 OI 都明顯時才命名象限。7d 6.71% 現在寫「價格在兩倍日波動內持平、OI 增加但未達明顯變動」。
- **#14 mock 延遲**：`MockProvider(delay_s=None)` 讀 `SNIFFALPHA_MOCK_DELAY_SECONDS`（預設 0、非法值 0、上限 30 秒），每次 `generate` 前 `asyncio.sleep`。
- **#7 Anthropic effort**：`AnthropicProvider(effort=None, step_effort=None)`，預設 `DEFAULT_STEP_EFFORT = {"report-writer": "high"}`，其餘 step 不送 effort（沿用 API 預設）。參數位置 `output_config.effort`，依官方 SDK（`BetaOutputConfigParam.effort`）與 claude-api skill 文件。
- 測試：新增 `tests/test_mock_provider.py`（23 項）；`tests/test_llm_providers.py` 加 effort 測試 5 項。
- 驗收（23:45 UTC）：`uv run pytest` 254 passed、`uv run ruff check` 通過；`mock_compat.py --live` 全部 OK、0 warning；fuzz 120 次 0 問題。
- 文件：`docs/backend/llm-providers.md`（Anthropic effort、§6.5 mock 延遲、測試清單）、`docs/backend/report-pipeline.md` Mock 段落的 OI 門檻說明。

## 前一任務：mock 報告改寫（已完成並交付）
- 依 `docs/handoff/crypto-researcher.md`「mock 審閱」20 項、report-writer 1.1.0、derivatives-positioning／cross-market-premium／options-sentiment 1.2.0、daily-brief 1.1.0 改寫 mock。
- 硬性條件結果（23:18 UTC）：`scratchpad/mock_compat.py --live` 的 3 個 eval case、BTC／ETH／SOL 深度報告、晨報全部 passed 且 0 warning；`uv run pytest` 208 passed；`uv run ruff check` 通過。另用隨機刪減／改動證據跑 120 次（`scratchpad/fuzz.py`）沒有例外、沒有 warning。
- 建構子仍無必填參數；`name="mock"`、`model="mock-v1"`、`is_mock=True`、`DISCLAIMER` 不變。
- 概念文件：`docs/backend/report-pipeline.md` 的 Mock 段落已改寫。

### 審閱 20 項狀態
| # | 狀態 | 做法 |
|---|---|---|
| 1 均線排列 | 已修 | `ma_sentence` 依 MA 實際順序選詞；MA50>MA200 時寫「均線尚未形成空頭排列」 |
| 2 支持證據跑到反方 | 已修 | key_evidence／反方都從 `signal_rows` 推導，反方只放反向列 |
| 3 無關新聞與資料限制在反方 | 已修 | 反方不再收新聞與資料限制；資料限制寫進 confidence_reason |
| 4 失敗情境沒證據 | 已修 | 「失敗情境：收盤站回最近上方均線且 OI 24h 轉負」，引用 `price.ma20_1d`、`deriv.oi_change_24h_pct` |
| 5 ATR 停損建議 | 已修 | 波動率改為中性描述 |
| 6 情境含操作建議 | 已修 | implication 只寫結構含意 |
| 7 換算「億」 | 已修 | 不再輸出 OI、總市值、穩定幣金額，只寫變化率 |
| 8 新聞標題數字 | 已修 | 含數字的標題不引用，寫「原文請看證據標籤」 |
| 9 多頭尚未投降 | 已修 | 實作組合；另加「多單爆倉為主＋負基差 → 偏空」；矩陣拆爆倉／基差／多空比三列 |
| 10 key_evidence 放中性項、「低於」言過其實 | 已修 | 只放同向列；資金費率與 7d 平均差距小時寫「相近」 |
| 11 極度恐懼當偏空 | 已修 | 拆「市場風險偏好」與「市場情緒（反向偏多）」兩列 |
| 12 P/C 0.787 寫成平衡 | 已修 | 0.75–0.9 寫「略高於常態，避險需求偏高」 |
| 13 矩陣有持倉列 | 已修 | 持倉不入矩陣 |
| 14 持倉沒說關係 | 已修 | 逐項寫相反／一致／可能對沖（註明假設） |
| 15 情境用 30 日高低點 | 已修 | 用 24h 高低點與最近均線；名稱依方向 |
| 16 「方向反轉」 | 已修 | 失效條件改為明確方向（轉為明顯正值、OI 為正且百分位回升） |
| 17 confidence_reason 沒寫矛盾 | 已修 | 寫支持的 skill、主要矛盾與指向、資料缺口 |
| 18 無關駭客新聞 | 已修 | 排除 cryptography／post-quantum；駭客類只保留提到本幣或主流幣／交易所／DeFi 的標題 |
| 19 持倉檢視有判讀標籤 | 已修 | 持倉檢視逐項列關係，無判讀標籤 |
| 20 「日線趨勢為 down：」 | 已修 | 「日線趨勢向下（down）；…」 |

### 額外（主管 Sprint 01.8 追加）
- 晨報 cross-market-premium、options-sentiment 改為 BTC、ETH 分開判讀（USDT/USD 只寫一次、兩幣溢價只比方向；兩幣方向相反時 mixed）；晨報 BTC、ETH 兩節納入跨市場與選擇權（finding 依第一個證據編號的前綴分節）。
- derivatives 讀 `meta.samples`／`meta.ties`／`meta.coverage_days`（百分位可信度高／中／低）與 `meta.truncated`／`meta.records`（爆倉只寫「最近一段時間」、截斷時依賴爆倉的結論信心度最多 low、「多頭尚未投降」不以爆倉為必要條件並降一級）。meta 的數字不寫進輸出。
- 選擇權加上 DVOL 對 30 日實現波動率（只比高低）與「P/C 為全到期日存量」風險；options 缺資料訊息改為「此幣沒有 Deribit 選擇權資料（僅 BTC / ETH 提供）」。

### 踩過的坑
- validator 的方向詞視窗是數字前 12 字（漲／上升／增加／跌／下降…），改文字後一定要重跑 `mock_compat.py --live`。
- `_section` 的晨報分節依 finding 第一個證據編號的前綴；比較 BTC 與 ETH 的 finding 只會出現在 BTC 節。
- `scratchpad/show.py <dump.json> --sec` 可快速看 `--dump` 產出的報告文字。

### 未做／已知缺口
- 「今日關注」仍是固定模板（價位、資金費率百分位與 OI、消息後續），沒有依當天組合挑選。
- 反方強度只看反向列數量，沒有依證據權重分級。

## 前一任務：Sprint 01.6 訊號記分板 v0（已完成並提交）
- 契約：`docs/CONTRACTS.md` v0.4 §3.9；任務單：`docs/sprints/sprint-01.md` 最後一節。
- 擁有：`services/scoreboard.py`、`routers/scoreboard.py`、`tests/test_scoreboard.py`、`docs/backend/scoreboard.md`。
- 已完成：service、router、`docs/backend/scoreboard.md`；`tests/test_scoreboard.py` 17 項通過（全套 177 通過、ruff 通過）。
- 冒煙（22:56 UTC，暫存 DB、port 8766，不碰共用資料庫）：同步商品 → mock 產生 BTCUSDT、ETHUSDT 深度報告 → `/api/scoreboard` 形狀正確，真實 Binance 現價有填入；`include_mock=false` 回空；未登入 401。
- 尚未完成：127.0.0.1:8000 那台是 22:48 啟動、沒有 reload，當時 router 檔還不存在，所以目前回 404。backend-core 已在 `main.py` 註冊（importlib 方式），**重啟該 server 後**即可驗證。我沒有重啟別人的 server。
- 定義（契約沒寫死的部分）：`matured`／`hits`／`hit_rate` 只算「方向性、已到期、且能判定 hit」的報告，所以 `hit_rate = hits / matured`（對齊 DESIGN.md）；`provisional_hit_rate` 的分母是能判定 hit 的方向性報告；`ret_since_pct == 0` 算未命中；`by_provider` 只列出有報告的供應商；rate 四捨五入到 4 位。
- 現價：`adapters/binance_spot.tickers_24h`，所有交易對去重後一次批次呼叫（TTL 10 秒）；`SourceError` → 全部 `price_now = null`。
- 給 backend-core 的請求：重啟 127.0.0.1:8000 的 API，讓 `/api/scoreboard` 生效（註冊已完成）。

## Sprint 01（LLM 供應商）—已完成並由主管提交

## 任務範圍
見 `docs/sprints/sprint-01.md`「人力與檔案擁有權」。只擁有：
`apps/api/src/sniffalpha/llm/providers/{gemini,anthropic,openai_provider,registry}.py`、`llm/keys.py`、`routers/llm.py`、
`tests/test_llm_providers.py`、`tests/test_llm_keys.py`、`docs/backend/llm-providers.md`。

## 已完成
- `registry.py`：`build_provider(name, *, api_key, model)`（mock → `MockProvider()`；SDK 模組延遲 import）；共用常數 `GENERATION_TIMEOUT_S=120`、`MAX_RETRIES=2`、`PROVIDERS`、`REAL_PROVIDERS`、`PROVIDER_LABELS`；helper `parse_json_object`、`scrub`、`http_error`、`timeout_error`、`connection_error`。
- `gemini.py`：`google-genai` async client、`response_json_schema`＋`application/json`、system_instruction、拒絕／截斷／HTTP 錯誤轉換。
- `anthropic.py`：`client.beta.messages.create`＋`output_config.format` json_schema、`thinking: adaptive`、`fallbacks="default"`（beta `server-side-fallback-2026-07-01`）、system block 帶 `cache_control`、檢查 `stop_reason`（refusal / max_tokens）、不傳 temperature。
- `openai_provider.py`：Responses API、`text.format` json_schema strict、`store=False`、refusal / incomplete 處理。
- 三家都固定官方 base URL、SDK timeout＋外層 `asyncio.wait_for` 硬上限 120 秒、錯誤訊息遮罩 key。
- `keys.py`：`resolve_key`、`key_source`、`resolve_provider(db, user, provider=None)`、`llm_status`、`credential_out`、`list_credentials`、`save_credential`（同槽位覆寫）、`delete_credential`。
- `routers/llm.py`：`GET /api/llm/status`、`GET /api/llm/credentials`、`PUT`＋`POST /api/llm/credentials`、`DELETE /api/llm/credentials/{id}`。
- 測試：`test_llm_providers.py` 46 項、`test_llm_keys.py` 30 項，全部通過；全套 `uv run pytest` 通過、`uv run ruff check` 通過。
- 文件：`docs/backend/llm-providers.md`。
- 冒煙測試（22:42 UTC，暫存 DB、port 8765）：登入 → status → 無 CSRF 的 PUT 得 403 → 存 user gemini key 與 org anthropic key（回應只有末四碼，DB 是 Fernet 密文）→ status 顯示 key 來源 → 用假 key 跑 gemini 與 anthropic 的 daily_brief，兩家真實 API 都有回應（Gemini 400「API key not valid」、Anthropic 401），報告以「API key 無效…」失敗；openai 沒有 key → 400 provider_unavailable；mock daily_brief 照常完成且 validation 通過；DELETE 回 204。server log 與 DB 都找不到明文 key。

## 進行中
（無）

## 下一步（下一輪可做）
- 有真 key 後實測三家：確認 `ReportOutput` schema 被各家結構化輸出接受、120 秒是否夠 report-writer 用（Opus 5.5 預設 effort medium，Gemini Flash 應該夠）。
- 若 120 秒不夠：調 `registry.GENERATION_TIMEOUT_S`，或 Anthropic 改串流（`messages.stream`）。
- 若需要依 provider 設定 effort／thinking 等級，可在 config 新增設定（config.py 歸 backend-core）。

## 重要決策
- `llm/keys.py` 原本由 backend-core 寫了雛形；保留 `resolve_key`、`key_source`、`credential_out` 函式名稱，刪除沒人用的 `effective_default`。
- `/api/llm/status` 的 `default_provider` 回傳設定值，不會因缺 key 自動退回 mock（避免狀態列和報告失敗原因不一致）；`providers` 含 mock 列。
- 同一槽位（user+provider 或 org+provider）只保留一把 key，PUT 覆寫並保留 id。
- PUT 與 POST 都接受（任務單寫 POST/PUT，CONTRACTS 寫 PUT）。
- 固定官方 base URL：沙盒環境有 `ANTHROPIC_BASE_URL`，不固定的話 SDK 會把使用者 key 送到別的主機。
- 測試用 `httpx2.MockTransport`：三家 SDK 都改用 `httpx2`，respx 攔不到。

## 踩過的坑
- `anthropic` 2.16 送 key 用 `Authorization: Bearer`，不是 `x-api-key`。
- `anthropic` SDK 讀 `ANTHROPIC_BASE_URL`；`google-genai` 讀 `GOOGLE_GEMINI_BASE_URL`。
- Gemini 對無效 key 回 400 `INVALID_ARGUMENT`（不是 401），`gemini.py` 特別轉成 key 無效訊息。
- `@router.api_route(methods=["PUT","POST"])` 會產生重複 operation id 警告，改成兩個 decorator 疊加。
- 測試裡 `--noproxy *` 未加引號會被 shell 展開成檔名（冒煙腳本注意）。

## 如何執行與測試
```
cd apps/api
uv run pytest tests/test_llm_providers.py tests/test_llm_keys.py
uv run ruff check
# 冒煙：用暫存 DB 起一個 server
SNIFFALPHA_DATABASE_URL=sqlite:////tmp/x/smoke.db SNIFFALPHA_DATA_DIR=/tmp/x \
SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 SNIFFALPHA_AUTO_SYNC_INSTRUMENTS=false \
uv run uvicorn sniffalpha.main:app --port 8765
```

## 給其他成員的請求
- backend-core（`main.py`）：`routers/llm.py` 已存在，目前的 try/except ImportError 會自動註冊。建議改成一般 import：
  `from .routers import admin, auth, instruments, llm, market, portfolio, reports, snapshots, system, watchlist`，並把 `llm` 加進 `for r in (...)` 的 tuple，刪掉 try/except 區塊。
- backend-core（`services/reports.py`）：`resolve_provider(db, user, provider=None)` 已支援 `provider` 參數，`resolve_report_provider` 的 ImportError / TypeError 後備可以移除，直接 `return resolve_provider(db, user, provider=requested)`（mock 也由它處理）。
- backend-core（`.env.example`、README）：可加一句「LLM key 建議在設定頁輸入；環境變數優先序最低」，並連到 `docs/backend/llm-providers.md` §6。
