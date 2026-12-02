# SniffAlpha

加密基金內部的投資研究前台：觀察清單即時看板、單幣數據快照、LLM 研究報告，之後擴充事件雷達、訊號計分板與決策日誌。

| 文件 | 內容 |
|---|---|
| [`DESIGN.md`](DESIGN.md) | 視覺規範（Neon Terminal 賽博朋克風格） |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 架構、已確定的決策、開發路線 |
| [`docs/CONTRACTS.md`](docs/CONTRACTS.md) | API、證據目錄、LLM 輸出結構等介面契約 |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | 本機（WSL）安裝、啟動、備份與疑難排解 |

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
