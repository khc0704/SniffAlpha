# SniffAlpha 架構與決策紀錄

SniffAlpha 是加密基金內部的投資研究前台，使用者是 quant trader 與研究員。它的定位是**交易團隊的事件雷達與決策紀錄系統**，而不是「AI 告訴你要不要進場」的工具。核心價值有三：

1. **事件雷達**：把爆倉異常、資金費率極端值、上下架公告、鯨魚轉帳、重大新聞整合成一條事件流，依「異常程度 × 與持倉的相關性」排序。
2. **訊號計分板**：每個訊號、警報、LLM 建議都自動追蹤之後的價格表現，累積「哪些訊號在我們手上真的有用」。
3. **決策日誌**：交易員一鍵記錄「看到什麼、決定什麼、為什麼」，系統附上當下的數據快照。

LLM 研究報告是第一個交付的功能，因為它只需要「當下的資料快照」，可以最快拿給交易員試用。

## 已確定的決策

| 主題 | 決策 |
|---|---|
| 前端 | Next.js（App Router、TypeScript、Tailwind），視覺規範見 `DESIGN.md` |
| 後端 | Python 3.12+、FastAPI、SQLAlchemy 2、Alembic、uv 管理 |
| 應用資料庫 | 開發期 SQLite（WAL 模式）；正式環境換 PostgreSQL，只改連線字串 |
| 市場資料儲存 | 不預存大量歷史；秒級資料只在記憶體處理，落地的是分鐘級彙總（Parquet / DuckDB，Phase 2 起） |
| 帳號 | 自建帳號：argon2 雜湊、httpOnly session cookie、角色 admin / trader / researcher，管理員建立帳號、不開放註冊；資料表預留 SSO 欄位 |
| 資料來源 | 零預算、免費公開 API，多來源互相備援（見下表） |
| 交易所帳戶 | 只接 Binance、唯讀；Phase 4 才做。目前持倉由使用者手動輸入 |
| LLM | 後端呼叫；支援 Gemini / Claude / OpenAI 與假模型（mock）；個人 key 優先、其次公司 key、其次環境變數，都沒有就用 mock |
| LLM key 安全 | 用主金鑰（Fernet）加密存放；畫面只顯示末四碼；永不回傳完整 key；永不寫入 log |
| 持倉送 LLM | 預設脫敏：只送比例與損益百分比，不送數量 |
| 報告可信度 | 數字由程式算、LLM 只判讀；每個論點引用證據編號；自動檢查數字可追溯；存下資料快照與 prompt 版本 |
| 開發環境 | Claude 沙盒（雲端）為主，程式碼推到 GitHub；使用者本機為 WSL |

## 資料來源（免費）

| 類別 | 來源 | 沙盒可用 | 備註 |
|---|---|---|---|
| 現貨行情 | Binance `data-api.binance.vision` | ✅ | 官方純行情入口 |
| 歷史資料 | Binance `data.binance.vision` | ✅ | 回測用，按需下載 |
| 合約行情 | Binance `fapi.binance.com` | ❌ 451 | 沙盒在受限地區；正式環境可用 |
| 衍生品（資金費率、OI、多空比、爆倉、基差） | OKX 公開 API | ✅ | 沙盒內的衍生品主來源 |
| 美國現貨溢價 | Coinbase Exchange 公開 API | ✅ | Coinbase 溢價 |
| 選擇權 | Deribit 公開 API | ✅ | 只有 BTC / ETH |
| 市場總覽 | CoinGecko（keyless）、alternative.me 恐懼貪婪指數 | ✅ | 每日更新即可 |
| 穩定幣 | DefiLlama stablecoins | ✅ | |
| 新聞 | CoinDesk / Cointelegraph / Decrypt / The Block / Bitcoin Magazine RSS | ✅ | 只存標題、摘要、連結 |
| Bybit | 公開 API | ❌ 403 | 沙盒在受限地區 |

## 系統元件

```
apps/web (Next.js :3000)
   │  /api/* 由 Next rewrites 轉到後端（同源 cookie）
   ▼
apps/api (FastAPI :8000)
   ├─ auth / users / watchlist / portfolio / instruments
   ├─ market adapters（每個來源一個 adapter，記錄健康狀態）
   ├─ snapshot builder（抓資料 → 計算指標 → 產生帶編號的證據）
   ├─ report engine（讀 llm/ 的 skills 與 agents → 平行跑 skill → 交叉驗證與反方 → 綜合撰寫 → 自動檢查）
   └─ SQLite（data/sniffalpha.db）
llm/  ← 研究員維護的 prompt、skill、報告定義（Markdown / YAML，git 版本控制）
```

## 開發路線

| 階段 | 內容 | 狀態 |
|---|---|---|
| Phase 0 | 專案骨架、帳號、商品主檔、觀察清單、資料快照服務、持倉手動輸入 | 進行中 |
| Phase 1 | 報告引擎 MVP：單幣深度報告、每日晨報；報告閱讀與回饋 | 進行中 |
| Phase 2 | 即時分析引擎、事件雷達、事件快報（需要 24 小時開機的機器） | 未開始 |
| Phase 3 | 訊號計分板、決策日誌 | 未開始 |
| Phase 4 | 回測（按需下載歷史）、Binance 唯讀帳戶整合 | 未開始 |
| 之後 | SSO、多資產（台股、美股、港股）、付費資料源 | 未開始 |

## 團隊分工

| 角色 | 負責範圍 |
|---|---|
| 開發主管 | 需求分析、契約定義、指派與審查、整合驗收 |
| 資深後端工程師 | `apps/api`：API、資料庫、資料來源 adapter、快照、報告引擎、測試 |
| 資深前端工程師 | `apps/web`：依 `DESIGN.md` 實作所有頁面與元件 |
| 交易員兼研究員 | `llm/`：系統 prompt、skill 判讀規則、報告結構；審查指標與證據設計 |

介面契約見 `docs/CONTRACTS.md`。
