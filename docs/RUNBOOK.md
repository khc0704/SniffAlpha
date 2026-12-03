# SniffAlpha 本機執行手冊（WSL Ubuntu）

這份手冊寫給第一次在自己電腦（Windows + WSL2 Ubuntu）上執行 SniffAlpha 的人。照順序做完第 1–3 節就能登入看盤。

**驗證標記**：所有指令都在開發沙盒（Ubuntu 24.04、uv 0.11.32、Node.js 22.23.5、npm 10.9.9、git 2.43.0、Python 3.13）實際執行過。標示「未在沙盒驗證」的指令沒有在沙盒執行過，主要是 WSL 專屬步驟、需要 sudo 的系統安裝，以及從網路下載安裝腳本的步驟。

| 元件 | 位置 | 預設網址 |
|---|---|---|
| 後端 API（FastAPI） | `apps/api` | `http://127.0.0.1:8000` |
| 前端網頁（Next.js） | `apps/web` | `http://localhost:3000` |
| 資料庫與主金鑰 | `data/`（repo 根目錄） | — |

前端會把 `/api/*` 轉送到後端，瀏覽器只需要開前端網址。

---

## 1. 事前準備

### 1.1 WSL 注意事項（未在沙盒驗證）
- 使用 WSL2 與 Ubuntu 22.04 或 24.04。
- 把專案放在 Linux 檔案系統（例如 `~/SniffAlpha`），**不要放在 `/mnt/c/...`**。放在 Windows 磁碟會讓檔案監看與安裝套件很慢，`chmod` 也可能無效。
- 在 Windows 的瀏覽器開 `http://localhost:3000` 即可連到 WSL 裡的前端（WSL2 預設會轉送 localhost）。

### 1.2 git
遠端 repo 使用 SHA-256 物件格式，建議 git 2.43 以上（沙盒用 2.43.0 正常運作）。

```bash
git --version
```

版本太舊或沒有安裝時（未在沙盒驗證）：

```bash
sudo apt update && sudo apt install -y git
```

Ubuntu 22.04 內建的 git 是 2.34，可以改用官方 PPA 取得新版（未在沙盒驗證）：

```bash
sudo add-apt-repository -y ppa:git-core/ppa && sudo apt update && sudo apt install -y git
```

下載專案（未在沙盒驗證；repo 是私有的，需要先用 GitHub 帳號登入，例如 `gh auth login`）：

```bash
git clone https://github.com/khc0704/SniffAlpha.git ~/SniffAlpha
```

### 1.3 uv（Python 套件管理）
後端需要 Python 3.12 以上；沒有合適的 Python 時，`uv sync` 會自動下載。

安裝 uv（未在沙盒驗證）：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

裝完重新開一個終端機，確認版本：

```bash
uv --version
```

### 1.4 Node.js
前端用 Next.js 16.5.0，**需要 Node.js 20.9 以上**（Next.js 套件宣告的 `engines`），建議用 Node.js 22 LTS。Ubuntu `apt` 內建的 nodejs 版本太舊，不要用。

用 nvm 安裝（未在沙盒驗證）：

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
```

重新開一個終端機後：

```bash
nvm install 22
node --version
npm --version
```

---

## 2. 第一次設定

### 2.1 安裝相依套件

```bash
cd ~/SniffAlpha/apps/api
uv sync
cd ../web
npm ci
```

### 2.2 後端環境變數 `apps/api/.env`
後端從 `apps/api/.env` 讀設定，範本是 `apps/api/.env.example`。下面的指令會複製範本，並產生一把主金鑰寫進去：

```bash
cd ~/SniffAlpha/apps/api
cp .env.example .env
KEY=$(uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
sed -i "s|^SNIFFALPHA_MASTER_KEY=.*|SNIFFALPHA_MASTER_KEY=$KEY|" .env
```

接著用編輯器打開 `.env`，設定第一個管理員的密碼。最少需要確認的內容如下：

```dotenv
SNIFFALPHA_ENV=dev
SNIFFALPHA_MASTER_KEY=（上面指令產生的 44 字元金鑰）
SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=（自己設定，至少 8 個字元）
SNIFFALPHA_LLM_PROVIDER=mock
```

| 變數 | 要不要改 | 說明 |
|---|---|---|
| `SNIFFALPHA_MASTER_KEY` | **建議設定** | 加密資料庫裡的 LLM API key。留空時，dev 模式第一次啟動會自動產生並存到 `data/master.key`。兩種做法都可以，但**都要備份**（見第 5 節）。 |
| `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` | **第一次必填** | 資料庫還沒有任何使用者時，啟動會建立帳號 `admin` 並使用這個密碼。登入改完密碼後就可以清空。 |
| `SNIFFALPHA_ENV` | 保持 `dev` | `prod` 會強制要求主金鑰，並把登入 cookie 設成只能走 HTTPS。 |
| `SNIFFALPHA_LLM_PROVIDER` | 之後再改 | 預設 `mock`，不需要任何 key 就能產生示範報告。 |
| 其他 | 不用改 | 路徑、逾時都有預設值。 |

前端不需要 `.env`。只有當後端不在 `127.0.0.1:8000` 時，才需要設定 `SNIFFALPHA_API_URL`（`scripts/dev.sh` 會自動帶）。

**主金鑰一旦開始使用就不要更換。** 換掉或遺失主金鑰，已存的 LLM key 都無法解密。

### 2.3 建立第一個管理員
以下兩種方式選一種：

- **環境變數**：設好 `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` 後直接啟動（第 3 節）。帳號是 `admin`，只在資料庫沒有任何使用者時才會建立。
- **指令**：自己指定帳號名稱：

  ```bash
  cd ~/SniffAlpha/apps/api
  uv run sniffalpha create-admin --username alice --password '至少8個字元的密碼'
  ```

  帳號已存在時，這個指令會把它重設為管理員並換成新密碼，所以也可以用來處理忘記密碼的情況。省略 `--password` 會改成互動式輸入，密碼不會留在 shell 歷史紀錄裡（未在沙盒驗證）。

---

## 3. 啟動

### 3.1 一個指令同時啟動（建議）

```bash
cd ~/SniffAlpha
./scripts/dev.sh
```

- 腳本會先檢查 `uv`、`node`、`npm` 是否存在，以及 Node.js 是否為 20.9 以上；如果 `apps/web/node_modules` 不存在，會先跑 `npm ci`。
- **Ctrl-C 會同時停止後端與前端**。任一邊啟動失敗（例如 port 被占用），另一邊也會一起停止。
- 換 port：

  ```bash
  API_PORT=8100 WEB_PORT=3200 ./scripts/dev.sh
  ```

### 3.2 分開啟動
在兩個終端機分別執行。

終端機 1（後端）：

```bash
cd ~/SniffAlpha/apps/api
uv run sniffalpha serve
```

終端機 2（前端）：

```bash
cd ~/SniffAlpha/apps/web
npm run dev
```

後端換 port 時，前端要用 `SNIFFALPHA_API_URL` 指過去：

```bash
uv run sniffalpha serve --port 8100
SNIFFALPHA_API_URL=http://127.0.0.1:8100 npm run dev -- --port 3200
```

確認後端已啟動：

```bash
curl http://127.0.0.1:8000/api/health
```

應該回傳 `{"status":"ok","version":"0.1.0"}`。

### 3.3 開啟網頁與第一次登入
1. 瀏覽器開 **`http://localhost:3000`**。要用 `localhost`，**不要用 `127.0.0.1`**：開發模式的 Next.js 會擋掉來自 `127.0.0.1` 的開發資源請求，頁面無法完成載入，登入按鈕會一直是灰色（沙盒實測）。
2. 用 `admin` 與 `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD` 的密碼登入（或第 2.3 節自訂的帳號）。
3. 到「設定」頁修改密碼，然後清空 `.env` 的 `SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD`。
4. 第一次啟動時，後端會在背景同步 Binance 現貨 USDT 交易對（約 750 檔），搜尋商品可能要等一兩分鐘才有結果。也可以手動同步：

   ```bash
   cd ~/SniffAlpha/apps/api
   uv run sniffalpha sync-instruments
   ```

新帳號預設的觀察清單是 BTC、ETH、SOL、BNB、XRP。

---

## 4. 設定 LLM API key
預設供應商是 `mock`：報告由固定規則產生，畫面標示 `[MOCK]`，只適合測試流程。要產生真正的 AI 判讀，需要設定 Gemini、Anthropic 或 OpenAI 的 API key。

### 4.1 在「設定」頁輸入 key
1. 左側導覽進入「設定 SETTINGS」。
2. 在「PERSONAL KEYS 個人金鑰」選擇供應商、貼上 API key，按「SAVE 儲存金鑰」。
3. 管理員還會看到「ORG KEYS 公司金鑰」，設定給全體成員共用的 key。

**優先順序**：個人 key → 公司 key → 環境變數（`GEMINI_API_KEY`、`ANTHROPIC_API_KEY`、`OPENAI_API_KEY`）。系統只會使用你自己的個人 key，不會用到別人的個人 key。

key 會用主金鑰加密後存進資料庫，畫面上只顯示末四碼。建議一律在設定頁輸入；寫在 `.env` 的 key 優先序最低，而且是明文。

### 4.2 切換預設供應商
在 `apps/api/.env` 修改以下設定，然後重新啟動後端：

```dotenv
SNIFFALPHA_LLM_PROVIDER=gemini
```

可用的值有 `mock`、`gemini`、`anthropic`、`openai`。重啟後可以在「設定」頁的 LLM 狀態區塊確認該供應商可用、key 的來源，畫面也不再顯示 `[MOCK]`。

模型由 `GEMINI_MODEL`、`ANTHROPIC_MODEL`、`OPENAI_MODEL` 決定（預設值見 `.env.example`），改完同樣要重啟。

### 4.3 Gemini 免費額度（適合測試）
- 在 Google AI Studio 申請 Gemini API key，免費額度足夠測試報告流程。
- **注意**：依 Google 的服務條款，免費額度的輸入與輸出可能被 Google 用來改善產品，也可能經過人工審閱。報告的 prompt 包含持倉、觀察清單與內部研究內容，**真實持倉請不要用免費額度**；正式使用請改用付費方案或其他供應商。
- 沙盒沒有真實的 API key，第 4 節實際呼叫 LLM 的部分未在沙盒驗證；設定頁的操作步驟依照目前的介面撰寫。

---

## 5. 資料與備份

### 5.1 檔案位置
所有執行期資料都在 repo 根目錄的 `data/`：

| 檔案 | 內容 |
|---|---|
| `data/sniffalpha.db` | SQLite 資料庫：使用者、登入 session、觀察清單、持倉、快照、報告、LLM 呼叫紀錄、決策紀錄、**加密後的 LLM key** |
| `data/sniffalpha.db-wal`、`data/sniffalpha.db-shm` | SQLite WAL 模式的暫存檔，執行中可能包含尚未寫回主檔的資料 |
| `data/master.key` | 只有在 `SNIFFALPHA_MASTER_KEY` 留空時才會產生 |

`data/`、`*.db`、`master.key`、`.env` 都已列在 `.gitignore`，不會被提交到 git。

### 5.2 主金鑰（最重要）
- 主金鑰用來加密資料庫裡的 LLM API key。
- **主金鑰遺失或被更換，已存的 key 就再也無法解密**，只能到設定頁刪除後重新輸入。
- 主金鑰要**和資料庫分開備份**，例如存進密碼管理器。兩者放在一起，只要一起外流，key 就能被解開。
- 主金鑰放在哪裡：有設定 `SNIFFALPHA_MASTER_KEY` 時在 `apps/api/.env`；留空時在 `data/master.key`。

### 5.3 備份資料庫
不用停止伺服器。用 SQLite 的線上備份，不要在執行中只複製 `.db` 檔（最新的寫入可能還在 `-wal` 檔裡）：

```bash
mkdir -p ~/sniffalpha-backup
cd ~/SniffAlpha/apps/api
uv run python -c "import sqlite3, sys; sqlite3.connect(sys.argv[1]).backup(sqlite3.connect(sys.argv[2]))" ../../data/sniffalpha.db ~/sniffalpha-backup/sniffalpha-$(date +%Y%m%d).db
```

### 5.4 還原
先停止後端與前端，再執行以下指令（把 `20261202` 換成要還原的日期）：

```bash
cd ~/SniffAlpha/apps/api
cp ~/sniffalpha-backup/sniffalpha-20261202.db ../../data/sniffalpha.db
rm -f ../../data/sniffalpha.db-wal ../../data/sniffalpha.db-shm
```

還原時要搭配**當時的主金鑰**，否則備份裡的 LLM key 無法解密。

在 Windows 檔案總管可以從 `\\wsl$\Ubuntu\home\<你的帳號>\sniffalpha-backup` 把備份複製到其他地方（未在沙盒驗證）。

---

## 6. 測試

```bash
cd ~/SniffAlpha/apps/api
uv run pytest
uv run ruff check
cd ../web
npm run lint
npm run build
```

- `uv run pytest` 約 40 秒。測試使用暫存資料庫與錄製好的資料來源回應，不會動到 `data/`。
- `npm run build` 會寫入 `apps/web/.next`。建議先停掉 `npm run dev` 再 build（兩者同時執行的情況未在沙盒驗證）。

### 6.1 端到端截圖（Playwright）
這個腳本會用真實瀏覽器走一遍登入、看板、報告、決策紀錄等流程，桌面與手機版各截一次圖，共約 40 張，存在 `apps/web/.screenshots/`。

**它會寫入測試資料**（決策紀錄、觀察清單、報告），建議搭配另一個資料庫執行。

1. 安裝 Playwright 套件（不會改動 `package.json`）：

   ```bash
   cd ~/SniffAlpha/apps/web
   npm install --no-save playwright@1.63.0
   ```

2. 安裝 Chromium 瀏覽器與系統相依套件（未在沙盒驗證；沙盒已預先安裝瀏覽器）：

   ```bash
   npx playwright install --with-deps chromium
   ```

3. 用測試資料庫在另一組 port 啟動服務（終端機 1）：

   ```bash
   cd ~/SniffAlpha
   SNIFFALPHA_DATABASE_URL=sqlite:///../../data/e2e.db SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD=e2e-pass-123 API_PORT=8100 WEB_PORT=3200 ./scripts/dev.sh
   ```

4. 執行截圖腳本（終端機 2），約 1 分鐘：

   ```bash
   cd ~/SniffAlpha/apps/web
   WEB_URL=http://localhost:3200 SA_USER=admin SA_PASS=e2e-pass-123 node scripts/e2e-screenshots.cjs
   ```

`WEB_URL` 一樣要用 `localhost`，原因同第 3.3 節。

### 6.2 LLM eval（prompt 與 skill 回歸檢查）
改了 `llm/` 的 prompt、skill、agent，或改了組 prompt 的程式之後，都要跑一次。它會用 `llm/skills/*/evals/` 和 `llm/agents/*/evals/` 的案例逐一執行，再和每個案例的 `expected` 比對。預設的 mock provider 不需要 API key，也不連網，幾秒內就跑完。

```bash
cd ~/SniffAlpha/apps/api
uv run python -m sniffalpha.llm.eval_runner          # 全部案例，provider=mock
uv run python -m sniffalpha.llm.eval_runner -v       # 列出每個案例的所有檢查項目
uv run python -m sniffalpha.llm.eval_runner --only coin-deep-dive   # 只跑某個 skill 或 agent
```

- 案例目錄預設是 `SNIFFALPHA_LLM_DIR`（`../../llm`），也可以用 `--llm-dir` 指定。
- 加上 `--provider gemini`（或 `anthropic`、`openai`）會改用真實供應商。key 讀「設定」頁的組織 key，沒有就讀環境變數。**會依案例數計費**，結果也可能每次不同。

**怎麼看輸出**：每個案例一行，最後一行是總計。

```
PASS  derivatives-positioning/case-1  stance=mixed（參考 mixed） confidence=low  通過 10、略過 2（must_mention、must_not）
FAIL  cross-validation/case-1  stance=bullish（參考 mixed） confidence=medium  失敗：stance：得到 bullish，可接受 mixed；…  通過 9、略過 2（…）
總計 3 個案例：PASS 2、FAIL 1、SKIP 0（provider=mock，model=mock-v1）
```

- 第一欄是狀態：
  - `PASS`：所有會判定的檢查都通過。
  - `FAIL`：有檢查沒通過，或執行出錯（`錯誤：…`，例如找不到 skill、輸出不符合 schema）。
  - `SKIP`：沒有可以由程式判定的項目，或 prompt 的前提不成立（`略過原因：…`）。
- `stance=`／`direction=` 是這次的輸出，括號裡是案例的參考答案。參考答案只用來對照，不判定。
- `失敗：` 後面逐項列出沒通過的檢查和原因。`validation` 指 §4.3 的數字檢查器：數字無法追溯，或引用了不存在的證據編號。
- `略過`：
  - `must_mention`、`must_not` 是給人或 LLM 評審看的自然語言要求，程式不判定。
  - 其他名稱表示 runner 還不支援的欄位。
- mock 是規則產生的輸出。用 mock 跑出 FAIL 時，先分清楚是 mock 的規則跟 SKILL 不一致，還是 prompt 或流程出了錯。

**結束碼**（可以直接接在腳本或 CI 後面）：

| 結束碼 | 意義 |
|---|---|
| 0 | 沒有 FAIL（只有 PASS、SKIP 也算） |
| 1 | 至少一個案例 FAIL |
| 2 | 找不到案例（例如 `--only` 打錯），或 provider 建不起來（例如真實供應商沒有 key） |

欄位定義與判定規則見 `docs/backend/eval-runner.md`。

---

## 7. 常見問題

### 7.1 port 被占用
症狀：後端顯示 `[Errno 98] error while attempting to bind on address ('127.0.0.1', 8000): address already in use`。

找出占用 port 的程式：

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

確認是舊的 SniffAlpha 後，用 `kill <PID>` 結束它；或改用其他 port：

```bash
API_PORT=8100 WEB_PORT=3200 ./scripts/dev.sh
```

沒有 `lsof` 時可以安裝（未在沙盒驗證）：`sudo apt install -y lsof`。

### 7.2 登入按鈕一直是灰色
網址用了 `127.0.0.1`。請改開 `http://localhost:3000`（見第 3.3 節）。

### 7.3 Binance 等交易所的地區限制
系統刻意只用不受地區限制的端點：Binance 只用純行情入口 `data-api.binance.vision`，衍生品資料（資金費率、未平倉量、爆倉、基差）改由 OKX 提供，**不使用** `api.binance.com` 與 `fapi.binance.com`。

| 主機 | 用途 | 沙盒結果 | 台灣網路 |
|---|---|---|---|
| `data-api.binance.vision` | 現貨行情、K 線、商品清單 | 200 | 預期可連（未在沙盒驗證） |
| `api.binance.com` | （未使用） | 451 地區限制 | 預期可連（未在沙盒驗證） |
| `fapi.binance.com` | （未使用） | 451 地區限制 | 預期可連（未在沙盒驗證） |
| `www.okx.com` | 衍生品、OKX 現貨價 | 200 | 預期可連（未在沙盒驗證） |
| `api.exchange.coinbase.com` | Coinbase 溢價、USDT/USD | 200 | 預期可連（未在沙盒驗證） |
| `www.deribit.com` | DVOL、選擇權 | 200 | 預期可連（未在沙盒驗證） |
| `api.alternative.me`、`api.coingecko.com`、`stablecoins.llama.fi` | 恐懼貪婪、總市值、穩定幣 | 200 | 預期可連（未在沙盒驗證） |

美國等受限地區的 IP 連 Binance 主站與合約 API 會得到 HTTP 451；OKX 也限制部分地區（含美國）的服務（未在沙盒驗證）。連不上的來源不會讓系統當掉：該證據值會是空值，錯誤記在快照裡，狀態燈顯示 `[STALE]` 或 `[ERROR]`。

逐一測試連線：

```bash
for u in https://data-api.binance.vision/api/v3/ping https://api.binance.com/api/v3/ping https://fapi.binance.com/fapi/v1/ping "https://www.okx.com/api/v5/public/time" https://api.exchange.coinbase.com/time "https://www.deribit.com/api/v2/public/get_time" "https://api.alternative.me/fng/" "https://api.coingecko.com/api/v3/ping" "https://stablecoins.llama.fi/stablecoins?includePrices=false"; do printf "%s " "$u"; curl -s -o /dev/null -m 10 -w "%{http_code}\n" "$u"; done
```

`200` 代表可連；`451` 或 `403` 代表地區限制；`000` 代表連線失敗（網路、DNS 或 proxy 問題）。

### 7.4 資料來源顯示 `[STALE]`
- **右上角狀態燈**依後端各資料來源最近一次呼叫的結果顯示：
  - `[LIVE]`：全部正常。
  - `[STALE]`：至少一個來源最近一次失敗，或剛啟動還沒有任何來源回報。
  - `[ERROR]`：全部失敗。

  滑鼠移到燈號上會列出每個來源的狀態與錯誤訊息。
- **看板某一列顯示 `[STALE]`**：該列超過 3 分鐘沒有更新。
- **後端的行為**：來源失敗時，15 分鐘內會先回傳上一次成功的值，超過 15 分鐘才變成空值。
- **處理方式**：
  1. 看燈號提示是哪個來源。
  2. 用第 7.3 節的指令測連線。
  3. 常見原因：
     - VPN 或 proxy。
     - CoinGecko 的免費 API 限流（HTTP 429，等幾分鐘會恢復）。
     - 電腦睡眠喚醒後 WSL 時鐘落後，可用 `sudo hwclock -s` 校正（未在沙盒驗證）。

### 7.5 公司 proxy 或自簽憑證（`SSL_CERT_FILE`）
沙盒本身就在會攔截 HTTPS 的 proxy 後面，靠 `HTTPS_PROXY`、`NO_PROXY`、`SSL_CERT_FILE`、`NODE_EXTRA_CA_CERTS` 這組環境變數運作（沙盒的憑證路徑不同）。

1. 把公司根憑證加進系統信任清單（未在沙盒驗證）：

   ```bash
   sudo cp corp-root-ca.crt /usr/local/share/ca-certificates/
   sudo update-ca-certificates
   ```

2. 在 `~/.bashrc` 設定（網址換成公司 proxy）：

   ```bash
   export HTTPS_PROXY=http://proxy.example.com:8080
   export NO_PROXY=localhost,127.0.0.1,::1
   export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
   export NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt
   export UV_SYSTEM_CERTS=true
   ```

- 後端抓資料用的 HTTP 用戶端會讀 `HTTPS_PROXY`，並在系統預設憑證之外額外載入 `SSL_CERT_FILE`。
- `NO_PROXY` **一定要包含 `localhost,127.0.0.1`**，否則前端轉送給後端的請求會被送去 proxy。
- `NODE_EXTRA_CA_CERTS` 給 npm 與 Next.js 使用，`UV_SYSTEM_CERTS` 讓 uv 使用系統憑證。沙盒用的是舊名稱 `UV_NATIVE_TLS=true`，uv 0.11 會提示它已改名為 `UV_SYSTEM_CERTS`；新名稱未在沙盒驗證。
- LLM 供應商的 SDK 是否也讀 `SSL_CERT_FILE` 未在沙盒驗證。
- **不要用關閉 TLS 驗證的方式繞過憑證錯誤。**

---

## 8. 升級到新版本
1. 先備份資料庫（第 5.3 節）。
2. 停止服務。
3. 執行以下指令（`git pull` 未在沙盒驗證）：

   ```bash
   cd ~/SniffAlpha
   git pull
   cd apps/api
   uv sync
   cd ../web
   npm ci
   cd ../..
   ./scripts/dev.sh
   ```

- **資料庫結構升級是自動的**：後端啟動時會執行 Alembic migration，升到最新版本（`create-admin`、`sync-instruments` 也會）。log 會出現 `Running upgrade ... -> ...`。
- migration 沒有自動降版，所以升級前一定要先備份。
- 新版可能加了新的環境變數。比對範本與自己的設定：

  ```bash
  cd ~/SniffAlpha/apps/api
  diff .env.example .env
  ```

---

## 9. 指令速查

| 目的 | 指令 |
|---|---|
| 同時啟動 | `./scripts/dev.sh` |
| 換 port 啟動 | `API_PORT=8100 WEB_PORT=3200 ./scripts/dev.sh` |
| 只啟動後端 | `cd apps/api && uv run sniffalpha serve` |
| 只啟動前端 | `cd apps/web && npm run dev` |
| 健康檢查 | `curl http://127.0.0.1:8000/api/health` |
| 建立或重設管理員 | `cd apps/api && uv run sniffalpha create-admin --username alice --password '...'` |
| 同步商品清單 | `cd apps/api && uv run sniffalpha sync-instruments` |
| 後端測試 | `cd apps/api && uv run pytest && uv run ruff check` |
| 前端檢查 | `cd apps/web && npm run lint && npm run build` |
