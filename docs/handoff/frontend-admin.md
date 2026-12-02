# 交接檔：frontend-admin（Sprint 01）

最後更新：2026-12-02 22:35 UTC

## 範圍（只能寫這些）
- `apps/web/src/app/(app)/{portfolio,settings,admin}/**`
- `apps/web/src/components/{portfolio,settings,admin}/**`
- `docs/frontend/admin-pages.md`

`src/lib/*`、`src/components/ui/*`、`src/components/shell/*` 屬於 frontend-core，只讀。

## 任務
`docs/sprints/sprint-01.md` 前端第 7–9 頁：/portfolio、/settings、/admin/users。交付 00:10 UTC。優先序：/settings → /portfolio → /admin/users。

## 已完成
- （開工中）

## 進行中
- 閱讀 frontend-core 已完成的 board／report 頁面與共用元件。

## 下一步
1. /settings
2. /portfolio
3. /admin/users
4. lint／build、Playwright 截圖、`docs/frontend/admin-pages.md`

## 重要決策

## 踩過的坑

## 給其他成員的請求

## 如何執行與測試
```bash
cd apps/api && SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=admin1234 uv run sniffalpha serve   # admin / admin1234
cd apps/web && npm run dev -- -p 3100
cd apps/web && npm run lint && npm run build
```
