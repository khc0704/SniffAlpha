# SniffAlpha

加密基金內部的投資研究前台，定位為「事件雷達＋訊號計分板＋決策日誌」，以 LLM 報告引擎產生可追溯的研究報告。

目前已有：
- **看板**：觀察清單即時行情、市場數據磚、事件雷達（穩定幣脫鉤、駭客與交易所被駭、資金費率極端、OI 堆積、放量突破、溢價與價差、DVOL 急升）。
- **單幣頁**：K 線（含表格檢視）、資料快照（帶編號的證據）、單幣深度報告。
- **報告**：mock / Gemini / Claude / OpenAI（BYOK），多個分析 skill 平行判讀、交叉驗證後由 report-writer 成文；自動檢查數字可追溯、方向、用詞。
- **記分板**：報告方向事後是否被價格驗證，到期定格；顯示連結的決策數。
- **決策紀錄**：交易員的決策、論點、失效條件，連結報告並顯示報告結果。
- **eval**：`python -m sniffalpha.llm.eval_runner` 對 skill 與報告層級案例做回歸檢查。

| 文件 | 內容 |
|---|---|
| [`DESIGN.md`](DESIGN.md) | 視覺規範（Neon Terminal 賽博朋克風格） |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 架構、已確定的決策、開發路線 |
| [`docs/CONTRACTS.md`](docs/CONTRACTS.md) | API、證據目錄、LLM 輸出結構等介面契約 |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | 本機（WSL）安裝、啟動、備份與疑難排解 |
| [`docs/RESEARCH_NOTES.md`](docs/RESEARCH_NOTES.md) | 研究員對證據、訊號與報告規則的審閱 |
| [`docs/sprints/`](docs/sprints/) | 每輪任務單與 Sprint 02 待辦 |
| [`docs/handoff/`](docs/handoff/) | 各成員交接檔 |

## 專案結構

```
apps/api   FastAPI 後端（Python、uv）
apps/web   Next.js 前端
llm/       系統 prompt、分析 skill、報告定義
docs/      設計文件
scripts/   開發用腳本（dev.sh 同時啟動前後端）
```

## 如何執行

完整步驟（安裝 uv、Node.js、環境變數、主金鑰、第一個管理員、LLM key、備份、常見問題）見 **[`docs/RUNBOOK.md`](docs/RUNBOOK.md)**。已完成第一次設定後，在 repo 根目錄執行：

```bash
./scripts/dev.sh
```

然後在瀏覽器開 `http://localhost:3000`。
