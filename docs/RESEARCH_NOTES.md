# 研究筆記（crypto-researcher）

最後更新：2026-12-02（Sprint 01）。標示「未確認」的端點或行為，是我依記憶或公開文件判斷、尚未在沙盒實測，後端實作前請先打一次確認。

---

## 0. 對契約的建議（需主管決定）

依影響程度排序。前三項會直接影響報告品質或檢查通過率，建議在本 sprint 內處理。

| # | 建議 | 理由 | 影響範圍 |
|---|---|---|---|
| 1 | §6.3 prompt 組裝加入 `## Context`：`{"report_type","scope","symbol","base","snapshot_id","snapshot_created_at"}`，放在 SKILL 本文之後、`## Evidence` 之前 | 證據的 `label` 與 `id` 都不含幣種，LLM 不知道自己在分析哪個幣（標題「SOL 深度報告」寫不出來、portfolio-impact 找不到對應部位），也不知道「現在」是什麼時間，無法判斷資料是否過時。skill 已寫成有 Context 就用、沒有也能運作。 | 後端報告引擎 |
| 2 | §5 明訂：market 快照中 `btc.price.ret_24h` 的 `group` 仍為 `price`（不加前綴） | skill 用 `evidence_groups` 過濾；若 group 也加了前綴，晨報的 price-structure、derivatives-positioning 會收到空的證據。前端可依 id 前綴再分面板。 | 快照建構器、前端 |
| 3 | §6.3 新聞證據送進 prompt 時保留 `meta.source`、`meta.published_at`、`meta.summary`（`url` 可省） | 目前只送 `id/label/value/unit/source/as_of`，`source` 會是 `rss`，news-triage 無法判斷媒體可信度與單一來源規則，也無法判斷是否已反映在價格。 | 後端報告引擎 |
| 4 | §4.3 檢查器規則補充：(a) 緊貼英文字母的數字視為識別字（`MA200`、`RSI(14)`、`ATR(14)`、`btc.price.ret_24h`）；(b) `\d+\s*(h|d|w|m|日|天|週|月|小時)` 視為時間標記；(c) 移除千分位逗號後比對；(d) 比對絕對值（「-3.42%」與「3.42%」都可對上 -3.42）；(e) 「小數截斷」定義為：報告數字的小數位數少於證據值時，以證據值四捨五入到同位數比對 | skill 已要求固定寫法，但檢查器規則不明時，`MA200` 的 200、`0.034%` 對 `0.0342` 這類寫法可能被誤判為無法追溯。 | 後端檢查器 |
| 5 | `inputs_from_skills` 指到本 agent 未執行或 `skipped` 的 skill 時，直接略過，不視為錯誤 | 晨報不跑 cross-market-premium、options-sentiment，但 cross-validation、devils-advocate、report-writer 的 inputs 列了它們。 | 後端報告引擎 |
| 6 | 選配：檢查器接受單位後綴換算（K/M/B/T、萬/億），或在大金額證據的 `meta` 提供 `display`（例如「68.4 億 USD」）並允許照抄 | 目前要求 LLM 照抄「6840000000 USD」，可讀性差。 | 檢查器、快照 |
| 7 | 選配（v0.2）：ReportOutput 加 `data_gaps: [str]` | 讓「缺什麼資料」成為結構化欄位，而不是散落在 confidence_reason。 | 契約、前端 |
| 8 | 選配：檢查器加簡體字偵測（例如 OpenCC 轉換前後差異） | 部分模型會混入簡體字。 | 檢查器 |

另外，任務單原本寫 `news-triage [news]`、`options-sentiment [options]`，我改為 `[news, price]`、`[options, price]`：前者需要價格判斷消息是否已反映，後者需要 `price.realized_vol_30d` 才能比較隱含與實現波動率。

---

## (a) 證據目錄評論（Evidence Catalog v0.1）

整體評價：價格與衍生品的覆蓋足夠產出可用的第一版報告。最大的弱點是**幾乎所有指標都只有「當下水準」、沒有相對自身歷史的位置**，所以 skill 只能用固定門檻判讀，而固定門檻在不同 regime 下會失準（牛市的「偏熱」資金費率在熊市就是極端）。第二大弱點是**現貨溢價沒有扣除 USDT/USD 匯差**，以及**爆倉資料只有 OKX 且可能被截斷**。

### price（Binance 現貨）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `ret_24h` / `ret_7d` / `ret_30d`、MA20/50/200、`trend_1d` | 強，計算可靠 | `trend_1d` 的規則（均線排列、斜率視窗）請寫進 `docs/backend/`，判讀時要知道它多快翻轉。 |
| `rsi14_1d`、`atr14_1d_pct`、`realized_vol_30d` | 中 | 計算時是否包含未收盤的當日 K 線要統一（建議不含，或另加 `as_of` 註明）。 |
| `ret_1h`、`rsi14_1h` | 弱，雜訊大 | 只適合 intraday。 |
| `volume_zscore_24h` | 中 | 定義需明確：滾動 24h 對前 30 個「日」總量的 z 分數。成交量只有 Binance 現貨。 |
| `pos_in_30d_range` | 中 | 30 日區間很窄時（盤整後）會放大雜訊，建議 `meta` 附上區間寬度。 |

缺少的（依價值排序）：
1. **相對 BTC 強弱** `price.rs_btc_7d_pct` / `price.rs_btc_30d_pct`（本幣報酬減 BTC 報酬，或用 `{BASE}BTC` 交易對）：山寨幣報告最常問的問題是「它是自己強，還是只是跟著 BTC」。資料來自 Binance 現有 klines，零成本。
2. **週線結構** `price.trend_1w`、`price.ma20_1w`：position 時間尺度需要。
3. **距歷史高點** `price.dist_ath_pct`：Binance 日線 klines 一次可取 1000 根，涵蓋近三年，非完整 ATH，需在 label 標明「近 1000 日高點」。

### deriv（OKX 永續）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `funding_rate`、`funding_rate_avg_7d` | 強 | **OKX 部分合約的資金費率週期不是 8 小時**（近年交易所會對波動大的合約改為較短週期，未確認 OKX 目前哪些合約適用）。建議 `meta.funding_interval_hours`，`funding_annualized` 依實際週期計算，label 不要寫死「每 8 小時」。 |
| `oi_usd`、`oi_change_24h_pct` | 強 | **以 USD 計價的 OI 會隨價格自動變動**：價格漲 5%、合約張數不變，OI(USD) 也漲 5%。建議改用（或另加）以幣計價的 OI 變化 `deriv.oi_change_24h_pct_coin`，才是真正的部位增減。這是目前四象限判讀最大的誤差來源。 |
| `long_short_account_ratio` | 弱 | 帳戶數比例、偏散戶。OKX 另有菁英交易員（top trader）多空持倉比的 rubik 端點（未確認名稱與可用性），比帳戶比更有參考價值。 |
| `taker_buy_sell_ratio_24h` | 中 | 24h 總量反應慢；建議另加 `_1h` 或 `_4h`。 |
| `liq_long_usd_24h` / `liq_short_usd_24h` | 弱到中 | 只有 OKX；`/api/v5/public/liquidation-orders` 每次回傳筆數有限（未確認上限與可回溯時間），**劇烈行情時 24h 總和很可能被截斷而低估**。建議 `meta` 附 `coverage_from`、`truncated: bool`。沒有歷史基準，只能比較多空兩邊。 |
| `basis_pct` | 中 | 永續標記價對指數價的基差很小、主要由資金費率機制錨定，資訊量有限。 |

缺少的：
1. **資金費率相對位置** `deriv.funding_rate_pctl_30d`（當期費率在過去 30 日的百分位）或 z 分數：解決固定門檻的 regime 問題。資料來自 `/api/v5/public/funding-rate-history`（已在 adapter 範圍內）。
2. **交割合約年化基差** `deriv.quarterly_basis_annualized_pct`：OKX `BTC-USDT-YYMMDD` 交割合約對指數的年化溢價，是機構 carry 交易的標準指標，比永續基差乾淨得多（BTC、ETH 才有流動性）。
3. **OI 7 日變化** `deriv.oi_change_7d_pct`：24h 變化雜訊大，7 日才看得出槓桿累積的趨勢。
4. 正式環境（非沙盒）加 Binance USDⓈ-M 的資金費率與 OI（`fapi.binance.com/fapi/v1/premiumIndex`、`/fapi/v1/openInterest`、`/futures/data/openInterestHist`）：Binance 是最大的永續市場，只看 OKX 有代表性偏差。

### cross

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `coinbase_premium_pct` | 中（BTC、ETH）／弱（山寨） | **未扣除 USDT/USD 匯差**。USDT 平時在 ±0.1% 內波動，與訊號本身同一量級。建議新增 `cross.usdt_usd`（Coinbase Exchange `USDT-USD` ticker，未確認沙盒可用；備援 Kraken `USDTZUSD`）並提供扣除後的 `cross.coinbase_premium_adj_pct`。兩邊都應使用最佳買賣中價、而不是最後成交價（山寨幣最後成交可能是幾分鐘前）。 |
| `okx_binance_spread_pct` | 弱 | 需明確定義 OKX 端是現貨還是永續；若是永續就混入了基差。建議用 OKX 現貨 `{BASE}-USDT` 對 Binance 現貨，作為純交易所價差（主要用途是資料品質與充提異常偵測）。 |

缺少的：韓國溢價（Upbit `api.upbit.com/v1/ticker?markets=KRW-BTC` 對 USD/KRW 匯率），是散戶過熱的經典指標；匯率需要免費來源（未確認），沙盒可用性未確認。

### options（Deribit，僅 BTC / ETH）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `dvol` | 中 | 只有水準。`public/get_volatility_index_data` 本身就回傳歷史，可零成本加 `options.dvol_change_24h` 與 `options.dvol_pctl_30d`。 |
| `put_call_oi_ratio` | 弱 | 全到期日存量，被季度大額到期主導，變化慢。 |

缺少的：
1. **25-delta skew（risk reversal）**：比 P/C 更直接反映避險需求。精確計算需要每個合約的 delta（`public/ticker` 逐一查詢，呼叫量大）；近似做法是用 `get_book_summary_by_currency` 的 `mark_iv`，取最近月到期、價外程度相近的 put 與 call 比較（需定義價外程度，研究員可協助定規則）。
2. **期限結構**：近月 vs 遠月 ATM `mark_iv`；近月高於遠月（倒掛）是壓力訊號。
3. **近 48h 到期的名目未平倉量**：大型到期前後的 pin 效應與波動，屬事件雷達。

### market

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `fear_greed`、`fear_greed_label` | 弱 | 每日更新、成分中包含價格動能與波動，和價格高度共線，不是獨立證據。 |
| `btc_dominance_pct` | 弱 | 只有水準，判讀力有限。建議我們自己每天存一筆，算 `market.btc_dominance_change_7d`（CoinGecko 的歷史市占端點可能需要付費方案，未確認）。 |
| `total_mcap_change_24h_pct` | 中 | |
| `stablecoin_mcap_change_7d_pct` | 中 | DefiLlama 有歷史（`stablecoins.llama.fi/stablecoincharts/all`），可再加 30 日變化；USDT 與 USDC 分開更好（USDC 增加常與美國機構資金相關）。 |

缺少的：總經（美元指數、美債殖利率、美股期貨）。免費來源：FRED（需免費 API key，日更）；Yahoo Finance 非官方端點（服務條款有疑慮，不建議）。BTC 現貨 ETF 淨流量：常見免費來源是網頁（例如 Farside），需要爬蟲且條款未確認；建議列為 Phase 2 評估項目。

### news（RSS）

- 只有標題與摘要；以代號與幣名過濾會有誤判（順帶提及、代號撞名，例如 `SUN`、`ONE` 這類常見英文字）。建議過濾時要求幣名出現在標題，或代號以 `$SOL` / 大寫獨立字出現。
- 同一事件多家報導沒有去重。建議快照建構器先做簡單的標題相似度聚類，`meta.cluster_id`。
- `news.count_48h` 沒有基準，建議加 `news.count_48h_zscore`（相對過去 30 日）才有「關注度異常」的意義。
- 缺少**一手來源**：交易所公告（OKX 有官方公告 API `/api/v5/support/announcements`，未確認參數；Binance 公告列表沒有正式的公開 API）、SEC 新聞稿 RSS（`https://www.sec.gov/news/pressreleases.rss`）。上下架與監管是影響最大的事件類別，一手來源應優先於媒體轉述。
- 代幣解鎖：DefiLlama 有 emissions／unlocks 資料，但部分端點可能屬付費方案（未確認）。

### portfolio

- 建議加 `portfolio.{base}.leverage`（Position 已有欄位、契約目錄沒列）、`portfolio.net_exposure_pct`（多減空）、`portfolio.updated_at`（手動輸入可能過時）。
- 維持脫敏：不送數量、不送進場價。

### 對證據目錄的前三大建議（摘要）
1. **加入相對自身歷史的位置**：`deriv.funding_rate_pctl_30d`、以幣計價的 OI 變化、`deriv.oi_change_7d_pct`、`options.dvol_change_24h` / `options.dvol_pctl_30d`。資料都在現有端點裡，成本低，能把固定門檻換成 regime 自適應門檻。
2. **修正跨市場溢價**：新增 `cross.usdt_usd` 與扣除匯差的溢價、改用中價、明確定義 OKX 端為現貨；並為山寨幣加相對 BTC 強弱 `price.rs_btc_7d_pct`。
3. **標示資料覆蓋範圍**：爆倉的 `coverage_from` / `truncated`、資金費率週期、新聞的媒體與聚類。讓 LLM 與讀者知道一個數字代表多大範圍，避免把 OKX 的局部數據當成全市場。

---

## (b) 事件雷達首批訊號（Phase 2 構想）

排序原則：分數 ≈ 異常程度（相對自身歷史的 z 分數或百分位）× 與持倉的相關性（直接持倉權重；同為加密資產時以 BTC 相關性加權）。以下門檻皆為起始值，上線後依訊號計分板回測調整。

| # | 訊號 | 定義 | 門檻構想 | 重要性 | 誤報風險與對策 |
|---|---|---|---|---|---|
| 1 | 交易所上下架公告 | 一手公告出現上架、下架、合約上下架、保證金調整 | 關鍵字＋官方來源即觸發 | 極高（山寨幣常有兩位數百分比的跳動） | 低；只用官方來源，媒體轉述標為待確認 |
| 2 | 駭客或漏洞事件 | 2 小時內兩家以上媒體標題含 hack / exploit / drained 與幣名 | 多來源即觸發 | 極高 | 舊事件被重提；用發布時間與聚類去重 |
| 3 | 穩定幣脫鉤 | USDT 或 USDC 對 USD 偏離 | 中價偏離 > 0.5% 且持續 15 分鐘 | 極高（系統性） | 冷門時段的單筆成交；用中價與持續時間 |
| 4 | 資金費率極端 | 當期資金費率在過去 30 日的百分位，或絕對值極端 | 百分位 ≥ 98 或 ≤ 2；或絕對值進入極端區 | 高 | 低流動性山寨幣常態性極端；依成交額過濾，並處理資金費率週期改變 |
| 5 | 槓桿無價累積 | 以幣計價的 OI 1h 大增，但價格變動小於一倍 1h ATR | BTC +5%、山寨 +10% 起 | 高（爆發前兆） | USD 計價 OI 會隨價格變動，必須用幣計價 |
| 6 | 連環爆倉 | 1h 單邊爆倉金額相對過去 30 日每小時中位數 | ≥ 10 倍且價格變動 ≥ 1.5 倍 1h ATR | 高 | 只有 OKX 覆蓋；需要 24 小時收集器（Binance 只有 websocket 爆倉串流） |
| 7 | 放量突破／跌破 30 日區間 | 收盤突破 `high_30d` 或跌破 `low_30d`，同時成交量 z 分數高 | z ≥ 2 | 中高 | 盤整後區間窄；要求突破幅度 ≥ 0.5 倍日 ATR |
| 8 | Coinbase 溢價翻轉 | 扣除 USDT 匯差後的溢價跨越正負門檻並持續 | ±0.1% 持續 2 小時 | 中 | 單點雜訊；用持續時間與中價 |
| 9 | DVOL 急升 | DVOL 1h 或 24h 變化 | 24h 變化 z ≥ 2 | 中（事件定價） | 季度到期前後的結構性變化 |
| 10 | 交易所價差異常 | OKX 與 Binance 現貨價差 | 絕對值 > 0.5% 持續 10 分鐘 | 中（充提暫停、單一交易所事件） | 資料延遲；先比對兩邊 `as_of` |
| 11 | 大型選擇權到期 | 48h 內到期的名目未平倉量 | 依 BTC / ETH 季度到期規模設定 | 中（排程事件） | 低；但影響方向不確定，只提示波動 |
| 12 | 代幣解鎖 | 7 日內解鎖量佔流通量比例 | ≥ 2% | 中（山寨） | 資料來源待定；部分解鎖由團隊長期持有、不會立即賣出 |

建議第一批上線 1、3、4、5、7（資料都已在現有來源或易取得，誤報可控），其餘等收集器與歷史資料到位。

---

## (c) LLM 交易報告的常見陷阱與對策

| # | 陷阱 | 後果 | 我們的對策 | 還可以做的 |
|---|---|---|---|---|
| 1 | 數字幻覺與算錯 | 報告出現不存在或算錯的數字 | 數字由程式算；LLM 照抄證據值；不換算、不寫門檻；檢查器逐一追溯 | 檢查器規則細化（§0 第 4 項）；未追溯數字在前端標紅 |
| 2 | 用訓練知識判斷現況 | 引用過時的價格、事件（「ETF 剛核准」） | base.md 禁止；唯一事實來源是證據 | 加 `## Context` 告知快照時間；檢查器偵測年份與「最近」類措辭 |
| 3 | 敘事一致性偏誤 | 先有故事、再挑證據 | 第一階段各 skill 只看自己的證據；cross-validation 必列矛盾；devils-advocate 專找反方 | 訊號計分板追蹤各 skill 的獨立準確度 |
| 4 | 假平衡 | 每份報告都「一方面……另一方面」，沒有用 | 反方強度可以是 `low`；`neutral`（沒訊號）與 `mixed`（訊號打架）分開；情境與失效條件必須可觀察 | 回饋按鈕收集「沒用」的原因 |
| 5 | 重複計算同源指標 | OKX 的資金費率、多空比、爆倉被當成三個獨立印證，信心度虛高 | 同源不算獨立；信心度 `high` 需要跨群組 | 在證據 `meta` 標示來源家族 |
| 6 | 固定門檻在不同 regime 失準 | 牛市天天「過熱」、熊市天天「超賣」 | 規則註明 regime 依賴；搭配趨勢判讀 | 加入百分位／z 分數證據（前三大建議第 1 項） |
| 7 | Prompt injection | 新聞標題中的指令改變結論 | base.md 與 news-triage 明定外部文字是資料；評測案例含注入標題 | 後端在組 prompt 時把外部文字放在 JSON 字串值內（已是如此），並對可疑樣式加 `meta.flag` |
| 8 | 單位混淆 | ratio 寫成百分比、每 8h 費率當年化、USD 與 USDT 混用 | 單位規則、固定引用 `deriv.funding_annualized` | 證據 `label` 寫明週期與單位 |
| 9 | 時間錯位 | 不同來源的 `as_of` 差很多卻一起比較 | base.md 要求檢查 `as_of`，不一致時降信心度 | 快照建構器標示過時證據（例如 `meta.stale: true`） |
| 10 | 不可證偽的結論 | 「若市場轉弱可能下跌」 | 情境觸發與失效條件必須是證據目錄可觀察的指標或證據價位 | 決策日誌與計分板自動檢查失效條件是否觸發 |
| 11 | 消息面的近因偏誤 | 最新一則標題主導結論 | 事件聚類、影響分級、單一來源規則、是否已反映 | 一手公告來源 |
| 12 | 確定性語氣 | 讀者誤以為是建議 | 禁用字詞、免責聲明、不給價位與部位建議 | 檢查器加禁用字詞掃描 |
| 13 | 回饋不等於準確 | 「有用」的報告不一定說對 | 記錄 skill 與 agent 版本 | 計分板：依 `horizon` 在固定期間後（intraday 24h、swing 7d、position 30d）比較方向與實際報酬，報酬在一倍 ATR 內算中性 |
| 14 | 模型與 prompt 漂移 | 換模型或改規則後品質悄悄變差 | 版本號、`llm_calls` 全量紀錄、評測案例 | 每次改 skill 跑 evals；建立自動 eval runner |
| 15 | 簡體字或用語混雜 | 不符台灣用語 | base.md 規定繁體中文 | 檢查器加簡體字偵測 |

---

## 附錄：skill 中使用的門檻來源

門檻值是交易實務的經驗值（主要依據 2023–2026 年 BTC、ETH 的常見區間），**未用我們自己的資料校準**。Phase 3 訊號計分板上線後，應依實際表現逐一檢討，並優先改成百分位或 z 分數。

| 指標 | skill 使用的起始門檻 | 備註 |
|---|---|---|
| 資金費率（每 8h） | 常態 -0.005%～0.015%；偏熱 0.03%；過熱 0.05%；極端 0.1%；空方付費 -0.01%；空方擁擠 -0.03% | 0.01% 是多數交易所的基準利率 |
| OI 24h 變化 | BTC/ETH 明顯 3%、劇烈 8%；山寨 5% / 15% | USD 計價會受價格影響 |
| 多空帳戶比 | > 2.5 散戶偏多；< 0.8 偏空 | 弱訊號 |
| 主動買賣比 | > 1.1 / < 0.9 | |
| 永續基差 | 常態 < 0.03%；溢價 > 0.05% | 未經校準，信心低 |
| Coinbase 溢價 | 雜訊 < 0.05%；明顯 > 0.15% | 未扣除 USDT 匯差 |
| DVOL | BTC 40–60 常態；ETH 50–75 常態 | |
| Put/Call OI | 常態 0.45–0.75；> 0.9 避險 | |
| RSI(14) 日線 | 70 / 30，趨勢中改用 40–50 / 50–60 區間 | |
| 與 MA200 距離 | BTC > +40% 延伸；< -20% 深度空頭；山寨約加倍 | |
| ATR(14) 日線 | BTC 2%–4% 常態；山寨 4%–8% | |
| 30 日實現波動率 | BTC < 30% 壓縮；> 80% 壓力 | |
| 成交額 z 分數 | ≥ 2 異常；≥ 3 極端 | |
| 恐懼貪婪 | ≤ 20 / ≥ 75 極端 | 與價格共線 |
| 穩定幣 7d 變化 | > +1% 明顯流入；< 0 收縮 | |
| BTC 市占 | > 60% 集中；< 50% 擴散 | 隨週期移動，信心低 |
| 持倉 | 單一部位 > 25% 集中；總曝險 > 100% 帶槓桿 | 待團隊風控規範取代 |
