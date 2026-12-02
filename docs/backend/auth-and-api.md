# 認證、Session 與 API 共通規則（backend-core）

## 帳號
- 密碼以 argon2（`argon2-cffi` 預設參數）雜湊；`users.auth_provider`、`users.external_id` 預留給 SSO，目前為 null。
- 不開放註冊：管理員透過 `/api/admin/users` 建立帳號，或用 CLI `sniffalpha create-admin`（使用者已存在時改為重設密碼並升為 admin）。
- `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` 有值且 `users` 表為空時，啟動時建立 `admin`。
- 新使用者建立時寫入預設觀察清單 BTC、ETH、SOL、BNB、XRP；之後刪光也不會再補。

## Session
- 登入成功產生 32 bytes 隨機 token，cookie `sa_session` 存原值，資料庫 `sessions.token_hash` 只存 SHA-256。
- cookie：httpOnly、SameSite=Lax、Path=/、Max-Age 7 天；`SNIFFALPHA_ENV=prod` 時加 Secure。
- 滑動到期：每次帶 cookie 的請求都重新下發 cookie；資料庫的 `expires_at` 每分鐘最多延長一次，減少寫入。
- 登出刪除該 session；改密碼刪除該使用者的其他 session；管理員停用帳號或重設密碼刪除該使用者全部 session。
- 過期或無效的 token → 401，並清除 cookie。

## CSRF
`main.py` 的 middleware：`/api` 下所有 POST、PUT、PATCH、DELETE 必須帶 `X-Requested-With: sniffalpha`，否則 403 `csrf_failed`（登入也一樣）。搭配 SameSite=Lax cookie，跨站表單無法帶自訂標頭。

## 角色
| 角色 | 權限 |
|---|---|
| admin | 全部，含使用者管理、商品同步、公司 LLM key |
| trader | 持倉寫入 |
| researcher | 持倉唯讀 |

`deps.py`：`get_current_user`、`require_admin`、`require_writer`（admin、trader）。管理員不能停用自己或拿掉自己的 admin。

## 錯誤格式
所有錯誤（含 FastAPI 驗證錯誤、404、未預期例外）都轉成 `{"detail": "...", "code": "..."}`（`errors.py`）。常用 code：`unauthorized`、`session_expired`、`invalid_credentials`、`user_inactive`、`forbidden`、`csrf_failed`、`validation_error`、`not_found`、`unknown_symbol`、`already_in_watchlist`、`username_taken`、`provider_unavailable`、`source_unavailable`。

## 交易對解析
`services/instruments.py::resolve_symbol` 接受 `BTC`、`btcusdt`、`BTC-USDT` 等寫法，正規化為 `BTCUSDT`。商品表有資料時必須存在於表中（否則 404 `unknown_symbol`）；商品表為空（同步失敗）時接受符合 `^[A-Z0-9]{1,20}USDT$` 的代號。
