# SniffAlpha 介面契約（v0.13）

> v0.13（2026-12-03 00:20 UTC）：§3.9 `decision_count`；§3.10 `report_id` 篩選與 `report_outcome`；§3.11 `first_seen_at` 與 `exchange_hack` 平台幣事件。
> v0.12（2026-12-03 00:12 UTC）：§5 跨來源價格改用買賣中價，`meta.price_basis`、`meta.as_of_gap_s`；雷達跨來源訊號在來源時間差過大時不觸發。
> v0.11（2026-12-02 23:58 UTC）：§3.9 記分板 v1 到期定格價格（`maturity_at`、`price_at_maturity`、`frozen`）；§3.11 新增市場層級 `exchange_hack`。
> v0.10（2026-12-02 23:45 UTC）：§3.8 / §4.3 新增 `wording` 警告（簡體字、確定性語氣禁用詞）；§3.11 `hack_news` 關鍵字加 hacker(s)、drain(s)，排除回顧報導與贓款流向。
> v0.9（2026-12-02 23:40 UTC）：§3.11 採納研究員雷達 v0 審閱的門檻與文字規則（大小幣分級、絕對值確認、ATR 緩衝、穩定幣依方向分級、hack 關鍵字整字比對）。
> v0.8（2026-12-02 23:30 UTC）：新增 §3.11 事件雷達 `/api/radar`。
>
> v0.7（2026-12-02 23:11 UTC）：§6.3 prompt 的證據 JSON 加入 `meta`（新聞去掉 `url`）。
>
> v0.6（2026-12-02 23:06 UTC）：§5 market 快照加入 BTC/ETH 的 cross 與 options 證據；費率百分位與爆倉證據的 meta 規範。
>
> v0.5（2026-12-02 23:00 UTC）：新增 §3.10 決策紀錄 `/api/decisions`。
>
> v0.4（2026-12-02 22:58 UTC）：新增 §3.9 訊號記分板 `/api/scoreboard`；§4.3 寫入方向警告的三個降誤報條件。
>
> v0.3（2026-12-02 22:55 UTC）：§5 新增相對位置與相對強弱證據、扣除 USDT 匯差的 Coinbase 溢價、日線指標只用已收盤 K 線；§4.3 釐清 `news_number` 計為已追溯。
>
> v0.2（2026-12-02 22:50 UTC）：§3.8 `validation.warnings`；§4.3 檢查規則收緊；§5 新聞 label 帶媒體名、資金費率週期、OI 以幣計、前綴證據的 group；§6.3 加入 `## Task Context`。

這份文件是前端、後端、研究員三方共同遵守的契約。**改動契約要先改這份文件**，並在 PR 說明中標註。

## 1. Repo 結構與執行方式

```
SniffAlpha/
├─ DESIGN.md                 # 視覺規範
├─ docs/                     # 架構、契約
├─ apps/api/                 # FastAPI（uv 專案，套件名 sniffalpha）
│  ├─ pyproject.toml
│  ├─ alembic.ini, migrations/
│  ├─ src/sniffalpha/
│  └─ tests/
├─ apps/web/                 # Next.js
├─ llm/                      # prompt、skill、報告定義（研究員維護）
│  ├─ prompts/system/base.md
│  ├─ skills/<skill-name>/SKILL.md
│  └─ agents/<report-type>.yaml
└─ data/                     # 執行期資料（gitignore）：sniffalpha.db、cache
```

| 項目 | 值 |
|---|---|
| API | `http://127.0.0.1:8000`，所有路由前綴 `/api` |
| Web | `http://127.0.0.1:3000`，`next.config` 把 `/api/:path*` rewrite 到 API |
| 啟動 API | `cd apps/api && uv run sniffalpha serve`（等同 uvicorn `sniffalpha.main:app`） |
| 建立管理員 | `cd apps/api && uv run sniffalpha create-admin --username admin --password <pw>` |
| 開發用自動建管理員 | 環境變數 `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` 有值且資料庫沒有使用者時，啟動時建立 `admin` |
| 測試 | `cd apps/api && uv run pytest`；`cd apps/web && npm run lint && npm run build` |

### 後端環境變數（皆有預設值，`.env.example` 列出）

| 變數 | 預設 | 說明 |
|---|---|---|
| `SNIFFALPHA_ENV` | `dev` | `dev` / `prod`；prod 時 cookie 加 `Secure` |
| `SNIFFALPHA_DATABASE_URL` | `sqlite:///../../data/sniffalpha.db` | 相對於 `apps/api` |
| `SNIFFALPHA_MASTER_KEY` | dev 時自動產生並存到 `data/master.key` | Fernet 金鑰，加密 LLM key |
| `SNIFFALPHA_LLM_DIR` | `../../llm` | prompt / skill / agent 目錄 |
| `SNIFFALPHA_LLM_PROVIDER` | `mock` | 預設供應商：`mock` / `gemini` / `anthropic` / `openai` |
| `GEMINI_API_KEY`、`ANTHROPIC_API_KEY`、`OPENAI_API_KEY` | 無 | 環境層級 key（優先序最低） |
| `GEMINI_MODEL` | `gemini-flash-latest` | |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | |
| `OPENAI_MODEL` | `gpt-5.5` | |

## 2. 共通規則

- JSON 欄位一律 `snake_case`；時間一律 ISO 8601 UTC（`2026-12-03T01:23:45Z`）；K 線時間用毫秒整數 `t`。
- 錯誤格式：`{"detail": "人看得懂的訊息", "code": "machine_code"}`，HTTP 狀態碼照語意。
- 認證：cookie `sa_session`（httpOnly、SameSite=Lax、prod 加 Secure，效期 7 天，每次使用自動延長）。
- **CSRF**：所有 `POST/PUT/PATCH/DELETE` 必須帶標頭 `X-Requested-With: sniffalpha`，否則 403。
- 未登入呼叫受保護路由回 401；權限不足回 403。
- 交易對代號用 Binance 現貨格式（`BTCUSDT`），`base` 為 `BTC`。

## 3. REST API

### 3.1 健康與系統

| Method | Path | 權限 | 回應 |
|---|---|---|---|
| GET | `/api/health` | 公開 | `{"status":"ok","version":"0.1.0"}` |
| GET | `/api/system/sources` | 登入 | `[SourceHealth]` |

`SourceHealth`：`{"source":"okx","status":"ok"|"error"|"unknown","last_ok_at":str|null,"last_error":str|null,"latency_ms":int|null}`

### 3.2 認證與使用者

| Method | Path | 權限 | Body | 回應 |
|---|---|---|---|---|
| POST | `/api/auth/login` | 公開 | `{"username","password"}` | `User`，並設定 cookie |
| POST | `/api/auth/logout` | 登入 | — | 204 |
| GET | `/api/auth/me` | 登入 | — | `User` |
| POST | `/api/auth/password` | 登入 | `{"current_password","new_password"}` | 204 |
| GET | `/api/admin/users` | admin | — | `[User]` |
| POST | `/api/admin/users` | admin | `{"username","display_name","password","role"}` | `User` |
| PATCH | `/api/admin/users/{id}` | admin | `{"display_name"?,"role"?,"is_active"?,"password"?}` | `User` |

`User`：`{"id":int,"username":str,"display_name":str,"role":"admin"|"trader"|"researcher","is_active":bool,"created_at":str}`

### 3.3 商品與觀察清單

| Method | Path | 權限 | 說明 / 回應 |
|---|---|---|---|
| GET | `/api/instruments?q=BTC&limit=20` | 登入 | `[Instrument]`，依代號前綴與 base 搜尋 |
| POST | `/api/instruments/sync` | admin | 從 Binance 現貨同步 USDT 交易對，回 `{"count":int}` |
| GET | `/api/watchlist` | 登入 | `[WatchlistItem]`（每人一份；新使用者預設 BTC、ETH、SOL、BNB、XRP） |
| POST | `/api/watchlist` | 登入 | `{"symbol","note"?}` → `WatchlistItem` |
| DELETE | `/api/watchlist/{id}` | 登入 | 204 |

`Instrument`：`{"symbol":"BTCUSDT","base":"BTC","quote":"USDT","venue":"binance","market":"spot","asset_class":"crypto","status":"TRADING"}`

`WatchlistItem`：`{"id":int,"symbol":str,"base":str,"note":str|null,"added_at":str}`

### 3.4 市場資料

| Method | Path | 權限 | 回應 |
|---|---|---|---|
| GET | `/api/market/board` | 登入 | `[BoardRow]`，目前使用者觀察清單的即時看板 |
| GET | `/api/market/klines?symbol=BTCUSDT&interval=1h&limit=300` | 登入 | `[Kline]`，interval：`15m`、`1h`、`4h`、`1d` |
| GET | `/api/market/overview` | 登入 | `MarketOverview` |

`BoardRow`：
```json
{"symbol":"BTCUSDT","base":"BTC","last_price":97123.5,"change_24h_pct":2.41,
 "high_24h":98000.0,"low_24h":94500.0,"quote_volume_24h":1.23e9,
 "funding_rate_pct":0.0100,"open_interest_usd":4.5e9,
 "updated_at":"2026-12-03T01:00:00Z","sources":["binance_spot","okx"]}
```
衍生品欄位取不到時為 `null`，不可讓整列失敗。

`Kline`：`{"t":1764720000000,"o":97000.1,"h":97500.0,"l":96800.0,"c":97123.5,"v":1234.5}`

`MarketOverview`：
```json
{"fear_greed":{"value":72,"label":"Greed","as_of":"..."}|null,
 "btc_dominance_pct":57.3|null,"total_mcap_usd":3.4e12|null,"total_mcap_change_24h_pct":1.2|null,
 "stablecoin_mcap_usd":2.6e11|null,"as_of":"..."}
```

### 3.5 資料快照

| Method | Path | 權限 | 回應 |
|---|---|---|---|
| POST | `/api/snapshots` | 登入 | Body `{"scope":"coin","symbol":"BTCUSDT"}` 或 `{"scope":"market"}` → `Snapshot` |
| GET | `/api/snapshots/{id}` | 登入 | `Snapshot` |

`Snapshot`：
```json
{"id":int,"scope":"coin"|"market","symbol":"BTCUSDT"|null,"created_at":"...",
 "evidence":[Evidence],"errors":[{"source":"deribit","message":"timeout"}]}
```

`Evidence`：
```json
{"id":"deriv.funding_rate","group":"deriv","label":"永續資金費率（每 8 小時）",
 "value":0.0100,"unit":"%","source":"okx","as_of":"...","observed_at":"...","meta":{}}
```
- `value`：數字、字串或 `null`；`unit` 取值：`USDT`、`USD`、`%`、`ratio`、`index`、`count`、`text`、`z`、`date`。
- `as_of` 是來源資料的時間；`observed_at` 是我們抓取的時間。

### 3.6 持倉（手動輸入，全公司共用一份）

| Method | Path | 權限 | 說明 |
|---|---|---|---|
| GET | `/api/portfolio/positions` | 登入 | `[Position]` |
| POST | `/api/portfolio/positions` | admin、trader | 新增 |
| PATCH | `/api/portfolio/positions/{id}` | admin、trader | 修改 |
| DELETE | `/api/portfolio/positions/{id}` | admin、trader | 204 |

`Position`：`{"id":int,"symbol":"BTCUSDT","side":"long"|"short","weight_pct":12.5,"entry_price":90000.0|null,"leverage":2.0|null,"note":str|null,"updated_at":"..."}`

### 3.7 LLM 設定

| Method | Path | 權限 | 說明 |
|---|---|---|---|
| GET | `/api/llm/status` | 登入 | `{"default_provider":"mock","providers":[{"provider":"gemini","available":bool,"key_source":"user"|"org"|"env"|null,"model":str}]}` |
| GET | `/api/llm/credentials` | 登入 | 自己的 user key ＋ 公司 org key（遮罩） |
| PUT | `/api/llm/credentials` | 登入（org 需 admin） | `{"scope":"user"|"org","provider","api_key"}` → `LlmCredential` |
| DELETE | `/api/llm/credentials/{id}` | 本人或 admin | 204 |

`LlmCredential`：`{"id":int,"scope":"user"|"org","provider":"gemini","key_last4":"ab12","created_at":"...","created_by":"admin"}`——**永不回傳完整 key**。

Key 解析順序：該使用者的 user key → org key → 環境變數 → 沒有則該供應商不可用。

### 3.8 報告

| Method | Path | 權限 | 說明 |
|---|---|---|---|
| POST | `/api/reports` | 登入 | `{"type":"coin_deep_dive","symbol":"BTCUSDT","provider"?:"gemini"}` 或 `{"type":"daily_brief"}` → 202 `Report`（status `queued`） |
| GET | `/api/reports?type=&symbol=&limit=50` | 登入 | `[ReportSummary]`，新到舊 |
| GET | `/api/reports/{id}` | 登入 | `Report`；前端在 `queued` / `running` 時每 1.5 秒輪詢 |
| POST | `/api/reports/{id}/feedback` | 登入 | `{"rating":"useful"|"not_useful"|"adopted","comment"?}` → 204（每人每份報告一筆，可覆寫） |

`ReportSummary`：`{"id","type","symbol","status","title","direction","confidence","provider","model","created_at","created_by"}`（`title` / `direction` / `confidence` 未完成時為 `null`）

`Report`：
```json
{"id":int,"type":"coin_deep_dive"|"daily_brief","symbol":"BTCUSDT"|null,
 "status":"queued"|"running"|"completed"|"failed","error":str|null,
 "provider":"mock","model":"mock-v1","is_mock":true,
 "created_by":{"id":1,"username":"admin"},"created_at":"...","completed_at":"..."|null,
 "snapshot_id":int|null,"agent":"coin-deep-dive","agent_version":"1.0.0",
 "skill_versions":{"price-structure":"1.0.0"},
 "steps":[{"name":"snapshot","kind":"snapshot"|"skill"|"synthesis"|"validation","status":"pending"|"running"|"ok"|"error"|"skipped","started_at":str|null,"finished_at":str|null,"error":str|null}],
 "output":ReportOutput|null,
 "validation":{"passed":bool,"numbers_total":int,"numbers_traced":int,"untraced":[str],"unknown_evidence_ids":[str],
               "warnings":[{"kind":"direction"|"news_number"|"wording","token":str,"message":str}]}|null,
 "evidence":[Evidence],
 "feedback":{"useful":int,"not_useful":int,"adopted":int,"mine":"useful"|"not_useful"|"adopted"|null}}
```
`evidence` 是該報告快照的完整證據清單，前端右側證據欄用它。

### 3.9 訊號記分板（Scoreboard v0）

追蹤已完成報告的方向判斷在事後是否被價格驗證。只統計 `coin_deep_dive`；資料全部由既有的 reports、snapshots 與即時價計算，不新增資料表。

| Method | Path | 權限 | 回應 |
|---|---|---|---|
| GET | `/api/scoreboard?days=30&symbol=&provider=&include_mock=true` | 登入 | `Scoreboard` |

`Scoreboard`：
```json
{"as_of":"...",
 "summary":{"total":int,"directional":int,"matured":int,"hits":int,"hit_rate":float|null,
            "provisional_hits":int,"provisional_hit_rate":float|null,
            "by_confidence":{"high":Bucket,"medium":Bucket,"low":Bucket},
            "by_provider":{"mock":Bucket,"gemini":Bucket}},
 "items":[ScoreItem]}
```
`Bucket`：`{"directional":int,"matured":int,"hits":int,"hit_rate":float|null}`

`ScoreItem`：
```json
{"report_id":int,"symbol":"BTCUSDT","created_at":"...","provider":"mock","model":"mock-v1","is_mock":true,
 "direction":"bullish"|"bearish"|"neutral","confidence":"high","horizon":"swing","horizon_hours":168,
 "price_at_report":59201.0,"price_now":60123.4,"ret_since_pct":1.56,
 "matured":false,"hit":true|false|null,
 "maturity_at":"...","price_at_maturity":60010.5|null,"frozen":false,"decision_count":0}
```
規則：
- 報告缺資料時，`direction`、`confidence`、`horizon`、`horizon_hours` 可為 `null`。
- `price_at_report`：報告快照的 `price.last`；`price_now`：Binance 現貨最新價（批次 ticker，失敗時為 `null`，相關欄位跟著 `null`）。
- `ret_since_pct` = `price_now / price_at_report − 1`，以 % 表示，四捨五入到 2 位小數。
- `horizon_hours`：`intraday` 24、`swing` 168、`position` 720。`matured` = 現在距 `created_at` ≥ `horizon_hours`。
- `hit`：`bullish` 且 `ret_since_pct > 0`，或 `bearish` 且 `ret_since_pct < 0` 為 `true`；方向相反為 `false`；`neutral` 或缺價格為 `null`。未到期的報告也計算 `hit`（即「暫時」結果）。
- `directional` 只算 bullish / bearish。`hits`、`hit_rate` 只算 `matured` 的；`provisional_*` 算全部能判定 `hit` 的 directional。分母為 0 時 rate 為 `null`。rate 為 0–1 的小數。
- `include_mock=false` 時排除 `is_mock` 報告。`items` 依 `created_at` 新到舊。
- 實作細節（v0.5 補記）：`matured` 只計「方向性、已到期且能判定 `hit`」的報告，因此 `hit_rate = hits / matured` 恆成立（缺價格的報告不會被算成未命中）；`provisional_hit_rate` 的分母是能判定 `hit` 的方向性報告；漲跌恰為 0.00% 算未命中；rate 四捨五入到小數 4 位；`by_provider` 只列出現過的供應商。已到期報告仍用現價比較，結果會隨價格變動（v1 改為到期時定格價格）。

- **v1 定格（v0.11）**：`maturity_at` = `created_at` + `horizon_hours`（`horizon_hours` 為 null 時 `maturity_at` 為 null）。到期後取 Binance 現貨「包含 `maturity_at` 的那根 1h K 線」的收盤價作為 `price_at_maturity`，寫入報告（`reports.maturity_price`，nullable，新 migration），之後不再變動，`frozen = true`。`frozen` 時 `ret_since_pct` 與 `hit` 改用 `price_at_maturity` 計算，`price_now` 仍回傳供參考。該 K 線尚未收盤或抓取失敗時 `frozen = false`、`price_at_maturity = null`，暫用 `price_now`（同 v0）。每次請求最多補抓 20 筆待定格報告，其餘下次再補。

- **v0.13**：`decision_count` 為連結到該報告的決策數（所有使用者）。

### 3.10 決策紀錄（Decision Log v0）

交易員記錄「做了什麼決定、為什麼、什麼情況下認錯」，可連結到報告，系統自動帶入決策當下價格並追蹤事後漲跌。這是團隊的決策日誌，不是下單系統。

| Method | Path | 權限 | 說明 |
|---|---|---|---|
| GET | `/api/decisions?symbol=&status=&mine=false&report_id=&limit=100` | 登入 | `[Decision]`，新到舊（`report_id` 為 v0.13） |
| POST | `/api/decisions` | admin / trader | `DecisionInput` → 201 `Decision` |
| GET | `/api/decisions/{id}` | 登入 | `Decision` |
| PATCH | `/api/decisions/{id}` | 建立者或 admin | `{"status"?,"outcome_note"?,"review_at"?,"invalidation"?}` → `Decision` |

`DecisionInput`：
```json
{"symbol":"BTCUSDT","action":"open_long"|"open_short"|"add"|"reduce"|"close"|"hold"|"stand_aside",
 "report_id":int|null,"thesis":"必填，1–2000 字","invalidation":str|null,
 "review_at":"2026-12-10"|null,"tags":[str]}
```
`Decision`：
```json
{"id":int,"symbol":"BTCUSDT","action":"open_long","report_id":12|null,"report_title":str|null,
 "report_direction":"bearish"|null,"thesis":"...","invalidation":"...","review_at":"2026-12-10"|null,"tags":["swing"],
 "price_at_decision":59201.0|null,"price_now":60123.4|null,"ret_since_pct":1.56|null,
 "status":"open"|"closed"|"invalidated","outcome_note":str|null,
 "created_by":{"id":1,"username":"admin"},"created_at":"...","updated_at":"..."}
```
規則：
- `symbol` 必須存在於商品表，否則 422 `unknown_symbol`；`report_id` 必須存在，否則 422 `unknown_report`。
- `price_at_decision` 在建立時由 Binance 現貨最新價寫入（失敗為 `null`，不阻擋建立）。`price_now` 與 `ret_since_pct` 在讀取時計算（列表用一次批次 ticker），定義同 §3.9。
- `tags` 最多 8 個、每個 ≤ 24 字。`review_at` 為日期（台北時區語意，存 `YYYY-MM-DD`）。
- researcher 唯讀；PATCH 只能改上表四個欄位（`extra` 欄位回 422），限建立者（仍須為 admin / trader）或 admin。建立者與 admin 都可把 `status` 設為任一值；不提供刪除（日誌不可抹除），admin 以 `invalidated` 取代刪除。`invalidation`、`outcome_note` 上限 2000 字。

- **v0.13 報告結果**：`Decision` 新增 `report_outcome`：連結報告時為 `{"direction":...,"hit":bool|null,"ret_since_pct":float|null,"frozen":bool,"matured":bool}`（與記分板 `ScoreItem` 同一套計算），沒有連結報告或報告不是 `coin_deep_dive` 時為 `null`。

### 3.11 事件雷達（Radar v0）

掃描觀察清單，找出「現在值得注意」的異常。v0 只用當下快照證據判斷（不存歷史、沒有持續時間條件），訊號定義來自 `docs/RESEARCH_NOTES.md` (b)。

| Method | Path | 權限 | 回應 |
|---|---|---|---|
| GET | `/api/radar?symbols=BTCUSDT,ETHUSDT` | 登入 | `Radar`；省略 `symbols` 時掃描呼叫者的觀察清單（最多 20 檔） |

`Radar`：
```json
{"as_of":"...","scanned":["BTCUSDT","ETHUSDT"],"errors":[{"symbol":"XYZUSDT","message":"..."}],
 "events":[RadarEvent]}
```
`RadarEvent`：
```json
{"id":"funding_extreme:BTCUSDT","signal":"funding_extreme","title":"資金費率處於 30 日極端",
 "symbol":"BTCUSDT"|null,"severity":"high"|"medium"|"low","direction_hint":"bullish"|"bearish"|"neutral"|null,
 "detail":"一句中文說明，數字照抄證據值",
 "evidence":[{"id":"deriv.funding_rate_pctl_30d","label":"...","value":98,"unit":"index"}],
 "observed_at":"...","first_seen_at":"..."}
```
- **v0.13 `first_seen_at`**：API 行程記住每個事件 `id` 第一次出現的時間（不進資料庫，重啟歸零）。事件消失後保留 15 分鐘，期間再出現沿用原本的 `first_seen_at`；超過 15 分鐘再出現視為新事件。
`direction_hint` 是「這個異常通常意味的風險方向」，不是交易建議；例如多方擁擠為 `bearish`（多殺多風險）。

**v0 訊號**（v0.9 採納研究員審閱後的門檻；常數集中在後端一處並記錄在 `docs/backend/radar.md`）。「大幣」指 BTC、ETH，其餘為「小幣」：

| signal | 條件 | severity | direction_hint |
|---|---|---|---|
| `stablecoin_depeg` | `cross.usdt_usd` < 0.995 或 > 1.005（市場層級，`symbol = null`） | 折價 high；溢價 medium | null |
| `hack_news` | 48h 內新聞標題提到該幣，且英文關鍵字整字命中 hack / hacked / hacker / hackers / exploit / exploited / drain / drains / drained / security breach / data breach（v0.10 加入 hacker(s)、drain(s)；回顧與後續報導、該幣只是贓款流向時排除，規則見 `docs/RESEARCH_NOTES.md`「hack_news：新事件與後續報導」），或含 駭 / 漏洞（單獨的 breach 不算）。high：兩家以上媒體且 `meta.published_at` 都在 24h 內；其餘 medium，title 加「（待確認）」。BTC、ETH 最多 medium | high / medium | bearish |
| `funding_extreme` | 百分位分支：`deriv.funding_rate_pctl_30d` ≥ 98 且 `deriv.funding_annualized` ≥ 20，或 ≤ 2 且 `deriv.funding_rate` < 0；兩者都需 `meta.ties / meta.samples` < 0.3、`meta.coverage_days` ≥ 20。年化分支：`abs(deriv.funding_annualized)` ≥ 50（大幣）／ ≥ 100（小幣） | medium（兩分支同時成立為 high） | 偏高 → bearish；偏低 → bullish |
| `oi_build_no_move` | 以幣計 `deriv.oi_change_24h_pct` ≥ 8（大幣）／ ≥ 15（小幣，另需 `price.quote_volume_24h` ≥ 20,000,000），且 `abs(price.ret_24h)` < 0.5 × `price.atr14_1d_pct`；evidence 附 `deriv.funding_rate` | medium | neutral |
| `range_break` | `price.last` > `price.high_30d` × (1 + 0.25 × `price.atr14_1d_pct` / 100)，或 < `price.low_30d` × (1 − 0.25 × `price.atr14_1d_pct` / 100)，且 `price.volume_zscore_24h` ≥ 2；title 標「盤中」，detail 註明尚未經日線收盤確認 | medium | 突破 → bullish；跌破 → bearish |
| `coinbase_premium_extreme` | `abs(cross.coinbase_premium_adj_pct)` ≥ 0.1（大幣）／ ≥ 0.3（小幣）；title「Coinbase 溢價明顯偏離」，detail 寫美國現貨買盤偏強／偏弱 | low | 正 → bullish；負 → bearish |
| `dvol_spike` | `options.dvol_pctl_30d` ≥ 95 且 `options.dvol_change_24h` ≥ 3（BTC）／ ≥ 4（ETH）；detail 提醒可能是排程事件定價 | medium | neutral |
| `exchange_spread` | `abs(cross.okx_binance_spread_pct)` > 0.5（大幣）／ > 1.0（小幣） | medium | null |
| `exchange_hack`（v0.11） | 市場層級（`symbol = null`，`id` 為 `exchange_hack:{交易所 slug}`，同一交易所只出一筆）。48h 內新聞標題的受害者是交易所清單中的一家（清單與比對規則見 `docs/backend/radar.md`，研究員維護），含 `hack_news` 關鍵字，並套用 `hack_news` 的回顧／後續排除（步驟 1、2）。兩家以上媒體且 `meta.published_at` 都在 24h 內 → high；其餘 medium，title 加「（待確認）」。title「交易所疑似遭駭：{交易所}」；觀察清單沒有任何幣種時也掃描 | high / medium | bearish |
| `exchange_hack` 平台幣（v0.13） | 掃描範圍內有被駭交易所的平台幣（對照表見 `docs/backend/radar.md`，研究員維護，只收錄在 Binance 現貨有 `{BASE}USDT` 交易對的平台幣；2026-12-03 查核時只有 Binance → BNB，OKB、BGB、KCS、GT、HT、CRO、MX 等不在 Binance 現貨，不會觸發）時，另出一筆幣種事件：`id` 為 `exchange_hack:{slug}:{SYMBOL}`、`symbol` 為該幣，severity 與市場層級事件相同，title「平台幣曝險：{交易所} 疑似遭駭」 | 同市場層級 | bearish |

- detail 只放證據原值，不放推導數字；`evidence` 放觸發條件用到的全部證據。
- 前端把 `direction_hint` 顯示為「風險方向：偏空／偏多／中性」，不單獨顯示 bullish / bearish。
- v0 是「現在符合條件的清單」，沒有狀態：不記錄首次出現時間，條件在門檻附近時事件可能忽隱忽現（v0.1 再加行程內 `first_seen_at` 與退出門檻）。
- 排序：severity（high → low），同級依 symbol。
- 個別幣種快照失敗不影響其他幣，寫入 `errors`。結果快取 60 秒（以 symbols 集合為 key）。
- 前端每 60 秒輪詢；不推播、不發通知（v1 再議）。

## 4. LLM 輸出結構

### 4.1 SkillOutput（每個 skill 的輸出）

```json
{"skill":"derivatives-positioning","stance":"bullish"|"bearish"|"neutral"|"mixed"|"insufficient_data",
 "confidence":"low"|"medium"|"high",
 "findings":[{"point":"資金費率處於 7 日高點，多方槓桿擁擠","evidence_ids":["deriv.funding_rate","deriv.funding_rate_avg_7d"]}],
 "risks":[{"point":"...","evidence_ids":["..."]}],
 "matrix":[{"signal":"...","direction":"bullish"|"bearish"|"neutral","agrees":true|false|null,"note":"...","evidence_ids":["..."]}],
 "notes":"..."}
```
- `matrix` 只有 `cross-validation` skill 會填，其餘為空陣列。
- `evidence_ids` 必須是快照中存在的證據編號。

### 4.2 ReportOutput（最終報告，由 `report-writer` 產生）

```json
{"title":"BTC 深度報告：槓桿推動的上漲，結構偏脆弱",
 "summary":"一句話結論",
 "direction":"bullish"|"bearish"|"neutral",
 "confidence":"low"|"medium"|"high",
 "confidence_reason":"...",
 "horizon":"intraday"|"swing"|"position",
 "key_evidence":[{"claim":"...","evidence_ids":["..."]}],
 "cross_validation":[{"signal":"...","direction":"bullish","agrees":true,"note":"...","evidence_ids":["..."]}],
 "counter_arguments":[{"point":"...","evidence_ids":["..."]}],
 "scenarios":[{"name":"多方延續","trigger":"...","implication":"...","evidence_ids":["..."]}],
 "invalidation":[{"condition":"...","evidence_ids":["..."]}],
 "portfolio_impact":{"summary":"...","items":[{"symbol":"BTCUSDT","note":"..."}]}|null,
 "sections":[{"heading":"價格結構","body_md":"Markdown 內文","evidence_ids":["..."]}],
 "disclaimer":"本報告為內部研究參考，不構成投資建議。"}
```
- `horizon`：`intraday` 日內、`swing` 數日到兩週、`position` 數週以上。
- 報告語言：繁體中文，專有名詞保留英文。

### 4.3 自動檢查（validation）

- **可追溯**：報告所有文字欄位中的數字（含小數、百分比、或絕對值 ≥ 100 的整數）都必須能對應到某個快照數值證據。對應方式只有三種：完全相等、把證據值四捨五入到該數字的小數位數後相等、相對誤差 ≤ 1%。**不接受小數截斷**（避免 `0.05%` 被 `0.058` 追溯）。比對取絕對值（「下跌 3.12%」對應 `-3.12`）。`unit = ratio` 的證據同時接受 ×100 的寫法。日期、年份、時間、`1h/4h/24h/7d/30d` 這類時間標記不算。
- 所有 `evidence_ids` 都必須存在於快照。
- `passed` = 沒有 `untraced` 且沒有 `unknown_evidence_ids`。
- **警告**（不影響 `passed`，前端在檢查結果橫幅列出）：
  - `direction`：數字前方同一子句（往前最多 12 個字元，不跨過句號、逗號、分號）出現上漲類詞（漲、上升、增加、走高、反彈、▲）而對應的證據值為負，或下跌類詞（跌、下降、減少、走低、回落、▼）而證據值為正；或數字自帶 `+` / `-` 號但與證據值正負相反。若同時有正負號一致的候選值則不警告。為降低誤報，另有三個條件（理由見 `docs/backend/validator.md`）：只看最靠近數字的方向詞；方向詞與數字之間有價位標記（至、到、破、穿、於、在、回、向、往、站、守）或其他數字時不判方向；方向詞只與單位為 `%`、`z` 的證據比對。「漲跌、增減、看漲、看跌」等中性詞不算方向詞。
  - `news_number`：數字只能在 `unit = text` 的證據（新聞標題）裡找到，數值證據都對不上。這類數字計入 `numbers_traced`（不算 untraced），但一定附帶此警告。
  - `wording`（v0.10）：文字欄位出現簡體字（以常見簡繁對照表中「只屬於簡體」的字判斷，例如 这、们、对、产、价、币、汇、发、经、过、进、还、时、实、点），或確定性語氣禁用詞（保證、必漲、必跌、穩賺、穩賠、一定會漲、一定會跌、無風險）。`token` 為命中的字或詞，同一 token 只警告一次。豁免：「保證金」「無風險利率」；禁用詞前緊接「不、未、非、無法、不能、沒有」時不警告（例如「不保證」）。
- 檢查結果寫入 `Report.validation`；未通過不會讓報告失敗，但前端要標示警告。

## 5. 證據目錄（Evidence Catalog v0.1）

`coin` 快照的證據編號格式為 `{group}.{name}`；`market` 快照中，個別幣種的證據加上小寫 base 前綴，例如 `btc.price.ret_24h`，但 `group` 仍是 `price` / `deriv`（只有編號帶前綴）。

補充規則：
- `deriv.funding_rate`：label 依 OKX 實際結算週期顯示（例如「永續資金費率（每 8 小時）」），`meta.interval_hours` 為週期小時數。
- `deriv.oi_change_24h_pct`：以幣計的未平倉量（OKX `oiCcy`）計算，避免價格變動混入；`meta.basis = "coin"`。
- `deriv.funding_rate_pctl_30d`：`meta.samples`（使用的期數）、`meta.ties`（與當期費率相同的期數）、`meta.coverage_days`。
- `deriv.liq_long_usd_24h` / `liq_short_usd_24h`：`meta.records`（筆數）、`meta.coverage_from`（最早一筆的時間）、`meta.truncated`（是否觸及端點筆數上限，代表 24h 內資料可能不完整）。
- `news.item_N`：label 為「新聞 N（媒體名）」，例如「新聞 1（CoinDesk）」；`meta.source` 為媒體名。

| 編號 | 單位 | 來源 | 說明 |
|---|---|---|---|
| `price.last` | USDT | binance_spot | 最新價 |
| `price.ret_1h` / `ret_24h` / `ret_7d` / `ret_30d` | % | binance_spot | 報酬率 |
| `price.high_24h` / `low_24h` | USDT | binance_spot | 24 小時高低 |
| `price.quote_volume_24h` | USDT | binance_spot | 24 小時成交額 |
| `price.volume_zscore_24h` | z | binance_spot | 近 24 小時成交額相對前 30 日的 z 分數 |
| `price.ma20_1d` / `ma50_1d` / `ma200_1d` | USDT | binance_spot | 日線均線 |
| `price.dist_ma200_pct` | % | 計算 | 與 200 日均線距離 |
| `price.rsi14_1d` / `rsi14_1h` | index | 計算 | RSI(14) |
| `price.atr14_1d_pct` | % | 計算 | ATR(14) / 價格 |
| `price.realized_vol_30d` | % | 計算 | 30 日年化實現波動率 |
| `price.high_30d` / `low_30d` | USDT | 計算 | 30 日高低 |
| `price.pos_in_30d_range` | ratio | 計算 | 0 = 30 日低點，1 = 30 日高點 |
| `price.trend_1d` | text | 計算 | `up` / `down` / `range`（依均線排列與斜率） |
| `price.rs_btc_7d_pct` | % | 計算 | 7 日報酬減 BTC 7 日報酬（百分點）；BTC 本身為 `null` |
| `deriv.funding_rate` | % | okx | 當期資金費率（每 8 小時） |
| `deriv.funding_rate_avg_7d` | % | okx | 7 日平均資金費率 |
| `deriv.funding_annualized` | % | 計算 | 年化資金費率 |
| `deriv.oi_usd` | USD | okx | 未平倉量 |
| `deriv.oi_change_24h_pct` | % | okx | 未平倉量 24 小時變化 |
| `deriv.long_short_account_ratio` | ratio | okx | 多空帳戶比 |
| `deriv.taker_buy_sell_ratio_24h` | ratio | okx | 主動買賣量比 |
| `deriv.liq_long_usd_24h` / `liq_short_usd_24h` | USD | okx | 多單／空單爆倉金額（OKX 可取得的範圍內） |
| `deriv.basis_pct` | % | okx | 永續標記價相對現貨指數的基差 |
| `deriv.funding_rate_pctl_30d` | index | okx | 當期資金費率在近 30 日歷史費率中的百分位（0–100） |
| `deriv.oi_change_7d_pct` | % | okx | 以幣計未平倉量 7 日變化 |
| `cross.coinbase_premium_pct` | % | coinbase + binance_spot | Coinbase USD 價相對 Binance USDT 價的溢價 |
| `cross.okx_binance_spread_pct` | % | okx + binance_spot | OKX 現貨相對 Binance 現貨的價差 |
| `cross.usdt_usd` | USD | coinbase | Coinbase USDT-USD 價格（USDT 相對美元的溢折價） |
| `cross.coinbase_premium_adj_pct` | % | coinbase + binance_spot | 扣除 USDT/USD 匯差後的 Coinbase 溢價：Coinbase USD 價 ÷（Binance USDT 價 × `cross.usdt_usd`）− 1；**判讀優先用這個** |
| `options.dvol` | index | deribit | 隱含波動率指數（BTC / ETH） |
| `options.put_call_oi_ratio` | ratio | deribit | Put/Call 未平倉比 |
| `options.dvol_change_24h` | index | deribit | DVOL 24 小時變化（指數點） |
| `options.dvol_pctl_30d` | index | deribit | 當前 DVOL 在近 30 日的百分位（0–100） |
| `market.fear_greed` | index | alternative_me | 恐懼貪婪指數 0–100 |
| `market.fear_greed_label` | text | alternative_me | |
| `market.btc_dominance_pct` | % | coingecko | |
| `market.total_mcap_usd` | USD | coingecko | |
| `market.total_mcap_change_24h_pct` | % | coingecko | |
| `market.stablecoin_mcap_usd` | USD | defillama | |
| `market.stablecoin_mcap_change_7d_pct` | % | defillama | |
| `news.count_48h` | count | rss | 48 小時內相關新聞數 |
| `news.item_1` … `news.item_10` | text | rss | 值為標題；`meta`：`url`、`source`、`published_at`、`summary` |
| `portfolio.{base}.side` | text | manual | 例如 `portfolio.btc.side` = `long` |
| `portfolio.{base}.weight_pct` | % | manual | |
| `portfolio.{base}.pnl_pct` | % | 計算 | 有進場價時才有 |
| `portfolio.gross_exposure_pct` | % | 計算 | 權重絕對值總和 |

**v0.12 跨來源價格**：`cross.*` 三個價格類證據的各來源價格改用最佳買賣中價（Coinbase ticker `bid`/`ask`、OKX ticker `bidPx`/`askPx`、Binance `bookTicker`）；任一邊缺買賣價時退回最新成交價。`meta.price_basis` 為 `"mid"` 或 `"last"`（兩邊不同時取 `"last"`），`meta.as_of_gap_s` 為兩個來源抓取時間差（秒）。雷達 `stablecoin_depeg`、`coinbase_premium_extreme`、`exchange_spread` 在 `meta.as_of_gap_s` > 30 時不觸發。

`coin` 快照包含：price、deriv、cross、options（僅 BTC / ETH）、market、news（以 base 與幣名過濾）、portfolio。`market` 快照包含：market、BTC 與 ETH 的 price / deriv / cross / options（加前綴，例如 `btc.cross.coinbase_premium_adj_pct`、`eth.options.dvol_pctl_30d`）、news（全部）、portfolio。新增證據時必須同步更新本表。

日線指標（`ma*_1d`、`rsi14_1d`、`atr14_1d_pct`、`realized_vol_30d`、`high_30d`、`low_30d`、`trend_1d`）只用**已收盤**的日 K 計算；`price.last` 與報酬率用即時價。

## 6. Skill 與報告定義格式

### 6.1 `llm/skills/<name>/SKILL.md`

```markdown
---
name: derivatives-positioning
version: 1.0.0
description: 判斷合約市場的槓桿擁擠度與爆倉風險
evidence_groups: [deriv, price]      # 要送進這個 skill 的證據群組
inputs_from_skills: []                # 需要哪些前一階段 skill 的輸出（交叉驗證、反方、撰寫用）
---
（Markdown 本文：任務、分析步驟、判讀規則、輸出要求）
```

### 6.2 `llm/agents/<report>.yaml`

```yaml
name: coin-deep-dive
version: 1.0.0
report_type: coin_deep_dive
title: 單幣深度報告
scope: coin
stages:
  - parallel: [price-structure, derivatives-positioning, cross-market-premium, options-sentiment, news-triage, market-context, portfolio-impact]
  - parallel: [cross-validation, devils-advocate]
  - synthesis: report-writer
```

### 6.3 Prompt 組裝順序（後端實作）

1. `llm/prompts/system/base.md`（共用規則，放在最前面以利 prompt 快取）
2. `SKILL.md` 本文
2.5 `## Task Context`：`report_type`、`scope`、`symbol`（含 base）、`snapshot_created_at`
3. `## Evidence`：依 `evidence_groups` 篩選後的證據 JSON（`id`、`label`、`value`、`unit`、`source`、`as_of`、`meta`；新聞的 `meta` 去掉 `url`，保留媒體名、時間與摘要）。`meta` 裡的數字不可寫進報告（檢查器只比對 `value`）。
4. `## Upstream Skill Outputs`：`inputs_from_skills` 指定的 SkillOutput JSON
5. 輸出以 JSON Schema 約束（SkillOutput 或 ReportOutput）

每一次 LLM 呼叫都寫入 `llm_calls` 表：報告編號、步驟、供應商、模型、完整輸入、輸出、token 數、耗時，供稽核與重現。
