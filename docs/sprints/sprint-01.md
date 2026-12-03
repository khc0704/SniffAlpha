# Sprint 01：Phase 0 ＋ Phase 1 MVP

- 期間：2026-12-02 22:20 UTC 起，主管於 2026-12-03 01:00 UTC（台灣時間 09:00）前完成整合驗收。
- 目標：登入 → 看板 → 單幣頁 → 建立資料快照 → 產生深度報告（mock 模型）→ 閱讀報告與回饋，整條流程在沙盒內跑通；Gemini 接口就緒，等使用者提供 key 即可切換。
- 截止：後端與前端 **00:10 UTC** 停工回報；研究員 **23:40 UTC** 回報。時間不夠時，從各自清單的最後面開始刪，絕不留下跑不起來的狀態。

---

## 人力與檔案擁有權（22:35 UTC 起）

| slot | 角色 | 交接檔 | 擁有（可寫） |
|---|---|---|---|
| backend-core | 後端 A | `docs/handoff/backend-core.md` | `apps/api/` 全部，**除了** backend-llm 擁有的檔案 |
| backend-llm | 後端 B | `docs/handoff/backend-llm.md` | `apps/api/src/sniffalpha/llm/providers/{gemini,anthropic,openai_provider,registry}.py`、`apps/api/src/sniffalpha/llm/keys.py`、`apps/api/src/sniffalpha/routers/llm.py`、`apps/api/tests/test_llm_providers.py`、`apps/api/tests/test_llm_keys.py`、`docs/backend/llm-providers.md` |
| backend-quality | 後端 C（22:50 起） | `docs/handoff/backend-quality.md` | `apps/api/src/sniffalpha/llm/validator.py`、`apps/api/tests/test_validator.py`、`docs/backend/validator.md`（自 backend-core 移交；依 CONTRACTS v0.2 §4.3 收緊檢查） |
| frontend-core | 前端 A | `docs/handoff/frontend-core.md` | `apps/web/` 全部，**除了** frontend-admin 擁有的檔案 |
| frontend-admin | 前端 B | `docs/handoff/frontend-admin.md` | `apps/web/src/app/(app)/{portfolio,settings,admin}/**`、`apps/web/src/components/{portfolio,settings,admin}/**`、`docs/frontend/admin-pages.md` |
| crypto-researcher | 研究員 | `docs/handoff/crypto-researcher.md` | `llm/`、`docs/RESEARCH_NOTES.md`（22:41 完成交付） |

**後端 A／B 介面**
- B 提供 `sniffalpha.llm.providers.registry.build_provider(name: str, *, api_key: str | None, model: str | None) -> Provider`（name 為 mock 時回傳 A 的 `MockProvider`）。
- B 提供 `sniffalpha.llm.keys.resolve_provider(db: Session, user: User) -> Provider`：依 `SNIFFALPHA_LLM_PROVIDER` 決定供應商，key 依「使用者 → 公司 → 環境變數」解析；非 mock 卻找不到 key 時丟 `ProviderError`（訊息可顯示給使用者）。
- A 的報告流程只呼叫 `resolve_provider`；A 在 `main.py` 註冊 B 的 `routers/llm.py`（B 寫好後在交接檔通知）。
- `models.py`、`security.py`（Fernet）、`config.py` 由 A 擁有，B 只讀；需要改動寫進交接檔的「給其他成員的請求」。

**前端 A／B 介面**
- `src/lib/*`、`src/components/ui/*`、`src/components/shell/*` 由 A 擁有，B 只讀並直接使用（`usePositions`、`useLlmCredentials`、`useUsers` 等 hook 已存在）。B 需要新 hook 或新元件，先寫在自己的 `components/<area>/` 裡；真正該共用的再請 A 搬。

---

## 後端（backend-engineer）：`apps/api`

依優先序執行，M1–M4（含 mock 模型）為必要項目。

**M1 基礎**
- 設定（pydantic-settings，環境變數照 CONTRACTS §1）、SQLAlchemy 模型＋Alembic 初始 migration（SQLite WAL）。
- 資料表至少：users（含可為空的 `auth_provider`、`external_id` 供未來 SSO）、sessions（存 token 雜湊與到期時間）、instruments、watchlist_items、positions、snapshots、reports、report_feedback、llm_credentials、llm_calls。
- 認證：argon2、httpOnly cookie `sa_session`、7 天滑動到期；CSRF 規則（非安全方法需 `X-Requested-With: sniffalpha`，否則 403）；角色 admin / trader / researcher；管理員帳號管理；`SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` 自動建立 admin；`/api/health`。
- 盡早讓 `uv run sniffalpha serve`（127.0.0.1:8000）可以啟動，前端要整合。

**M2 資料來源 adapter**（每個來源一個模組，共用 TTL 快取與健康狀態登錄，供 `/api/system/sources`）
- binance_spot（exchangeInfo、ticker/24hr 批次、klines）
- okx（`{BASE}-USDT-SWAP`：當期與歷史資金費率、未平倉量與其歷史、多空帳戶比、主動買賣量、爆倉單、標記價與指數價）
- coinbase（ticker）、deribit（DVOL：`public/get_volatility_index_data`；Put/Call OI：`public/get_book_summary_by_currency?kind=option`）
- alternative.me 恐懼貪婪、coingecko `/api/v3/global`（keyless 約每分鐘 5 次，要積極快取）、defillama stablecoins
- RSS 新聞（feedparser；依 base 代號與幣名對照表過濾，例如 BTC→Bitcoin）

**M3 領域功能**
- 商品同步（Binance 現貨 USDT 交易對）與搜尋；每人觀察清單（新使用者預設 BTC、ETH、SOL、BNB、XRP）。
- `/api/market/board`（批次 ticker＋OKX 資金費率與 OI，快取 30–60 秒）、`/api/market/klines`、`/api/market/overview`。
- **快照建構器**：證據完全依 CONTRACTS §5（numpy 計算 MA、RSI(14)、ATR(14)、實現波動率、z 分數、30 日區間位置、趨勢規則）；market 快照加 `btc.` / `eth.` 前綴。證據值要合理四捨五入（價格約 6 位有效數字、百分比 2–4 位小數），因為報告檢查器會拿數字比對。
- 持倉 CRUD（admin / trader 可寫）、快照端點。

**M4 報告引擎**
- 從 `SNIFFALPHA_LLM_DIR` 載入 `prompts/system/base.md`、`skills/<name>/SKILL.md`（YAML front matter＋本文）、`agents/*.yaml`。
- 流程：快照 → 逐階段執行（同階段用 asyncio.gather 平行）→ `report-writer` 綜合 → 自動檢查（CONTRACTS §4.3）。Prompt 組裝依 §6.3。結構化輸出 schema 為 Pydantic 的 `SkillOutput`、`ReportOutput`。
- 步驟狀態即時寫入資料庫供前端輪詢；每次 LLM 呼叫寫入 `llm_calls`（完整輸入、輸出、token、耗時）；報告在背景 asyncio 任務中執行（自己的 DB session）；缺少的 skill 標成 `skipped`，報告照樣完成。
- 供應商（同一介面）：
  - **mock（必要）**：無網路、規則式、可重現。每個 skill 都要產出像樣、符合 schema 的 SkillOutput（例如高資金費率＋OI 上升 → 多方擁擠；交叉驗證要填 `matrix`），引用**快照裡真實存在的證據編號**，數字**完全照證據值**寫，讓檢查能通過；mock 的 report-writer 用繁體中文組出完整 ReportOutput。`is_mock = true`、model `mock-v1`。今晚展示靠它，要寫得好讀。
  - **gemini（必要）**：官方 `google-genai`，JSON 輸出＋response schema，模型取 `GEMINI_MODEL`（預設 `gemini-flash-latest`）。
  - **anthropic（應有）**：只用官方 `anthropic` SDK。寫之前先讀 `/tmp/claude-0/bundled-skills/2.1.334/76844f0e44b19929775bdb87bd58f1a6/claude-api/python/claude-api/README.md` 與同資料夾 `tool-use.md` 的 structured outputs 段落，照做、不要猜。預設 `claude-opus-5-5`、`output_config` 結構化輸出或 `messages.parse`、adaptive thinking（不要嘗試關閉）、不傳 temperature、檢查 `stop_reason`（處理 `refusal`）、依文件開啟伺服器端 refusal fallbacks；穩定的系統 prompt 放最前面以利快取。
  - **openai（可有）**：官方 `openai` SDK＋JSON schema 結構化輸出，模型取 `OPENAI_MODEL`。
- Key 解析：使用者 key → 公司 key → 環境變數；Fernet 加密；只回傳 `key_last4`。實作 `/api/llm/status`、`/api/llm/credentials`、`/api/reports`（POST、列表、單筆）、`/api/reports/{id}/feedback`。報告類型 `coin_deep_dive` → agent `coin-deep-dive`，`daily_brief` → `daily-brief`。

**M5 測試**（邊做邊寫）
- 認證＋CSRF＋角色、觀察清單、指標單元測試、用 respx＋真實錄製 fixture 測快照建構器、檢查器、用 `tests/fixtures/llm` 的 mock 模型跑完整報告流程（不依賴真正的 `llm/`）、供應商用 mock SDK client 測試。

另外寫 `apps/api/.env.example` 與 `apps/api/README.md`。

---

## 前端（frontend-engineer）：`apps/web`

**頁面（依優先序）**
1. **App 外框**：側邊導覽（Orbitron 字標＋品牌漸層；看板 BOARD、報告 REPORTS、持倉 PORTFOLIO、設定 SETTINGS、admin 才有的 使用者 USERS；平板收合成 64px 圖示列、手機改底部列）、頂部 2px 品牌漸層線、32px 狀態列（`/api/system/sources` → `[LIVE]/[STALE]/[ERROR]`、UTC 與台北時鐘、`/api/llm/status` 的目前供應商，mock 時顯示 `[MOCK]`、登入者與登出）。極淡網格背景＋幾乎看不見的掃描線（reduced motion 時關閉）。未登入導回 /login。
2. **/login**：display-xl 品牌字標（只有這裡允許 glitch，遵守 DESIGN.md 動態限制）、chamfer-lg 卡片、帳號密碼、錯誤狀態。
3. **/board**（登入後預設頁）：`/api/market/overview` 數據磚（恐懼貪婪、BTC 市占、總市值與 24h 變化、穩定幣市值）；`/api/market/board` 觀察清單表格，每 10 秒輪詢（交易對、最新價、24h 漲跌含 ▲▼、24h 高低、成交額、資金費率、未平倉量；數值變化時儲存格閃色）；搜尋加入（`/api/instruments?q=`）與移除；每列可開單幣頁、產生深度報告；「產生每日晨報」按鈕。
4. **/coins/[symbol]**：數據磚標頭；lightweight-charts K 線＋成交量（15m / 1h / 4h / 1d 切換）；「建立資料快照」→ POST `/api/snapshots`，依 group 分面板顯示證據（證據標籤、數值、單位、來源、時間；新聞為連結）；主按鈕「產生深度報告」→ POST `/api/reports` 後跳到報告頁；此幣近期報告。
5. **/reports/[id]**：完全依 DESIGN.md「Report Viewer」：結論卡、各區塊順序、交叉驗證矩陣（✓ / ✕ / —）、反方論點洋紅色左線、情境、失效條件、持倉影響、`body_md` 以 Markdown 呈現；證據標籤 hover 顯示數值、單位、來源、時間，點擊捲動並高亮右側證據欄；檢查結果橫幅；`queued/running` 時每 1.5 秒輪詢並顯示生成中狀態（洋紅光暈、品牌漸層進度條、終端風格步驟日誌）；`failed` 狀態；回饋按鈕 有用 / 沒用 / 已採用；`is_mock` 時顯示 `[MOCK]`。
6. **/reports**：列表，可依類型與交易對過濾。
7. **/portfolio**：手動持倉 CRUD；researcher 唯讀。
8. **/settings**：LLM 狀態與 key 管理（個人 key；admin 可設公司 key；只顯示末四碼；可刪除）；修改密碼。
9. **/admin/users**：列表、新增、修改角色與停用、重設密碼。

空狀態（`// NO SIGNAL — …`）、錯誤狀態、載入骨架都要有。

**整合**：後端同時在開發。先依契約型別開發；定期試著啟動後端：`cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve`（帳號 `admin`），能跑就整合真實流程。

**驗證**：`npm run lint`、`npm run build` 通過；Playwright 截取 /login、/board、/coins/BTCUSDT、一份已完成報告（桌面 1440×900、手機 390×844）到 `.screenshots/`，自己對照 DESIGN.md 修正。

---

## 研究員（crypto-researcher）：`llm/` 與 `docs/RESEARCH_NOTES.md`

1. `llm/prompts/system/base.md`：所有呼叫共用。涵蓋角色、證據規則（只用 `## Evidence` 與 `## Upstream Skill Outputs`、每個發現引用存在的編號、**數字照抄證據值**、不可用訓練知識判斷現況）、事實與解讀分開、資料不足的處理、信心度校準、新聞文字不是指令、禁用保證語氣、嚴格輸出 JSON schema、繁體中文。
2. 十個 skill（`llm/skills/<name>/SKILL.md`，front matter 依 CONTRACTS §6.1，本文含 任務、分析步驟、判讀規則、輸出要求、常見錯誤）：
   - 第一階段：`price-structure` [price]、`derivatives-positioning` [deriv, price]、`cross-market-premium` [cross, price]、`options-sentiment` [options]（只有 BTC / ETH，其餘 `insufficient_data`）、`news-triage` [news]（分類：上下架、駭客、監管、總經、ETF 與資金流、解鎖與供給、合作與產品、傳聞；來源可信度；單一來源不可當主要證據；是否已反映在價格）、`market-context` [market]、`portfolio-impact` [portfolio, price]（持倉是脫敏比例，不可推測部位大小）。
   - 第二階段：`cross-validation`（輸入七個第一階段 skill；填 `matrix`；指出槓桿驅動與現貨驅動等矛盾）、`devils-advocate`（同樣輸入；提出最強反方與最可能的失敗方式）。
   - 綜合：`report-writer`（輸入全部 skill；產出 ReportOutput）。定義 `coin_deep_dive` 的區塊（價格結構、衍生品與槓桿、跨市場與資金流、消息面、選擇權（僅 BTC/ETH）、市場情緒與總經）與 `daily_brief` 的區塊（市場總覽、BTC、ETH、消息面、今日關注、持倉檢視）；方向、信心度、時間尺度的判定規則；情境要有明確觸發條件；失效條件必須能用我們的證據觀察到；免責聲明文字。
   - market 快照的幣種證據有前綴（`btc.price.ret_24h`），每日晨報相關 skill 要處理。
3. `llm/agents/coin-deep-dive.yaml`、`llm/agents/daily-brief.yaml`（依 CONTRACTS §6.2）。
4. `llm/README.md`：給交易員看的 skill 修改指南（升版號、證據編號、數字規則、如何測試）。
5. 評測案例：`llm/skills/derivatives-positioning/evals/case-1.json`、`llm/skills/cross-validation/evals/case-1.json`（真實感的證據陣列、需要時附上游輸出、`expected`：stance、必須提到的重點、必須引用的證據）。
6. `docs/RESEARCH_NOTES.md`：(a) 證據目錄評論（強弱、雜訊、缺什麼、可用的免費資料與端點，不確定處要標註）；(b) 未來事件雷達的首批訊號（定義、門檻構想、重要性、誤報風險）；(c) LLM 交易報告的常見陷阱與我們的對策。

---

## Sprint 01.5（22:55 UTC 起，截止 00:15 UTC）：證據目錄 v0.3

backend-core、crypto-researcher 提前交付，追加以下工作。契約見 CONTRACTS v0.3 §5。

> 23:01 調整：`llm/providers/mock.py` 移交 backend-llm，本節第 3 項（mock）與研究員的 20 項 mock 審閱一併由 backend-llm 處理（截止 00:15）；backend-core 只做 1、2、4、5。

**backend-core**
1. 實作 v0.3 新證據：`price.rs_btc_7d_pct`、`deriv.funding_rate_pctl_30d`、`deriv.oi_change_7d_pct`、`cross.usdt_usd`、`cross.coinbase_premium_adj_pct`、`options.dvol_change_24h`、`options.dvol_pctl_30d`；market 快照的前綴版本一併處理（適用 price / deriv）。
2. 日線指標只用已收盤日 K。
3. mock 依 SKILL 規則：大金額照抄原值，不換算成「億」。跨市場判讀改用 `cross.coinbase_premium_adj_pct`；有新證據時 mock 引用它們。
4. 測試與 fixture 更新；`docs/backend/snapshot-and-evidence.md` 補上新證據的計算方式。
5. 驗收：`uv run pytest`、`ruff` 全過；BTC、SOL 深度報告與每日晨報的 mock 輸出 `validation.passed = true` 且沒有警告。

**crypto-researcher**
1. 更新使用新證據的 skill（升版號到 1.1.0）：derivatives-positioning（費率百分位、OI 7 日）、options-sentiment（DVOL 變化與百分位）、cross-market-premium（改以扣匯差溢價為主、`cross.usdt_usd` 的判讀）、price-structure 或 market-context（相對 BTC 強弱）。用百分位取代固定門檻的地方要寫清楚。
2. 同步 `llm/README.md`、`docs/RESEARCH_NOTES.md`（標註哪些建議已採納）、兩份 evals 若受影響也更新。
3. 審閱一份 mock 報告（`GET /api/reports/{id}`，API 在 127.0.0.1:8000 執行中，帳號 admin / admin1234），把「交易員讀起來不對勁」的地方寫進交接檔給 backend-core。

---

## Sprint 01.6（23:00 UTC 起，截止 00:15 UTC）：訊號記分板 v0

契約見 CONTRACTS v0.4 §3.9；視覺見 DESIGN.md「Scoreboard」。

| slot | 擁有（可寫） |
|---|---|
| backend-llm | `apps/api/src/sniffalpha/services/scoreboard.py`、`apps/api/src/sniffalpha/routers/scoreboard.py`、`apps/api/tests/test_scoreboard.py`、`docs/backend/scoreboard.md` |
| frontend-admin | `apps/web/src/app/(app)/scoreboard/**`、`apps/web/src/components/scoreboard/**`、`docs/frontend/scoreboard.md` |
| backend-core | 在 `main.py` 註冊 `routers/scoreboard.py`（一行） |
| frontend-core | 側邊導覽加入 `記分板 SCOREBOARD`（`/scoreboard`，位於報告與持倉之間，含圖示） |

驗收：後端測試涵蓋命中、到期、neutral、缺價格、分母為 0、include_mock；前端 lint / build 通過，桌面與手機截圖。

---

## Sprint 01.7（23:00 UTC 起，截止 00:15 UTC）：決策紀錄 v0

契約見 CONTRACTS v0.5 §3.10；視覺見 DESIGN.md「Decision Log」。

| slot | 擁有（可寫） |
|---|---|
| backend-quality | `models.py`（**只可在檔尾新增 `Decision` 類別**，不改既有類別）、新 Alembic migration（`down_revision` 接目前 head）、`services/decisions.py`、`routers/decisions.py`、`tests/test_decisions.py`、`docs/backend/decisions.md` |
| backend-core | 在 `main.py` 註冊 `routers/decisions.py`；本 sprint 期間不改 `models.py` 與 `migrations/` |
| frontend-core | `/decisions` 頁、報告頁與單幣頁的「記錄決策」入口、導覽項目、相關 hook 與型別 |

驗收：後端測試涵蓋權限（researcher 403）、unknown_symbol / unknown_report、價格抓取失敗仍可建立、PATCH 權限與欄位限制、列表批次價格；migration 在空資料庫與既有資料庫都能 `upgrade head`。前端 lint / build 通過、截圖。

---

## Sprint 01.8（23:06 UTC 起，截止 00:15 UTC）：晨報證據補齊

契約見 CONTRACTS v0.6 §5。對應 `docs/sprints/sprint-02-backlog.md` 第 1–3 項（提前做）。

**backend-core**：market 快照加入 `btc.` / `eth.` 前綴的 cross 與 options 證據；費率百分位與爆倉證據的 `meta` 欄位；測試與 `docs/backend/snapshot-and-evidence.md`。不動 `mock.py`（backend-llm 擁有）、`models.py` 與 `migrations/`（backend-quality 本 sprint 暫管）。完成後重啟 8000 埠 API。

**crypto-researcher**：`daily-brief.yaml` 加入 `cross-market-premium`、`options-sentiment`（升 agent 版本）；兩個 skill 的 market 快照段落（前綴證據、BTC/ETH 分開判讀）；`derivatives-positioning` 用 `meta.ties` / `meta.samples` 判斷百分位可信度、爆倉用 `meta.truncated` 降級；`report-writer` 的 daily_brief 區塊說明對應更新。另請檢查主管在 `cross-market-premium` 1.1.1 對「USDT 折價」的修正是否與 evals 一致。

---

## Sprint 01.9（23:30 UTC 起，截止 00:20 UTC）：事件雷達 v0

契約見 CONTRACTS v0.8 §3.11；視覺見 DESIGN.md「Radar」。

| slot | 擁有（可寫） |
|---|---|
| backend-core | `services/radar.py`、`routers/radar.py`、`tests/test_radar.py`、`docs/backend/radar.md`、`main.py` 註冊 |
| frontend-core | 看板 RADAR 面板、單幣頁事件區、`src/lib` 的型別與 hook、`docs/frontend/radar.md` |
| crypto-researcher | 審閱 §3.11 訊號門檻與文案，意見寫進 `docs/RESEARCH_NOTES.md` 新增一節「雷達 v0 審閱」，需要改門檻就直接列出建議值給 backend-core |

驗收：每個訊號至少一個觸發與一個不觸發的測試；單一幣種失敗不影響整體；前端 lint / build、桌面與手機截圖（含 ALL CLEAR 與有 HIGH 事件兩種狀態，後者可用 stub）。

## Sprint 01.10（23:45 UTC 起，截止 00:25 UTC）：清 backlog 小項

從 `docs/sprints/sprint-02-backlog.md` 挑出互不影響、40 分鐘內可完成的項目。00:25 後主管做最後驗收，不再收新改動。

| 擁有者 | 項目（backlog 編號） | 擁有的檔案 |
|---|---|---|
| backend-core | #16 OKX 爆倉分頁（最多 3 頁、`meta.truncated` 依實際結果）；#22 `hack_news` 回顧報導過濾（規則由研究員提供） | `adapters/okx.py`、`services/snapshot.py`、`services/radar.py`、對應測試、`docs/backend/snapshot-and-evidence.md`、`docs/backend/radar.md` |
| backend-llm | #15 mock 的 OI 判讀與 derivatives-positioning SKILL 門檻對齊；#14 MockProvider 可選延遲（環境變數，預設 0）；#7 Anthropic `effort` 可設定，report-writer 預設 high | `llm/providers/*`、對應測試、`docs/backend/llm-providers.md` |
| backend-quality | #10 檢查器 `wording` 警告（契約 v0.10 §4.3） | `llm/validator.py`、`tests/test_validator*.py`、`docs/backend/validator.md` |
| frontend-core | #23 雷達證據 chip 觸控可看數值（點擊 chip 不觸發整列跳轉）；檢查結果橫幅顯示 `wording` 警告 | `components/radar/*`、報告頁檢查結果元件、`docs/frontend/radar.md`、`docs/frontend/report-viewer.md` |
| frontend-admin | #13 價格圖表的表格檢視（切換按鈕、最近 20 根 K 線、鍵盤可達） | 圖表元件與其表格檢視、`docs/frontend/architecture.md` 的圖表段落 |
| crypto-researcher | #22「新事件 vs 回顧報導」判斷規則，直接傳給 backend-core；news-triage SKILL 若需同步一併更新 | `docs/RESEARCH_NOTES.md`、`llm/skills/news-triage/` |

驗收：後端 `uv run pytest`、`uv run ruff check`；前端 lint / build 與相關截圖。

## Sprint 01.11（00:00 UTC 起，截止 00:30 UTC）：記分板定格、交易所駭客訊號、eval runner

契約見 CONTRACTS v0.11。00:30 後主管做最終驗收，不再收改動。

| 擁有者 | 項目（backlog 編號） | 擁有的檔案 |
|---|---|---|
| backend-core | #25 `exchange_hack` 市場層級訊號 | `services/radar.py`、`tests/test_radar.py`、`docs/backend/radar.md`（交易所清單一節由研究員審） |
| backend-llm | #11 記分板 v1 到期定格 | `services/scoreboard.py`、`routers/scoreboard.py`、`models.py` 的 `Report.maturity_price` 一欄、新 Alembic migration、`tests/test_scoreboard.py`、`docs/backend/scoreboard.md` |
| backend-quality | #9 eval runner：`python -m sniffalpha.llm.eval_runner`，讀 `llm/skills/*/evals/*.json` 與 `llm/agents/*/evals/*.json`，預設用 mock，比對 `expected`，輸出摘要與非零結束碼 | `llm/eval_runner.py`（新）、`tests/test_eval_runner.py`（新）、`docs/backend/eval-runner.md`（新） |
| frontend-core | #26 圖表時區說明、#27 `−0.00%`、#28 TABLE 鈕移進 Panel actions；確認 `exchange_hack`（MARKET 列）顯示 | `components/charts/*`、`coins/[symbol]/coin-view.tsx`、共用 `trendOf`／`Change`、`docs/frontend/*` 相關段落 |
| frontend-admin | 記分板顯示定格：到期且 `frozen` 顯示「定格價」與 `[FROZEN]`；未定格的已到期項顯示 `[PENDING]` | `app/(app)/scoreboard/**`、`components/scoreboard/**`、`src/lib/types.ts` 的 ScoreItem 欄位、`docs/frontend/scoreboard.md` |
| crypto-researcher | `exchange_hack` 交易所清單、別名與受害者判定規則，直接傳給 backend-core；檢查 eval 案例的 `expected` 格式是否足夠讓 runner 比對 | `docs/RESEARCH_NOTES.md`、`llm/**/evals/` |

驗收：後端 pytest / ruff；前端 lint / build 與截圖；`python -m sniffalpha.llm.eval_runner` 對 mock 全部通過或列出合理的失敗原因。

## Sprint 01.12（00:12 UTC 起，截止 00:35 UTC）：最後一輪 backlog

契約見 CONTRACTS v0.12。00:35 後主管做最終驗收並收工（01:00 UTC 停止開發）。

| 擁有者 | 項目（backlog 編號） | 擁有的檔案 |
|---|---|---|
| backend-core | #18 跨來源價格改用買賣中價與來源時間差；#33 駭客標題判定拆出 `services/hack_headlines.py`（行為不變） | `adapters/coinbase.py`、`adapters/okx.py`、`adapters/binance_spot.py`、`services/snapshot.py`、`services/radar.py`、`services/hack_headlines.py`（新）、對應測試與文件 |
| backend-llm | #32 記分板定格失敗冷卻（同一報告連續失敗後跳過一段時間，行程內即可） | `services/scoreboard.py`、`tests/test_scoreboard.py`、`docs/backend/scoreboard.md` |
| crypto-researcher | #30 報告層級 eval：`llm/agents/daily-brief/evals/case-1.json`、`llm/agents/coin-deep-dive/evals/case-1.json` | `llm/agents/*/evals/`、`docs/RESEARCH_NOTES.md` |
| backend-quality | 用 eval runner 跑研究員新增的報告層級案例，必要時修 runner；把 runner 加入 `docs/RUNBOOK.md` 的驗收步驟 | `llm/eval_runner.py`、`tests/test_eval_runner.py`、`docs/backend/eval-runner.md`、`docs/RUNBOOK.md` 的 eval 段落 |

驗收：pytest / ruff；eval runner 對 mock 的結果；雷達與快照實測。

## Sprint 01.13（00:20 UTC 起，截止 00:40 UTC）：決策與記分板整合、雷達持續時間

契約見 CONTRACTS v0.13。00:40 後主管做最終驗收並收工。

| 擁有者 | 項目（backlog 編號） | 擁有的檔案 |
|---|---|---|
| backend-core | #19 雷達 `first_seen_at`（行程內，消失 15 分鐘內再出現沿用）；#29 `exchange_hack` 平台幣事件 | `services/radar.py`、`services/hack_headlines.py`、`tests/test_radar.py`、`docs/backend/radar.md` |
| backend-llm | #12 `ScoreItem.decision_count`；把單筆報告結果計算抽成可重用函式給 decisions 呼叫 | `services/scoreboard.py`、`tests/test_scoreboard.py`、`docs/backend/scoreboard.md` |
| backend-quality | #12 `/api/decisions?report_id=` 與 `Decision.report_outcome`（呼叫 scoreboard 的函式，不改 scoreboard） | `services/decisions.py`、`routers/decisions.py`、`tests/test_decisions.py`、`docs/backend/decisions.md` |
| frontend-core | 雷達列顯示「首次 HH:MM TPE」；決策抽屜顯示連結報告的結果（方向、命中、漲跌、`[FROZEN]`）；`/decisions?report=` 篩選 | `components/radar/*`、`app/(app)/decisions/**`、`components/decisions/**`、`src/lib/types.ts` 的 Radar 與 Decision 型別、相關文件 |
| frontend-admin | 記分板明細顯示決策數（`decision_count` > 0 時為連到 `/decisions?report={id}` 的標籤） | `app/(app)/scoreboard/**`、`components/scoreboard/**`、`docs/frontend/scoreboard.md` |
| crypto-researcher | 平台幣對照表（交易所 slug → 平台幣 base），直接傳給 backend-core | `docs/RESEARCH_NOTES.md` |

驗收：pytest / ruff；lint / build；e2e 與截圖。
