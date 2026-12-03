# 交接檔：backend-core（後端 A）

最後更新：2026-12-03 00:24 UTC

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

## Sprint 01.5／01.6／01.7（22:50 起）
已完成：
- 契約 v0.3 新證據（`services/snapshot.py`）：`price.rs_btc_7d_pct`、`deriv.funding_rate_pctl_30d`、`deriv.oi_change_7d_pct`、`cross.usdt_usd`、`cross.coinbase_premium_adj_pct`、`options.dvol_change_24h`、`options.dvol_pctl_30d`；market 快照的 `btc.`／`eth.` 前綴版本（price／deriv）自動帶出（`eth.price.rs_btc_7d_pct` 有值，`btc.` 為 null）。計算方式見 `docs/backend/snapshot-and-evidence.md`。
- 日線指標只用已收盤日 K（`snapshot.closed_daily`，條件：開盤時間 + 1 天 ≤ 現在）；`atr14_1d_pct` 分母與 `trend_1d` 的價格都用最後一根已收盤收盤價；`price.last`、報酬率、`dist_ma200_pct`、`pos_in_30d_range` 仍用即時價。日線證據 `as_of` = 最後一根已收盤 K 的收盤時間，`meta.candles = "closed"`。
- adapters：`deribit.dvol(currency, days=31)`（1h 解析度 744 點，一次回完）；OI 7 日用 `okx.open_interest_history(base, period="4H", limit=43)`（1H 上限 100 筆不夠 7 天）；`coinbase.ticker("USDT")` 取 USDT-USD。
- 新 fixture：`okx_frh.json`（100 期，約 33 天）、`okx_oih_4h.json`、`dvol.json`（31 天）、`cb_usdt.json`；`conftest.py` 依 `period` 回 1H／4H、USDT-USD 走專屬路由。
- 測試：`test_snapshot.py` 新增 `test_v03_evidence_calculations`（逐項對 fixture 重算）、`test_rs_btc_for_altcoin`、market 前綴斷言；`test_reports.py` 兩個 mock 端到端測試與 mock 規則測試加 `validation.warnings == []`、無「億」、BTC 跨市場區塊引用 `cross.coinbase_premium_adj_pct`。
- mock.py（**23:00 起改由 backend-llm 擁有，我不再修改**）在移交前已完成並可 import：`Ev.f` 照抄原值（不換算億、不加千分位）；跨市場改以 `cross.coinbase_premium_adj_pct` 判讀（BTC/ETH 門檻 ±0.05、山寨 ±0.1），引用 `cross.usdt_usd`（<0.995 壓力、0.995–0.999 小幅折價、>1.001 溢價），原始與扣匯差判讀不同時另列一點；衍生品引用 `funding_rate_pctl_30d`（≥90／≤10 標示、≥95 進 risks）與 `oi_change_7d_pct`（搭配 `price.ret_7d` 四象限，變化太小寫「部位變化有限」）；選擇權引用 `dvol_pctl_30d`（主）、絕對水準（輔）、`dvol_change_24h`（指數點，搭配 `price.ret_24h`）、Put/Call 門檻改 0.9／0.75／0.45；價格結構引用 `rs_btc_7d_pct`（ETH 3／8、山寨 5／15 個百分點）；headline facts 改用扣匯差溢價。研究員的 20 項 mock 審查**未處理**，交給 backend-llm。
- `main.py`：`routers.scoreboard` 與 `routers.decisions` 都已改成一般 import 並註冊（23:02）。
- 22:59 重啟 API（127.0.0.1:8000），套用新 validator、新證據、scoreboard；啟動時自動跑了 backend-quality 的 migration `1f8ab3823784 decision log`。`GET /api/scoreboard`（已登入）→ **200**。
- 冒煙（真實資料＋真實 `llm/`，provider=mock，22:59）：BTC 71/71、SOL 64/64、ETH 70/70、每日晨報 96/96，全部 `passed=true`、`warnings=[]`。
- `uv run pytest` 179 passed、`uv run ruff check` 全過（22:58）。

- `docs/backend/snapshot-and-evidence.md`：資料流、已收盤日 K 規則、七項新證據的計算方式、四捨五入表已更新。
- 23:02 再次重啟 API（含 decisions）：`GET /api/scoreboard` → 200、`GET /api/decisions` → 200（皆以 admin 登入）。冒煙：BTC 71/71、SOL 65/65、每日晨報 96/96，`passed=true`、`warnings=[]`、輸出無「億」。
- 23:02 `uv run pytest` 205 passed（含 backend-quality 的 `test_decisions.py`；前一次跑有一個 decisions 測試失敗，單獨重跑與全套重跑都通過，判斷是對方檔案寫到一半）、`uv run ruff check` 全過。

- Sprint 01.5 已被主管驗收並提交。

## Sprint 01.8（23:05 起，契約 v0.6 §5）
已完成：
- market 快照加入 `btc.`／`eth.` 前綴的 cross（`coinbase_premium_pct`、`coinbase_premium_adj_pct`、`usdt_usd`、`okx_binance_spread_pct`）與 options（`dvol`、`put_call_oi_ratio`、`dvol_change_24h`、`dvol_pctl_30d`）。`cross_evidence`／`options_evidence` 新增 `prefix` 參數，label 加幣名，`meta.base` 由 `_tag_base` 補上（coin 快照也有）。`build_market_evidence` 先平行抓 price／deriv／options／market／news／portfolio，再用兩幣最新價平行抓 cross。
- `deriv.funding_rate_pctl_30d` 的 meta 改為 `samples`、`ties`、`coverage_days`（上限 30）、`method`（原本的 `periods` 已改名為 `samples`）。
- 爆倉證據 meta：`records`、`coverage_from`、`truncated`（回傳筆數達 `okx.LIQUIDATION_LIMIT`＝100 且最早一筆仍在 24 小時內）；`okx.liquidations` 明確帶 `limit=100`。實測 23:07：BTC、ETH 的 100 筆都只涵蓋到 21:45，`truncated=true`。
- 測試：`test_liquidation_meta`、`test_liquidation_not_truncated_below_limit`；v0.3 測試改驗 `samples`／`ties`／`coverage_days`；market 快照測試逐項驗兩幣 cross／options 的值、group、`meta.base`，以及沒有未加前綴的 cross／options。
- `docs/backend/snapshot-and-evidence.md` 已更新（百分位 meta、爆倉 truncated、market 快照內容與抓取順序）。
- 23:07 重啟 API：scoreboard、decisions、llm/status、system/sources 都回 200。冒煙（真實資料，mock）：每日晨報（agent 1.1.0）113/113、BTC 80/80、SOL 71/71，全部 `passed=true`、`warnings=[]`。
- `uv run pytest` 207 passed、`uv run ruff check` 全過（23:07）。

## 契約 v0.7 §6.3（23:10）
- `llm/prompt.py`：`EVIDENCE_FIELDS` 加 `meta`；`PROMPT_META_EXCLUDE = {"news": {"url"}}`，只過濾送進 prompt 的副本，快照與報告保存的 meta 不變。
- 測試：`test_prompt_evidence_includes_meta_without_news_url`（單元）；coin 端到端測試從 `llm_calls` 解析 prompt 的 Evidence JSON，確認 derivatives-positioning 拿得到百分位與爆倉 meta、news-triage 的新聞沒有 url 但有 summary。
- `docs/backend/report-pipeline.md` 的 Prompt 組裝段落已更新。
- `uv run pytest` 208 passed、`ruff check` 全過；23:11 重啟 API（scoreboard、decisions、llm/status、system/sources 皆 200）；冒煙（mock）：每日晨報 113/113、BTC 80/80，`passed=true`、`warnings=[]`；實際 `llm_calls` 確認 prompt 帶 meta、新聞無 url。

## 本機執行手冊（23:13 起）
- 新增 `docs/RUNBOOK.md`（我擁有）：事前準備、第一次設定、啟動、LLM key、資料與備份、測試、常見問題、升級。所有指令都在沙盒跑過；WSL 專屬、sudo 系統安裝、遠端安裝腳本（uv、nvm）標「未在沙盒驗證」（auto mode 不允許在沙盒執行 `curl … | sh`）。
- 新增 `scripts/dev.sh`（我擁有）：檢查 uv／node／npm 與 Node ≥ 20.9、缺 `node_modules` 時先 `npm ci`、同時啟動 API 與 `next dev`，Ctrl-C 或任一邊失敗時兩邊一起停；`API_PORT`／`WEB_PORT` 可改 port，前端自動帶 `SNIFFALPHA_API_URL`。
- 根目錄 `README.md` 的「如何執行」改為指向 RUNBOOK。
- 驗證方式：把 repo 複製到 scratchpad（不含 node_modules、.venv、data），在乾淨副本上跑 `uv sync`、`npm ci`、`.env` 產生主金鑰、`create-admin`（新建與重設）、`sync-instruments`、`dev.sh`（8100／3200，含 Ctrl-C 與 port 衝突）、分開啟動、`npm run lint`／`build`、SQLite 備份與還原、e2e 截圖（測試資料庫，40 張，約 1 分鐘）。沒有動到正在跑的 8000 API 與前端團隊的 3100。
- 發現：`next dev` 預設會擋來自 `127.0.0.1` 的開發資源請求（log：`Blocked cross-origin request to Next.js dev resource /_next/hmr from "127.0.0.1"`），頁面無法 hydrate，登入按鈕停在 disabled。RUNBOOK 一律寫 `localhost`；若要支援 127.0.0.1，前端可在 `next.config.ts` 加 `allowedDevOrigins: ["127.0.0.1"]`（前端擁有，未改）。e2e 腳本預設 `WEB_URL=http://127.0.0.1:3000`，搭配預設 host 的 `next dev` 會失敗。

進行中：
- 無。

更正：我 23:01 回報 cross-market-premium SKILL 第二條也寫反，這是錯的。原始溢價約 0、扣匯差溢價為負時，(1+raw)/u − 1 < 0 代表 u > 1，確實是 USDT 溢價。主管只修正了第一條（1.1.1）。

給研究員／主管的發現：
- `llm/skills/cross-market-premium/SKILL.md`「原始溢價與扣匯差溢價的差異」第一條方向寫反：原始溢價為負、扣匯差溢價接近零，代表 Binance 的 USDT 報價偏高，也就是 **USDT 兌美元折價**（`cross.usdt_usd` < 1），不是 USDT 溢價；第二條同理應為 USDT 折價掩蓋（不是溢價）。現值 0.99875 正是這個情況。

## 所有權變動（22:45 起）
- `llm/validator.py`、`tests/test_validator.py` 改由 **backend-quality** 擁有，我不再修改。
- 交接給 backend-quality：在收到所有權變更通知前（22:42），我已把 `validator.py` 改寫成契約 v0.2 版本：移除小數截斷、比對取絕對值、`warnings`（`direction`：數字前 12 字元同子句內的漲／跌類詞或自帶正負號與證據值正負相反，若有同號候選則不警告；`news_number`：只能在 `unit=text` 證據找到的數字，**計為 traced 但加警告**，不影響 passed）。公開介面 `validate_report(output, evidence) -> dict` 不變，多了 `warnings`。請 backend-quality 審視後自行調整；`tests/test_validator.py` 仍是 v0.1 的三個測試（目前全過），尚未涵蓋 warnings。

## 下一步（給接手者）
1. 有真實 LLM key 時，用 `SNIFFALPHA_LLM_PROVIDER=gemini` 跑一份 BTC 深度報告，看 `llm_calls` 與 `validation`。
2. 若想讓前端看得到 mock 的步驟逐一完成，可在 `MockProvider` 加可選的延遲參數（預設 0，建構子仍不可有必填參數）。
3. 見下方 Sprint 02 建議。

## 所有權（23:05 更新）
- `models.py`、`migrations/` 回到我手上（backend-quality 已在 `models.py` 末尾加 `Decision`，migration `1f8ab3823784` 已在）。
- `llm/providers/mock.py` 歸 backend-llm；`llm/validator.py`、`routers/decisions.py` 等歸 backend-quality；`routers/scoreboard.py`、`services/scoreboard.py` 歸 backend-llm。

## 與 backend-llm 的介面
- 報告流程透過 `services/reports.py::resolve_report_provider` → `llm.keys.resolve_provider(db, user, provider=body.provider)` 取得 provider；`ProviderError` → 400 `provider_unavailable`。
- **已搬給 backend-llm 的檔案**：我先前寫的 key 解析程式（`resolve_key`、`key_source`、`effective_default`、`credential_out`）已從 `llm/credentials.py` 原樣搬到 `llm/keys.py`，之後由 backend-llm 接手；我不再修改。`llm/providers/__init__.py` 不再含 factory，只匯出 base 型別與 `MockProvider`。
- `MockProvider()` 無參數；屬性 `name="mock"`、`model="mock-v1"`、`is_mock=True`；`async generate(LlmRequest) -> LlmResult`。
- `LlmRequest`（`llm/providers/base.py`）：`step`、`system`（base.md）、`user`（skill 本文＋Task Context＋Evidence＋Upstream）、`schema_name`、`schema`（`llm/schemas.py::strict_json_schema` 產生的內嵌、全 required、additionalProperties=false 的 JSON Schema）、`context`（只給 mock 用，真供應商不要送出）。
- 真供應商應回 `LlmResult(text, data, model, input_tokens, output_tokens)`；失敗丟 `ProviderError`（訊息可顯示）。

## Sprint 01.9 事件雷達 v0（23:15 起，契約 v0.9 §3.11）
已完成：
- `services/radar.py`、`routers/radar.py`（`GET /api/radar`，登入；省略 symbols 掃觀察清單前 20 檔；超過 20 檔 400 `too_many_symbols`；無法解析的 symbol 只進 `errors`）、`main.py` 註冊。
- 八個訊號依 v0.9 表格實作（**以契約表格為準，研究員訊息中與表格不同的部分不採用**）；門檻集中在 `radar.py::THRESHOLDS`，`docs/backend/radar.md` 有對照表。
- hack_news 另外要求標題提到該幣（`rss.matches_coin`），避免整批幣一起被掛上同一則駭客新聞。
- 速率限制：`adapters/http.py::RateLimiter`（滑動視窗，快取未命中才取配額）；OKX rubik 5/2s、funding-rate-history 10/2s、其他 20/2s；Coinbase 10/1s。測試時 `conftest.py` 關閉並清雷達快取。
- `snapshot.deriv_evidence(light=True)`：雷達只抓資金費率、費率歷史、1H OI 歷史。`snapshot.usdt_evidence()` 讓穩定幣訊號只算一次。
- `tests/test_radar.py`：15 個測試（每訊號觸發／不觸發、事件格式與排序、端點、快取、symbols 驗證、401、失敗隔離、depeg 只回報一次、限流器）。
- 23:37 重啟 API；`/api/radar` 200（冷 2.2 秒、快取 0.004 秒）；scoreboard、decisions、system/sources 200。實測觀察清單 5 檔只出現 ETH hack_news medium（Cointelegraph 一則舊 Bybit 事件回顧標題，title 有「（待確認）」）。
- `uv run pytest` 223 passed、`ruff check` 全過（23:37）。
- 延到 Sprint 02：中價與 as_of 時間差檢查、`first_seen_at`／退出門檻、上下架公告。
- `_Ev` 沒有 `as_of` 方法了（v0.9 拿掉穩定幣與價差的時間差檢查後不再需要）。

## Sprint 01.10（23:43 起，截止 00:25）
已完成：
- **#22 hack_news 回顧報導過濾**（契約 v0.10，研究員三步驟規則）：`radar.classify_hack_headline(title, base)` 回 `victim`／`stolen_dump`／`incidental`／None。步驟 1 回顧／後續字詞（`HACK_RETROSPECTIVE`）、步驟 2 after 子句＋即時反應動詞、步驟 3 受害者歸屬（A 類資產／V 類受害者，大幣只認鏈詞）。high 只看 victim 新聞的媒體數。關鍵字加 hacker、hackers、drain、drains。我加的兩點：A 類位置的幣名後 0–2 字內接鏈詞仍算受害者（「hack of Solana bridge」）；「順帶提到」需關鍵字與幣名同子句（主管先前的保守規則）。細節與表格在 `docs/backend/radar.md`。
- 測試：`tests/test_radar.py::HACK_CASES`（研究員 P1–P3、N1–N3、X1–X8 與中文回顧例句，含 THORChain 標題不觸發）、`test_hack_news_severity_by_attribution`。
- 用 23:51 的 122 則真實新聞驗證：8 則含關鍵字的標題全部不觸發（THORChain、Binance 法院令、資金歸還等）。
- **#16 OKX 爆倉分頁**：`okx.liquidations(base, since_ms)` 回 `(details, truncated)`；整頁滿 100 筆且最早一筆仍在 24h 內就用 `after=<最早 ts>` 往回翻，最多 3 頁（`LIQUIDATION_MAX_PAGES`）。實測 OKX `after` 不含該毫秒。第 2、3 頁失敗保留已取得的頁並標 truncated。`snapshot.deriv_evidence` 傳入 24h cutoff；note 文字改為每頁 100 筆、最多 3 頁。
- conftest 的爆倉 fixture 依 `after` 平移（模擬更早的頁），預設情境 3 頁都在 24h 內 → truncated true、records 300。新增測試：不足一頁、超出 24h 停止翻頁（驗證 `after` 參數與 records／coverage_from）、後續頁失敗。
- 實測 23:51：BTC 300 筆只涵蓋到 21:45，`truncated=true`。
- `docs/backend/snapshot-and-evidence.md` 爆倉段落、`docs/backend/radar.md` hack 判定章節與門檻表已更新。
- `uv run pytest` 266 passed、`ruff check` 全過；23:51 重啟 API，`/api/radar` 200（觀察清單 5 檔目前無事件）、snapshots／scoreboard／decisions／system/sources 200。
- 23:52 依研究員更正收窄步驟 1 的三個詞：`audit*` → `audit* finds|found|reveals|flags`；`disclos*` → `responsibly disclosed|disclosure program|bug disclosure`；`fixed` → `bug/vulnerability/flaw/issue (was|has been) fixed`、`fixed the/a bug…`。補 3 句應保留、2 句應排除的測試；radar.md 記錄 8 則真實新聞都不是被掃描幣種的新事件。266 passed、ruff 全過、23:52 重啟 API，`/api/radar` 200。
- 未做：市場層級 `exchange_hack`（backlog #25）。

## Sprint 01.11（23:55 起，截止 00:30）
已完成：
- **#25 `exchange_hack` 市場層級訊號**（契約 v0.11）：`radar.market_news_items()` 讀 48h 全部 RSS（不依幣種、不截前 10 則），`exchange_hack(ev)` 每家交易所最多一筆，`id = exchange_hack:{slug}`。兩家以上媒體且都在 24h 內為 high，其餘 medium＋「（待確認）」。和 stablecoin_depeg 在 `_market_events()` 平行執行，各自失敗只記 log。
- 判定 `exchange_victims(title)`：先走 `is_hack_followup`（從 `classify_hack_headline` 抽出的步驟 1、2），再套研究員規則：整句排除、F1／F3／F4／F6 單次排除、V1／V2／V3 受害者。我另外補一條 F1：資金移動動詞後 4 字內接 at／on／out of 等再接交易所，也算去向。
- 交易所清單 45 家（`EXCHANGES`，研究員提供），文件 `docs/backend/radar.md` 有表格；Gemini 遇到 Google／AI 等字不算。
- 與 hack_news 的交叉規則：標題有交易所受害者時，`{coin} (hot|cold)? wallet` 不算幣種受害者，「順帶提到」也不觸發。
- 空觀察清單：`scanned=[]`，市場層級訊號照常；快取 key 是空集合。
- `_sort_key` 多加 `id`，同級多家交易所的順序固定。
- 測試：`EXCHANGE_CASES`（研究員例句＋7 則真實 Binance／Bybit 後續報導）、`test_exchange_hack_severity`、`test_exchange_hack_cross_rule_with_hack_news`、`test_exchange_hack_scanned_with_empty_watchlist`。
- 00:03 依研究員增補清單到 54 家：台灣 BitoPro／幣託、MaiCoin／MAX Exchange／MAX 交易所、ACE Exchange／ACE 交易所；Indodax、Bitpanda、Bitso、HashKey Exchange／Global、BTSE、Bitunix；簡體與中文別名（币安、欧易、火币、芝麻開門）；Binance U.S.。單獨的 MAX、ACE、HashKey 不算。補 5 句測試。00:03 全套 289 passed（第一次跑有 4 個 `test_eval_runner.py` 失敗，是 backend-quality 寫到一半的新檔，重跑全過）；00:02 重啟 API，`/api/radar` 200。
- `uv run pytest` 287 passed、`ruff check` 全過；00:00 重啟 API，`/api/radar` 200，目前無事件（111 則真實新聞中 7 則交易所相關駭客新聞都是後續報導）。

## Sprint 01.12（00:10 起，截止 00:35）
已完成：
- **#33 重構**：hack 標題判定（`HACK_KEYWORDS`、`MAJORS`、`HACK_*`、`is_hack_followup`、`classify_hack_headline`、`EXCHANGES`、`EXCHANGE_*`、`exchange_victims`）搬到 `services/hack_headlines.py`；`radar.py` 由它 import（`radar.classify_hack_headline` 等名稱仍可用），`THRESHOLDS["hack_keywords"]` 指向 `HACK_KEYWORDS`。行為不變，既有測試未修改即通過。
- **#18 跨來源中價**（契約 v0.12 §5）：`binance_spot.book_ticker`（新）、`coinbase.ticker`、`okx.spot_ticker` 回傳附 `fetched_at`（`http.fetched_at(url, params)`，由快取項目的寫入時間換算）。`snapshot.cross_evidence` 三項價格證據改用中價，缺買賣價退回成交價；meta 加 `price_basis`、`as_of_gap_s`。雷達 `THRESHOLDS["cross_max_gap_s"] = 30`，三個跨來源訊號在 gap > 30 時不觸發（null 照常判斷）。`cross.usdt_usd` 單一來源，維持成交價、沒有 gap。
- conftest 加 bookTicker 路由（取 bn_tickers.json 的 bid/ask）。新測試：`test_cross_prices_use_mid`、`test_cross_prices_fall_back_to_last`、`test_cross_signals_skip_large_source_gap`。
- 文件：`snapshot-and-evidence.md` 跨來源價格段落、`radar.md` 門檻表 `cross_max_gap_s` 與模組位置。
- `uv run pytest` 298 passed、`ruff check` 全過（00:16）。第一次全套跑時 `test_scoreboard.py` 有 3 個失敗，當時 backend-llm 正在改那個檔，重跑全過。00:17 重啟 API；radar、coin／market snapshots 200；實測 BTC、SOL、ETH 三項跨來源證據都是 `price_basis=mid`、`as_of_gap_s` 0–0.1 秒。

## Sprint 01.13（00:19 起，截止 00:40）
已完成：
- **#19 `first_seen_at`**：`radar._seen`（行程內，事件 id → 首次／最後出現時間）、`track_first_seen(events)` 在每次 scan 回傳前執行（快取命中也執行，只更新最後出現時間）；最後出現距今超過 15 分鐘（`FIRST_SEEN_KEEP`）的紀錄刪除，再出現視為新事件。「消失」以最後被看到的時間起算，因為不同掃描範圍沒看到不代表消失。時間來源 `radar._now()`，測試用假時鐘；`clear_cache()` 也清登錄表。
- **#29 平台幣事件**：`hack_headlines.PLATFORM_TOKENS = {"binance": ("BNB",)}`（研究員 00:20 依 Binance exchangeInfo 確認，主管裁定只收這筆；結構是 slug → base tuple，可再加）。`radar.platform_token_events` 在市場層級 `exchange_hack` 成立且平台幣在掃描範圍時，另出 `exchange_hack:{slug}:{SYMBOL}`，severity／evidence 同市場層級，title「平台幣曝險：{交易所} 疑似遭駭」。
- 測試：`test_first_seen_at_tracking`（首次、15 分鐘內再出現沿用、超過 15 分鐘視為新事件、剛好 15 分鐘仍沿用）、`test_first_seen_at_survives_result_cache`、`test_platform_token_event`（觀察清單含 BNB 觸發、只有 BTC／SOL 不觸發）、`test_platform_token_only_for_listed_exchanges`（Binance.US 不觸發 BNB、Bitget 沒有平台幣事件）。
- `docs/backend/radar.md`：平台幣一節（對照表與不收錄清單）、first_seen_at 一節。
- `uv run pytest` 314 passed、`ruff check` 全過（00:23）；00:24 重啟 API，radar、snapshots、scoreboard、decisions、system/sources 皆 200。

## 給其他成員的請求
- backend-quality：契約 §4.3 對 `news_number` 是否算 traced 的寫法有歧義（「必須能對應到數值證據」vs.「警告不影響 passed」）；我的實作是算 traced＋警告，請與主管確認。

## Sprint 02 建議（來自 docs/RESEARCH_NOTES.md §0 與 (a)，以及主管指示，非快速修正）
- Anthropic `output_config.effort` 可設定，report-writer 預設 `high`（主管 22:47 指示，屬 backend-llm 的 provider 檔案＋報告流程需傳遞步驟資訊）。
- ReportOutput 加 `data_gaps: [str]`（§0 #8）。
- 檢查器加簡體字偵測與禁用字詞（保證、必漲、必跌）掃描（§0 #9）。
- 證據 `meta.stale`：來源 `as_of` 與快照時間差過大時標記（陷阱 #9）。
- 新證據：`rs_btc_30d_pct`（7 日版已在 v0.3 完成）、`price.trend_1w`、`price.ma20_1w`、`price.dist_ath_pct`（近 1000 日高點）；`pos_in_30d_range` 的 meta 附區間寬度。
- 爆倉資料多來源（目前只有 OKX，且 API 一次最多 100 筆；可考慮用 `after` 分頁補滿 24 小時）。
- 證據 `meta` 標示來源家族（避免同源指標被當獨立印證）。

## 重要決策
- 時間欄位存 naive UTC，輸出一律 `timeutil.iso()`（`...Z`）。
- 證據值為 null 時仍保留該筆證據（讓 skill 知道缺資料），錯誤寫進 `Snapshot.errors`。
- OI 24h 變化用「以幣計」（oiCcy）避免價格變動混入；meta.basis = coin。
- 資金費率標籤依 OKX 實際週期（fundingTime 差）顯示，meta.interval_hours。
- validator 支援 億/萬/兆/K/M/B/T 與 bp 單位換算；字串證據（新聞標題）裡的數字也算可追溯。

## 踩過的坑
- OKX `rubik/stat/contracts/open-interest-history` 的 `limit` 上限 100（1H 只涵蓋約 4 天），7 日變化改用 4H×43。
- OKX `funding-rate-history` 一次最多 100 期：8 小時週期約 33 天；1 小時或 4 小時週期的幣種涵蓋不到 30 天，`meta.coverage_days` 會小於 30。
- `from .routers import x` 在模組不存在時丟的是 `ImportError`（不是 `ModuleNotFoundError`），可選路由要用 `importlib.import_module` 才能精確判斷。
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
