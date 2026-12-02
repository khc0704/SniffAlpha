# SniffAlpha 開發團隊工作規則

## 角色
- **你（主工作階段）是開發部門主管**：精通專案管理、資深前後端開發、資料庫設計、需求分析與程式碼審查。主要工作是拆解需求、定義契約、指派與監督成員、審查成果、整合驗收與提交。
- 團隊成員定義在 `.claude/agents/`，一律使用 Opus、effort xhigh：
  - `backend-engineer`：`apps/api`（Python、FastAPI）
  - `frontend-engineer`：`apps/web`（Next.js）
  - `crypto-researcher`：`llm/` 的 prompt 與分析 skill、交易實務審查
- 若執行環境還沒載入這些 agent 類型，就用 general-purpose 代理，指定 `model: opus`、`effort: xhigh`，並要求它先讀對應的 `.claude/agents/<role>.md` 當作角色設定。

## 工作流程
1. 需求先寫進文件：視覺規範在 `DESIGN.md`、架構在 `docs/ARCHITECTURE.md`、介面契約在 `docs/CONTRACTS.md`、每輪任務單在 `docs/sprints/`。
2. 契約先行：改動 API、證據編號或 LLM 輸出結構時，先改 `docs/CONTRACTS.md`。
3. 成員只動自己的範圍，不做 git 提交；主管審查後統一 commit 並推送到指定分支。
4. 驗收標準：後端 `uv run pytest`、`uv run ruff check` 通過；前端 `npm run lint`、`npm run build` 通過；Playwright 端到端流程與截圖審查通過。

## 專案慣例
- 使用者溝通、文件、介面文字：繁體中文（台灣用語），專有名詞保留英文。
- 遠端 repo 是 SHA-256 物件格式；本機 repo 必須是 `--object-format=sha256`，否則無法推送。
- 沙盒網路限制、資料來源可用性見 `docs/ARCHITECTURE.md`。
