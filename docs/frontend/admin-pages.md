# 管理類頁面：/portfolio、/settings、/admin/users

擁有者：frontend-admin。這三頁都是登入後的 client 頁面，資料全部透過 TanStack Query 向同源 `/api/*` 取得（契約見 `docs/CONTRACTS.md` §3.2、§3.6、§3.7）。共用的 hook、型別與 UI 元件來自 frontend-core 的 `src/lib/*`、`src/components/ui/*`，這裡只描述三頁自己的結構與規則。

## 檔案配置

| 路徑 | 內容 |
|---|---|
| `src/app/(app)/settings/{page,settings-view}.tsx` | 設定頁組裝：左 8 欄（LLM 狀態、個人 key、公司 key），右 4 欄（帳號資訊、修改密碼）；手機改單欄 |
| `src/components/settings/llm-status-panel.tsx` | `GET /api/llm/status`：目前供應商（mock 顯示 `[MOCK]`）、模型、key 是否可用與來源，以及各供應商列表 |
| `src/components/settings/credential-panel.tsx` | `CredentialPanel scope="user" \| "org"`：列出該 scope 的 key（只顯示 `••••••••last4`）、新增／取代、刪除確認 |
| `src/components/settings/password-panel.tsx` | 修改密碼：目前密碼、新密碼、確認 |
| `src/components/settings/secret-mutations.ts` | 會帶機密的 mutation（存 key、改密碼） |
| `src/app/(app)/portfolio/{page,portfolio-view}.tsx` | 持倉頁組裝：四個數據磚＋持倉表＋新增／編輯對話框＋刪除確認 |
| `src/components/portfolio/position-form.tsx` | 新增／編輯表單與前端驗證（`validatePosition`） |
| `src/components/portfolio/positions-table.tsx` | 持倉表、`SideTag`（▲ LONG／▼ SHORT） |
| `src/app/(app)/admin/page.tsx` | `/admin` 導向 `/admin/users` |
| `src/app/(app)/admin/users/{page,users-view}.tsx` | 使用者管理組裝與權限閘門 |
| `src/components/admin/*` | `RoleBadge`、`Forbidden`（403 狀態）、`UsersTable`、`UserActionsMenu`（列操作下拉選單）、新增／編輯／重設密碼對話框、帶密碼的 mutation |

## 權限行為

| 角色 | /portfolio | /settings | /admin/users |
|---|---|---|---|
| admin | 可新增、編輯、刪除 | 個人 key ＋ 公司 key ＋ 改密碼 | 完整管理 |
| trader | 可新增、編輯、刪除 | 個人 key ＋ 改密碼 | 403 狀態 |
| researcher | 唯讀：隱藏新增／編輯／刪除，頁首顯示 `READ-ONLY` | 個人 key ＋ 改密碼 | 403 狀態 |

- 角色以 `useMe()` 判斷，只用來決定介面；真正的權限由後端檢查（寫入失敗會以 toast 顯示後端訊息）。
- 側欄只有 admin 看得到「使用者 USERS」，但直接輸入網址的非 admin 會看到 `Forbidden`（`403` ＋ `// ACCESS DENIED`），`useUsers` 也不會發出請求。
- 管理員不能對自己做會鎖死自己的事：自己那列的「重設密碼」「停用」停用，編輯對話框的角色欄鎖定（後端同樣會回 `cannot_demote_self`）。重設自己的密碼會撤銷自己所有 session，所以導向設定頁的「修改密碼」。

## 機密處理（API key 與密碼）

- 輸入框一律 `type="password"`，沒有 `name` 屬性；`<form method="post">`。即使 JS 尚未 hydrate 就送出，瀏覽器也不會把值放進 URL 或請求內容。
- 帶機密的 mutation 不用共用 hook（共用 hook 的預設 `gcTime` 會讓 variables 在 MutationCache 留 5 分鐘），改用 `secret-mutations.ts`、`admin/user-mutations.ts`：`gcTime: 0`，每次送出後在 `onSettled` 呼叫 `reset()`，機密不留在 React Query 的任何快取裡；查詢 key 從不包含機密。
- 成功後清空輸入框；toast 只顯示末四碼。程式中沒有任何 `console.*`。
- 後端只回傳 `key_last4`，前端顯示為 `••••••••ab12`（DESIGN.md › Inputs & Forms）。同供應商已有 key 時按鈕改為 `REPLACE 更新金鑰`，提示會取代哪一把。

## 持倉資料模型

契約的 `Position` 只有佔組合比例 `weight_pct`（脫敏），沒有數量；表格的「數量」以「權重 %」呈現，另有槓桿、進場均價、備註、更新時間。數據磚：持倉數（多／空筆數）、總曝險（權重絕對值總和）、淨曝險（多 − 空，帶 ▲▼ 與漲跌色）、最後更新時間。

前端驗證與後端一致：交易對自動補 `USDT`（`eth` → `ETHUSDT`）、權重 0–1000、均價 > 0、槓桿 0–200、備註 ≤ 200 字；後端回 `unknown_symbol` 時錯誤顯示在交易對欄。

## 介面規則（對照 DESIGN.md）

- 每頁只有一個 `button-primary`：持倉頁「ADD 新增持倉」、使用者頁「ADD 新增使用者」、設定頁「UPDATE 更新密碼」；存 key 用 `button-secondary`，刪除用 `button-danger` ＋ 確認對話框。
- 狀態用方括號文字：`[MOCK]`、`[ACTIVE]`、`[READY]`／`[NO KEY]`、`[ACTIVE]`／`[DISABLED]`、`[YOU]`、`[ADMIN]`；可用與否同時有 ✓／✕ 符號，不只靠顏色。靜態狀態不發光，`StatusLight` 只用在 `[MOCK]`。
- 多單 `▲ LONG` 用 `market-up`、空單 `▼ SHORT` 用 `market-down`。
- 每個資料區都有載入骨架、錯誤狀態（`[ERROR]` ＋ 重試 ＋ 技術細節）與空狀態（`// NO SIGNAL — …`）。
- 手機（< 768px）：持倉表只留交易對、方向、權重與 EDIT（刪除移到編輯對話框裡）；使用者表只留帳號、角色與 `▾` 操作選單；表頭只顯示中文。表格的捲動容器設為 `relative`，避免表格內的 `sr-only` 絕對定位元素把整頁撐出橫向捲動。
- 列操作下拉選單（Radix DropdownMenu）是 Level 3：`surface-3`、`hairline-strong` 邊框、`rounded-sm`、`shadow-level-3`。

## 驗證

```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve
cd apps/web && npm run dev -- -p 3100
cd apps/web && npm run lint && npm run build
```

Playwright 流程（admin 存刪個人與公司 key、密碼錯誤提示、新增／編輯／刪除持倉、新增使用者、改角色、停用／啟用、重設密碼；researcher 唯讀與 403、改自己密碼）截圖在 `.screenshots/admin-*.png`（1440×900、390×844）。
