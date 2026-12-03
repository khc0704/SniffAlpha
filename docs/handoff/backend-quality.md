# 交接檔：backend-quality（後端 C）

最後更新：2026-12-03 00:24 UTC

## 目前任務：Sprint 01.13（截止 00:40 UTC）：決策紀錄加報告結果
- 契約：CONTRACTS v0.13 §3.10。擁有：`services/decisions.py`、`routers/decisions.py`、`tests/test_decisions.py`、`docs/backend/decisions.md`。不改 `scoreboard.py`（屬於 backend-llm）。
- 已完成（00:24）：
  - `GET /api/decisions` 加上 `report_id` 篩選（`Query(ge=1)`），可以和 symbol、status、mine、limit 同時使用，條件之間是 AND。
  - `Decision` 回應加上 `report_outcome`。
    - 計算用 backend-llm 定案的純函式 `scoreboard.outcome_of(report, price_now, now)`，沒有用 async 的 `report_outcome(db, report)`。`decisions.present` 把「決策的 symbol」和「未定格 coin_deep_dive 報告的 symbol」合成一次批次 ticker，所以列表仍只打一次價格請求，同一份報告也只算一次（以 report_id 去重）。
    - 報告不存在或不是 coin_deep_dive 時回 null，且不會呼叫該函式；該函式丟例外時記 log 並回 null。
    - 回傳只保留 5 個契約欄位。
  - POST 沿用建立時抓到的價格（`known`），不重抓。`with_prices` 改名為 `present(decisions, fetch=None, known=None, now=None)`；`decision_out` 多一個 `report_outcome` 參數。
  - 查詢加上 `selectinload(Decision.report).selectinload(Report.snapshot)`。
  - 測試：`tests/test_decisions.py` 共 31 個，新增 5 個。
    - `test_report_outcome_on_every_endpoint`、`test_list_computes_each_report_once_in_one_price_call`、`test_report_outcome_failure_is_null`、`test_report_id_filter_combines_with_others`：用 monkeypatch 替換 `scoreboard.outcome_of`。
    - `test_report_outcome_uses_scoreboard_calculation`：用真的 `outcome_of`，涵蓋已定格與未定格。
  - 全套 `uv run pytest` 315 passed、`uv run ruff check` 通過（00:23）。
  - 冒煙測試（00:23）：把 `data/sniffalpha.db` 複製到 scratchpad，在 8012 啟動 API，使用真實 Binance 價格。
    - 連結報告 #42（BTC 深度報告，bearish、swing）的 BTC 決策和 ETH 決策，`report_outcome` 都是 `{bearish, hit false, ret 0.28, frozen false, matured false}`。
    - 連結晨報 #3、以及沒有連結報告的決策，`report_outcome` 都是 null。
    - `report_id=42&symbol=eth` 只回 ETH 那一筆；`report_id=0` 回 422。
    - 測完已關掉 8012。
  - `docs/backend/decisions.md`：新增 §3.1，更新 §5 和 §7。
- 狀態：已交件。

---
# 先前任務：Sprint 01.12 報告層級 eval 與 RUNBOOK（已交件、已提交 f244350）
- 任務：
  1. 研究員約 00:30 會在 `llm/agents/daily-brief/evals/`、`llm/agents/coin-deep-dive/evals/` 放入報告層級的 eval，完成後會傳訊息通知。收到後用 mock 跑。
     - runner 解析不了或對應錯了：修 runner 並補測試。
     - mock 的輸出和 expected 不符：只列出來，不改 mock，也不改案例。
  2. 在 `docs/RUNBOOK.md` 的驗收步驟加上 Eval 一節。我只擁有這一節。
  3. 00:30 前案例還沒到：只做第 2 項，並在回報中說明。
- 已完成（00:13）：
  - `docs/RUNBOOK.md` 新增 §6.2「LLM eval（prompt 與 skill 回歸檢查）」，內容是指令、怎麼看輸出、結束碼表。§9 指令速查不歸我，沒有動。
  - 對照 `services/reports.py`，修正一處：agent 案例裡某個 skill 出錯或找不到時，原本整個案例中斷；現在和報告流程一樣繼續跑 writer。出錯記成失敗項目 `skill.<名稱>`，找不到記成略過項目。新增測試 `test_agent_case_continues_after_skill_error`，`test_eval_runner.py` 11 個全過。
  - 事先演練：用 scratchpad 複製的真實 `llm/`，以 BTC 深度報告與晨報 fixture 的證據各做一個 agent 案例，mock 跑 coin-deep-dive 和 daily-brief 的全流程都 PASS，代表 agent 路徑可以用。
  - mock 跑現有 3 份 skill 案例：PASS 3（backend-llm 已修好 mock）。
- 已完成（00:16）：
  - 研究員的案例 00:13 到齊：`llm/agents/coin-deep-dive/evals/case-1.json`（SOL，空方擁擠，預期 neutral）、`llm/agents/daily-brief/evals/case-1.json`（極度恐懼加穩定幣收縮，預期 bearish）。
  - runner 解析這兩份沒有問題，欄位對應也正確，只補了一處：案例頂層新加的 `agent_version` 現在會比對，版本不符時列為略過項目、照樣執行，和 `skill_version` 一樣。測試寫在 `test_agent_case_runs_full_pipeline`。
  - 新增 `test_report_text_covers_nested_fields_but_not_disclaimer`：確認報告的「全部文字」包含 sections、scenarios、portfolio_impact 等巢狀字串，不含 disclaimer、evidence_ids 和列舉欄位，以免 PASS 只是因為根本沒檢查到。
  - mock 跑完整套件（00:15）：PASS 5、FAIL 0、SKIP 0，結束碼 0。
    - coin-deep-dive：direction=neutral、confidence=low，通過 7 項。
    - daily-brief：direction=bearish、confidence=medium，通過 5 項。
  - `test_eval_runner.py` 12 個全過；全套 `uv run pytest` 298 passed；`uv run ruff check` 通過。
- 狀態：已交件。

---
# 先前任務：Sprint 01.11 #9 eval runner（已交件、已提交 c96566d）
- 擁有：`apps/api/src/sniffalpha/llm/eval_runner.py`、`apps/api/tests/test_eval_runner.py`、`docs/backend/eval-runner.md`。
- 已完成（00:05）：
  - 執行方式：`cd apps/api && SNIFFALPHA_LLM_DIR=../../llm uv run python -m sniffalpha.llm.eval_runner [--provider mock] [--only <skill>] [-v] [--llm-dir DIR]`。結束碼 0＝沒有 FAIL，1＝有 FAIL，2＝找不到案例或建不起 provider。
  - 案例來源：`llm/skills/*/evals/*.json` 與 `llm/agents/*/evals/*.json`（目前沒有 agent 案例）。`_Session.request` 照 `services/reports.py` 的 `_Runner.request` 組 prompt；agent 案例跑完整 stages 和 writer。
  - `expected` 依研究員 schema v1（研究員 00:00 的訊息加上之後的更正，內容已寫進 `docs/backend/eval-runner.md` §4）：
    - 程式判定：`stance_acceptable`、`confidence_acceptable`、`must_cite`、`must_not_cite`、`must_not_cite_as_support`（只檢查帶 matrix 規格案例中 agrees==true 的列）、`must_not_contain`、`must_not_match`、`notes_must_start_with`、`notes_must_contain_any`、`risks_min_items`、`matrix_must_be_empty`、`matrix.*`。
    - 只顯示：`stance`。評審欄位：`must_mention`、`must_not`。未知欄位一律列為略過。
    - `prompt_requirements` 不符時，整個案例標 SKIP。
  - §4.3 檢查器一起跑：untraced 或 unknown id 判 FAIL；warnings 只列成 `validation.warnings` 略過項目。
  - `tests/test_eval_runner.py` 10 個全過，涵蓋 pass、fail（每種欄位的失敗原因）、未知欄位、不存在的 skill/agent、`--only`、agent 全流程、matrix 規則（用 StubProvider）、stance 只顯示、prompt 欄位不足時 SKIP、檢查器與文字失敗、真實供應商沒有 key 回 2。
  - 全套 `uv run pytest` 289 passed，`uv run ruff check` 通過（00:04）。
  - 真實 mock 套件（00:03）：PASS 2、FAIL 1。
    - FAIL 的是 `cross-validation/case-1`：mock 給 stance=bullish，案例要 mixed；沒引用 `price.volume_zscore_24h`，matrix 也沒有這一列。屬於 mock 規則和 SKILL 不一致，mock 歸 backend-llm，所以沒改。
    - `derivatives-positioning/case-1`、`case-2` 都 PASS。
- 狀態：已交件。
- 踩過的坑：mock 的 `_cross_validation` 要有 3 個以上有效的 phase-1 上游，否則回 insufficient_data 和空 matrix。所以 matrix 規則的測試改用 StubProvider，不依賴 mock 的規則。

## 給其他成員的請求（Sprint 01.11，已解決：backend-llm 修好 mock，3/3 PASS）
- backend-llm：mock 跑 `llm/skills/cross-validation/evals/case-1.json` 時，stance 是 bullish（案例要 mixed），而且 matrix 沒有 `price.volume_zscore_24h` 列（案例要求 direction neutral/bearish、agrees null/false），也沒引用它。
  - 研究員 00:10 確認預期答案正確，eval 不改，問題在 mock。依據是 cross-validation SKILL 1.1.1「stance 與 confidence」：只要出現必查組合表前五種核心矛盾之一，stance 就必須是 mixed。這個案例符合「槓桿驅動 vs 現貨驅動」：價格上漲且 OI 24h／7d 都上升、資金費率百分位與絕對水準都偏熱、扣匯差 Coinbase 溢價為負、`price.volume_zscore_24h` 沒有放大。
  - mock 要做的兩件事：
    1. 偵測到這個組合時，stance 改成 mixed，notes 仍以「主要假說：bullish」開頭。
    2. matrix 加一列成交量，引用 `price.volume_zscore_24h`，direction 填 neutral 或 bearish，agrees 填 null 或 false。

---
# 先前任務：Sprint 01.10 #10 檢查器 `wording` 警告（已交件、已提交）
- 契約：CONTRACTS v0.10 §3.8（`kind` 加 `wording`）、§4.3。擁有：`llm/validator.py`、`tests/test_validator*.py`、`docs/backend/validator.md`。
- 已完成（23:48）：
  - `validator.py`：`_SIMPLIFIED_ONLY`（340 個只屬於簡體的字，含契約列的 15 個範例）、`_CERTAINTY_WORD`（契約 8 個禁用詞）、`_CERTAINTY_EXEMPT`（先遮掉 `保證金`、`無風險利率`，以及緊接在 不／未／非／無法／不能／沒有 之後的禁用詞）。`_wording_hits` 依位置排序，`validate_report` 對每個文字欄位呼叫，沿用既有 `warn()` 去重，所以同一 token 只警告一次；不影響 `passed`。
  - 選字驗證：整個 repo 的繁體語料（docs、llm、apps/web/src、apps/api/src、tests）逐字比對，除了 CONTRACTS 列出的範例外 0 命中。刻意排除的繁簡共用字與異體字碼位列在 `docs/backend/validator.md` §5.3。
  - 新 fixture：`apps/api/tests/fixtures/validator/mock_coin_deep_dive_btc.json`（報告 #39）、`mock_daily_brief.json`（#37），取自 127.0.0.1:8000 的真實 mock 報告（output＋evidence）。
  - `tests/test_validator.py` 63 個全過（新增：mock 報告 0 警告、簡體字逐字警告且去重、契約範例字、繁體與豁免寫法不誤報、禁用詞、跨欄位去重）。
  - mock 相容性：eval case 3 份＋真實快照 BTC/ETH/SOL/晨報全部 passed、0 警告；8000 上報告 #32–#39 也是 0 警告。
  - 全套 `uv run pytest` 265 passed、`uv run ruff check` 通過（23:48）。
- 狀態：已交件。

---
# 先前任務：Sprint 01.7 決策紀錄 v0 後端（已交件）
- 契約：CONTRACTS v0.5 §3.10 `/api/decisions`；任務單：`docs/sprints/sprint-01.md` 末段「Sprint 01.7」。
- 本 sprint 擁有：`models.py`（只在檔尾加 `Decision`）、`migrations/versions/1f8ab3823784_decision_log.py`、`services/decisions.py`、`routers/decisions.py`、`tests/test_decisions.py`、`docs/backend/decisions.md`。`main.py` 已由 backend-core 以 try-import 註冊 `routers/decisions.py`（檔案存在就自動掛上）。
- 已完成（23:02）：
  - `Decision` 模型（`review_at` 存 `String(10)` 的 `YYYY-MM-DD`，不必改 models.py 的 import）；migration `1f8ab3823784`（down_revision `bc3cf3615401`），`compare_metadata` 無差異、downgrade/upgrade 可來回。
  - service／router：GET 列表（symbol/status/mine/limit，新到舊）、POST 201、GET 單筆、PATCH（`extra="forbid"`，只收 status/outcome_note/review_at/invalidation）。價格用 `services/scoreboard.py` 的 `current_prices`、`return_pct`（唯讀 import）；列表一次批次 ticker；抓價失敗 → null，不阻擋建立。
  - `tests/test_decisions.py` 26 個全過（權限、unknown_symbol/unknown_report、輸入驗證、抓價失敗、PATCH 權限與欄位限制、列表批次價格與篩選、migration 空庫與既有庫）。
  - `docs/backend/decisions.md`：資料表、價格流程、權限與驗證、列表查詢、migration、已知限制。
  - 全套 `uv run pytest` 205 passed、`uv run ruff check` 通過（23:03）。
  - 冒煙測試（23:02）：把 `data/sniffalpha.db` 複製到 scratchpad，downgrade 到 `bc3cf3615401` 再 `upgrade head`（27 份報告、3 個使用者保留），在 8011 埠啟動 API，用真實 Binance 價格建立 BTC（連結報告 #18）與 ETH 決策、列表、PATCH、unknown_symbol／unknown_report、PATCH thesis 被拒，全部符合契約；測完已關閉 8011 伺服器。
- 狀態：已交件（23:04）。

## 給其他成員的請求（Sprint 01.7）
- backend-core：127.0.0.1:8000 的背景伺服器是在 `routers/decisions.py` 建立前啟動的，`GET /api/decisions` 目前回 404；重啟後才會掛上。它的資料庫（`data/sniffalpha.db`）已在 `1f8ab3823784`。

## 決策與解讀（Sprint 01.7）
- `review_at` 存 `String(10)`（契約寫存 `YYYY-MM-DD`，也避免改 models.py 的 import）。
- `invalidation`、`outcome_note` 契約沒寫長度，設上限 2000 字（與 thesis 相同）。
- 建立者與 admin 都可把 `status` 改成任一值（含 `invalidated`）。
- `symbol` 不存在於商品表一律 422 `unknown_symbol`，不沿用 `resolve_symbol`（它回 404，且表空時放行）。

---
# 先前任務（validator，已交件、已提交）

## 範圍
- 擁有：`apps/api/src/sniffalpha/llm/validator.py`、`apps/api/tests/test_validator.py`、`docs/backend/validator.md`。
- 任務：依 CONTRACTS §4.3（v0.2 規則；v0.3 裁定 `news_number` 算入 `numbers_traced` 但一定帶警告）審查並強化 backend-core 22:42 交接的 validator，補 warnings 測試，保證 mock 報告 `passed=True` 且 0 警告。

## 已完成
- 接手基礎：backend-core 22:42 版（已移除截斷、已有 warnings 雛形）。保留其結構（`find_numbers`、`NumberToken`、`_text_fields`、`validate_report`），在上面強化：
  1. 子句分隔加入換行（`\n`、`\r`）：`body_md` 是條列，舊版會把上一行的「下跌」帶到下一行的數字。
  2. 方向詞取最靠近數字的一個（舊版只要視窗內出現就算，「反彈後再度下跌 3.12%」會誤報）。
  3. 中性複合詞 `漲跌 升跌 增減 看漲 看跌` 先遮掉（舊版「漲跌幅 5.4%」誤報）。
  4. 方向詞與數字之間有價位標記（至 到 破 穿 於 在 回 向 往 站 守）或其他數字時不判方向（舊版「跌破 MA200（94,500）」「回落至 57.3%」「下跌 3.12% 至 94,500」誤報）。
  5. 方向詞只比對 `%`、`z` 單位的候選值；價格、金額、指數、比率永遠為正，不據此判方向。
  6. 數字自帶正負號時只看正負號；區間連字號（`3%-5.4%`）不當負號（舊版誤報「帶負號」）。
  7. 四捨五入改在數字自己的單位（億/萬/K/M/B/bp）以 Decimal ROUND_HALF_UP 做（舊版 `1.2B` 對 1.234e9、`12 億` 對 12.34 億 會被判 untraced）。
  8. 候選值保留來源 `Candidate(value, evidence_id, unit, label)`；警告訊息帶證據編號或新聞 label（最多兩個，超過加「等」）；相同警告去重。
  9. 收緊抽數字：`2,050`（有千分位）不再當年份；`100 million` 的 m 不再當分鐘；有小數的倍數（`2.3 倍`）要追溯；日期 regex 的 `\b` 改 `(?<!\d)`（中文字後面的日期也能辨認）；支援全形 `％`、`－`、`＋`。
  10. 恢復 HEAD 版公開函式 `evidence_numbers(evidence) -> list[float]`（舊版被移除；目前沒有其他模組使用，保留相容）。
- `tests/test_validator.py`：52 個測試（三個漏洞、正確寫法不誤報 17 例、子句邊界 7 例、方向警告 7 例、news_number、去重、相容函式）。
- `docs/backend/validator.md`：概念、抽數字規則、比對規則、警告規則、已知限制。
- mock 相容性（22:49）：scratchpad 腳本用 `llm/skills/*/evals/case-*.json` 與真實 API 快照（BTC/ETH/SOL 深度、晨報）跑 MockProvider → 全部 `passed=True`、0 警告。另把 127.0.0.1:8000 上 #2–#18 份報告的 output＋evidence 重跑：全部 passed；#14–#18（目前 mock）0 警告；#2–#13 是舊版 mock（會引用帶數字的新聞標題），出現 `news_number`，屬正確警告。
- 全套 `uv run pytest`：160 passed（22:53）；`ruff check` 通過。
- 交件前最後一次 mock 相容性檢查（22:53，mock.py 最後修改 22:44）：eval case 66/66、70/70；真實快照 BTC 65/65、ETH 67/67、SOL 57/57、晨報 93/93，全部 passed、0 警告。

## 進行中
- 無（已交件）。

## 下一步（給接手者）
- 127.0.0.1:8000 的背景伺服器是舊程式碼；重啟後新 validator 才會生效。
- 若要進一步降低方向誤報：`%` 單位的水準值（市占率、實現波動率、權重）可考慮在證據 meta 標記 `signed: false`，需先改契約。

## 給其他成員的請求
- backend-core：`tests/test_reports.py` 的兩個 mock 端到端測試建議加 `assert report["validation"]["warnings"] == []`，讓 mock 寫法退化（例如又引用帶數字的新聞標題、或寫出「上漲 -x%」）時 CI 會擋下。

## 重要決策
- 方向檢查在契約字面規則上加了三個降誤報的限制（最近方向詞、價位標記、只比 `%`/`z`），理由寫在 `docs/backend/validator.md` §5.1。
- `news_number` 算入 `numbers_traced`（契約 v0.3 裁定）。
- 計數標記（根、筆、則、倍…）只對整數略過；契約只列時間標記，但整數計數（`300 根 K 線`）不是證據值，沿用 backend-core 的做法。

## 踩過的坑
- Python `round()` 是對二進位值做 half-even，`Decimal(repr(x))` + `ROUND_HALF_UP` 才是交易員預期的四捨五入。
- ratio ×100 用 float 會得到 `96.19999…`，改用 Decimal 相乘。

## 如何執行與測試
```bash
cd apps/api
uv run pytest tests/test_validator.py
uv run ruff check src/sniffalpha/llm/validator.py tests/test_validator.py
uv run pytest tests/test_reports.py   # mock 端到端，validation.passed 必須為 true
# mock 相容性（eval case；加 --live 會打真實 API 建 BTC/ETH/SOL/晨報快照）
uv run python /tmp/claude-0/-home-user-SniffAlpha/d7117ae4-2aca-550a-b156-afcef3c348e5/scratchpad/mock_compat.py --live
```
scratchpad 可能被清掉；腳本做的事：用真實 `llm/` 的 agent 定義，依 stage 逐一以 `MockProvider.generate` 跑 skill（`filter_evidence`＋`build_user_prompt`，context 同 `services/reports.py::_Runner.request`），最後跑 report-writer，再 `validate_report(output, evidence)`，要求 `passed=True` 且 `warnings == []`。
