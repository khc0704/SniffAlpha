# 研究筆記（crypto-researcher）

最後更新：2026-12-03 00:21 UTC（Sprint 01.13）。標示「未確認」的端點或行為，是我依記憶或公開文件判斷、尚未在沙盒實測，後端實作前請先打一次確認。標示「已採納」的項目已進入 CONTRACTS（v0.2–v0.9）。

---

## 0. 對契約的建議與採納狀態

最後核對：2026-12-02 23:34 UTC，對照 CONTRACTS v0.9 與後端程式。雷達 v0 的審閱與待決事項見「雷達 v0 審閱」。

### 已採納
| 建議 | 採納於 | skill 端的對應 |
|---|---|---|
| prompt 加 `## Task Context`（report_type、scope、symbol、snapshot_created_at） | 契約 v0.2 §6.3 | 全部 skill 以 `## Task Context` 為準 |
| market 快照前綴證據的 `group` 不加前綴 | 契約 v0.2 §5 | 晨報 skill 直接用 `evidence_groups` 過濾 |
| 新聞 label 帶媒體名（「新聞 1（CoinDesk）」） | 契約 v0.2 §5 | news-triage 依媒體分級 |
| 資金費率依實際週期標示、`meta.interval_hours`；年化依實際週期計算 | 契約 v0.2 §5 | derivatives-positioning 週期不同時改看年化 |
| OI 24h 變化以幣計 | 契約 v0.2 §5 | derivatives-positioning 1.1.0 明定不用 `oi_usd` 判斷部位增減 |
| 檢查器：取消小數截斷比對、比對絕對值並加方向警告、新聞標題數字另列 `news_number` 警告 | 契約 v0.2 / v0.3 §4.3 | base.md 仍要求不抄標題數字、不寫門檻 |
| mock 區塊名稱「選擇權」與免責聲明原文與 report-writer 一致 | 後端 mock | — |
| 證據目錄前三大建議第 1 項：`deriv.funding_rate_pctl_30d`、`deriv.oi_change_7d_pct`、`options.dvol_change_24h`、`options.dvol_pctl_30d` | 契約 v0.3 §5 | derivatives-positioning 1.1.0、options-sentiment 1.1.0 |
| 第 2 項：`cross.usdt_usd`、`cross.coinbase_premium_adj_pct`、OKX 端定義為現貨、`price.rs_btc_7d_pct` | 契約 v0.3 §5 | cross-market-premium 1.1.0、price-structure 1.1.0 |
| 日線指標只用已收盤日 K | 契約 v0.3 §5 | price-structure 1.1.0 新增「資料時間」段落 |
| 爆倉證據加 `meta.records`、`meta.coverage_from`、`meta.truncated` | 契約 v0.6 §5 | derivatives-positioning 1.2.0：截斷時爆倉降級 |
| 資金費率百分位加 `meta.samples`、`meta.ties`、`meta.coverage_days` | 契約 v0.6 §5 | derivatives-positioning 1.2.0：依同值比例判斷百分位可信度 |
| 晨報 market 快照加入 BTC、ETH 的 cross 與 options 證據 | 契約 v0.6 §5 | daily-brief 1.1.0 加跑 cross-market-premium、options-sentiment（兩者 1.2.0 新增晨報段落） |
| prompt 的 Evidence 加入 `meta`（news 去掉 `url`） | 契約 v0.7 §6.3 | derivatives-positioning 1.2.0 的百分位可信度與爆倉截斷規則生效 |
| 雷達 v0 審閱中只用現有證據的門檻與文字建議（funding 絕對值確認、年化分支小幣 100、OI 0.5 倍日 ATR 與小幣成交額過濾、range_break 0.25 倍 ATR 與「盤中」、DVOL 24h 變化 BTC ≥ 3 / ETH ≥ 4、溢價與價差小幣門檻、hack 關鍵字字界） | 契約 v0.9 §3.11 | 雷達不經 LLM；本表僅記錄 |
| `stablecoin_depeg` severity 依方向分（折價 high、溢價 medium） | 契約 v0.9 §3.11 | — |
| `hack_news` high 需兩家媒體且都在 24 小時內；BTC、ETH 最多 medium | 契約 v0.9 §3.11 | — |

### 尚未採納（待主管決定）
| # | 建議 | 理由 |
|---|---|---|
| 1 | ReportOutput 加 `data_gaps: [str]`（v0.4 之後的版本） | 讓「缺什麼資料」成為結構化欄位。 |
| 2 | 檢查器加簡體字偵測與禁用字詞（保證、必漲、必跌）掃描 | 部分模型會混入簡體字或確定性語氣。 |
| 3 | 證據目錄其餘建議（交割合約年化基差、25-delta skew、期限結構、韓國溢價、一手公告來源等），見下方 (a) | 價值高但需要新的端點或收集器。 |
| 4 | 雷達新增市場層級 `exchange_hack`（`symbol = null`） | 依 #22 的受害者歸屬規則，交易所被駭不算任何幣的事件，但它有系統性影響；見「hack_news：新事件與後續報導」。 |


---

## (a) 證據目錄評論（Evidence Catalog v0.1）

整體評價：價格與衍生品的覆蓋足夠產出可用的第一版報告。最大的弱點是**幾乎所有指標都只有「當下水準」、沒有相對自身歷史的位置**，所以 skill 只能用固定門檻判讀，而固定門檻在不同 regime 下會失準（牛市的「偏熱」資金費率在熊市就是極端）。第二大弱點是**現貨溢價沒有扣除 USDT/USD 匯差**，以及**爆倉資料只有 OKX 且可能被截斷**。（v0.3 已補上資金費率百分位、OI 7 日、DVOL 變化與百分位、扣匯差溢價，見 §0。）

### price（Binance 現貨）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `ret_24h` / `ret_7d` / `ret_30d`、MA20/50/200、`trend_1d` | 強，計算可靠 | `trend_1d` 的規則（均線排列、斜率視窗）請寫進 `docs/backend/`，判讀時要知道它多快翻轉。 |
| `rsi14_1d`、`atr14_1d_pct`、`realized_vol_30d` | 中 | 計算時是否包含未收盤的當日 K 線要統一（建議不含，或另加 `as_of` 註明）。 |
| `ret_1h`、`rsi14_1h` | 弱，雜訊大 | 只適合 intraday。 |
| `volume_zscore_24h` | 中 | 定義需明確：滾動 24h 對前 30 個「日」總量的 z 分數。成交量只有 Binance 現貨。 |
| `pos_in_30d_range` | 中 | 30 日區間很窄時（盤整後）會放大雜訊，建議 `meta` 附上區間寬度。 |

缺少的（依價值排序）：
1. **相對 BTC 強弱** `price.rs_btc_7d_pct` / `price.rs_btc_30d_pct`（本幣報酬減 BTC 報酬，或用 `{BASE}BTC` 交易對）：山寨幣報告最常問的問題是「它是自己強，還是只是跟著 BTC」。資料來自 Binance 現有 klines，零成本。 **已採納 7 日版本（v0.3 `price.rs_btc_7d_pct`）**；30 日版本未採納。
2. **週線結構** `price.trend_1w`、`price.ma20_1w`：position 時間尺度需要。
3. **距歷史高點** `price.dist_ath_pct`：Binance 日線 klines 一次可取 1000 根，涵蓋近三年，非完整 ATH，需在 label 標明「近 1000 日高點」。

### deriv（OKX 永續）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `funding_rate`、`funding_rate_avg_7d` | 強 | OKX 部分合約的資金費率週期不是 8 小時。後端已依實際週期產生 label、`meta.interval_hours`，`funding_annualized` 也依實際週期計算（已讀程式確認）；建議契約 §5 把「每 8 小時」改為「每期」。skill 的門檻以 8 小時為準，週期不同時改看年化值。 |
| `oi_usd`、`oi_change_24h_pct` | 強 | 以 USD 計價的 OI 會隨價格自動變動。後端已把 `oi_change_24h_pct` 改為以幣計價（label 註明「以幣計」），這是正確做法，建議契約 §5 的說明同步改寫；`oi_usd` 只當規模背景。 |
| `long_short_account_ratio` | 弱 | 帳戶數比例、偏散戶。OKX 另有菁英交易員（top trader）多空持倉比的 rubik 端點（未確認名稱與可用性），比帳戶比更有參考價值。 |
| `taker_buy_sell_ratio_24h` | 中 | 24h 總量反應慢；建議另加 `_1h` 或 `_4h`。 |
| `liq_long_usd_24h` / `liq_short_usd_24h` | 弱到中 | 只有 OKX；`/api/v5/public/liquidation-orders` 每次回傳筆數有限（未確認上限與可回溯時間），**劇烈行情時 24h 總和很可能被截斷而低估**。建議 `meta` 附 `coverage_from`、`truncated: bool`。沒有歷史基準，只能比較多空兩邊。 | **已採納：v0.6 新增 `meta.records`、`meta.coverage_from`、`meta.truncated`。**
| `basis_pct` | 中 | 永續標記價對指數價的基差很小、主要由資金費率機制錨定，資訊量有限。 |

缺少的：
1. **資金費率相對位置** `deriv.funding_rate_pctl_30d`（當期費率在過去 30 日的百分位）或 z 分數：解決固定門檻的 regime 問題。資料來自 `/api/v5/public/funding-rate-history`（已在 adapter 範圍內）。 **已採納（v0.3）**。
2. **交割合約年化基差** `deriv.quarterly_basis_annualized_pct`：OKX `BTC-USDT-YYMMDD` 交割合約對指數的年化溢價，是機構 carry 交易的標準指標，比永續基差乾淨得多（BTC、ETH 才有流動性）。
3. **OI 7 日變化** `deriv.oi_change_7d_pct`：24h 變化雜訊大，7 日才看得出槓桿累積的趨勢。 **已採納（v0.3）**。
4. 正式環境（非沙盒）加 Binance USDⓈ-M 的資金費率與 OI（`fapi.binance.com/fapi/v1/premiumIndex`、`/fapi/v1/openInterest`、`/futures/data/openInterestHist`）：Binance 是最大的永續市場，只看 OKX 有代表性偏差。

### cross

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `coinbase_premium_pct` | 中（BTC、ETH）／弱（山寨） | **未扣除 USDT/USD 匯差**。USDT 平時在 ±0.1% 內波動，與訊號本身同一量級。建議新增 `cross.usdt_usd`（Coinbase Exchange `USDT-USD` ticker，未確認沙盒可用；備援 Kraken `USDTZUSD`）並提供扣除後的 `cross.coinbase_premium_adj_pct`。兩邊都應使用最佳買賣中價、而不是最後成交價（山寨幣最後成交可能是幾分鐘前）。 | **已採納：v0.3 新增 `cross.usdt_usd` 與 `cross.coinbase_premium_adj_pct`（是否用中價未確認）。**
| `okx_binance_spread_pct` | 弱 | 需明確定義 OKX 端是現貨還是永續；若是永續就混入了基差。建議用 OKX 現貨 `{BASE}-USDT` 對 Binance 現貨，作為純交易所價差（主要用途是資料品質與充提異常偵測）。 | **已採納：v0.3 定義為 OKX 現貨對 Binance 現貨。**

缺少的：韓國溢價（Upbit `api.upbit.com/v1/ticker?markets=KRW-BTC` 對 USD/KRW 匯率），是散戶過熱的經典指標；匯率需要免費來源（未確認），沙盒可用性未確認。

### options（Deribit，僅 BTC / ETH）

| 證據 | 強度 | 雜訊與注意事項 |
|---|---|---|
| `dvol` | 中 | 只有水準。`public/get_volatility_index_data` 本身就回傳歷史，可零成本加 `options.dvol_change_24h` 與 `options.dvol_pctl_30d`。 | **已採納：v0.3 新增 `options.dvol_change_24h`、`options.dvol_pctl_30d`。**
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
1. **加入相對自身歷史的位置**：`deriv.funding_rate_pctl_30d`、`deriv.oi_change_7d_pct`（以幣計）、`options.dvol_change_24h` / `options.dvol_pctl_30d`。資料都在現有端點裡，成本低，能把固定門檻換成 regime 自適應門檻。 **已採納（v0.3）。**
2. **修正跨市場溢價**：新增 `cross.usdt_usd` 與扣除匯差的溢價、改用中價、明確定義 OKX 端為現貨；並為山寨幣加相對 BTC 強弱 `price.rs_btc_7d_pct`。 **已採納（v0.3）。**
3. **標示資料覆蓋範圍**：爆倉的 `coverage_from` / `truncated`、資金費率週期、新聞的媒體與聚類。讓 LLM 與讀者知道一個數字代表多大範圍，避免把 OKX 的局部數據當成全市場。 **大部分已採納**：新聞媒體名、資金費率週期（v0.2）、爆倉覆蓋範圍與百分位樣本資訊（v0.6）；新聞聚類未採納。meta 尚未送進 prompt（見 §0）。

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

## 雷達 v0 審閱（CONTRACTS v0.8 §3.11）

審閱時間：2026-12-02 23:33 UTC。對照後端 `services/radar.py`（`THRESHOLDS` 與起始值相同；`hack_keywords` 為未加字界的 `hack|exploit|drained|breach|駭|漏洞`；衍生品用 light 模式）與 `services/snapshot.py` 的計算方式：Coinbase、OKX 價格都取最新成交價（`price` / `last`），各自快取 15 秒；資金費率百分位用 midrank，比較對象是 30 日內「每期」費率；年化費率已依實際週期換算。

### 拿掉持續時間條件後少了什麼
| 原構想的條件 | v0 的替代 | 失去的保護 | 影響程度 |
|---|---|---|---|
| 穩定幣中價偏離持續 15 分鐘 | 單一時點的 Coinbase USDT-USD 成交價 | 冷門時段單筆異常成交、快取中的舊價會直接觸發 **high** | 最大：誤報落在最高等級訊號上 |
| 駭客新聞 2 小時內兩家以上 | 48 小時內兩家以上 | 舊事件後續報導（追回資金、駭客歸還、調查進度）會讓 high 延續兩天 | 大 |
| 收盤突破且幅度 ≥ 0.5 倍日 ATR | 盤中 `price.last` 超過 30 日高低點 | 假突破（插針後收回）無法排除 | 中 |
| Coinbase 溢價跨越門檻並持續 2 小時（翻轉） | 單點絕對值 ≥ 0.1 | 原本是「美國買盤態度轉變」的事件，v0 變成「狀態」：溢價持續期間每次輪詢都會出現；三個來源抓價時間不同，急漲急跌時光是時間差就能造成 0.1% | 中（severity 已是 low） |
| 交易所價差持續 10 分鐘並比對 `as_of` | 單點絕對值 > 0.5 | 兩邊抓價時間差、山寨幣冷門成交價 | 中 |
| OI 1h 急增、價格小於 1h ATR | OI 24h 變化、價格小於日 ATR | 失去「爆發前兆」的即時性，但雜訊也少；方向正確 | 小 |
| DVOL 24h 變化 z ≥ 2 | 百分位 ≥ 95 且變化 > 0 | 緩慢墊高到 30 日高點也會觸發，不一定是「急升」 | 中 |
| 資金費率百分位 | 同 | 百分位本來就含歷史，失去的不多；但當期費率是尚未結算的進行中數值，結算前可能變動 | 小 |

共通的損失：沒有狀態，就沒有「首次出現時間」，也沒有遲滯區間。條件在門檻附近來回時，前端每 60 秒輪詢會看到事件忽隱忽現；同一個持續中的狀況每天都會重複出現。使用者看雷達時要知道它是「現在符合條件的清單」，不是「新事件通知」。

### 逐條審閱
| signal | 判斷 | 主要誤報情境 | 建議 |
|---|---|---|---|
| `stablecoin_depeg` | 門檻 0.5% 合理（Coinbase USDT-USD 平時在 0.999–1.001） | 單筆異常成交、資料過時 | 門檻不變。改用買賣中價（Coinbase ticker 有 `bid` / `ask`）；`as_of` 超過 5 分鐘不觸發。**severity 依方向分**：折價（< 0.995）high；溢價（> 1.005）medium，因為溢價通常是資金想進場換 USDT，系統性風險較低。另外這個訊號看不到 USDC（Coinbase 上 USDC 與 USD 1:1 兌換，沒有市價），USDC 脫鉤是已知盲點 |
| `hack_news` | 方向 `bearish` 對被攻擊的協議或交易所成立 | ① `breach` 常用在價格標題（「BTC breaches $100K」），會把突破新聞誤判成駭客事件；② `hack` 未整字比對會命中 hackathon；③ BTC、ETH 常因「駭客把贓款換成 ETH」被提到，被攻擊的不是該幣本身 | 拿掉單獨的 `breach`（只接受 security breach / data breach）；英文關鍵字整字比對。high 需兩家媒體且 `meta.published_at` 都在 24 小時內；只有 24–48 小時前的報導時最多 medium。**BTC、ETH 最多 medium**。標題全文是外部資料，前端一律以純文字呈現 |
| `funding_extreme` | 可信度條件與 derivatives-positioning 1.2.0 一致 | 百分位分支沒有絕對值確認：30 日內費率都在基準附近時，當期略低（仍為正）就會到 ≤ 2，並被標成 `bullish`（空方擁擠），但實際上仍是多方付費；同理，略高於基準也可能到 ≥ 98 | 百分位 ≥ 98 時，另需 `deriv.funding_annualized` ≥ 20（約每 8 小時 0.018%，明顯高於 0.01% 基準）；≤ 2 時另需 `deriv.funding_rate` < 0。年化分支：BTC、ETH 維持 50，其他幣改 100，因為小幣年化 50% 以上很常見。若 OKX 在 30 日內改過結算週期，每期費率不可直接比較，後端計算百分位前應先換算成年化（契約 §5 補一句即可） |
| `oi_build_no_move` | 以幣計的 OI 是對的 | `abs(ret_24h) < atr14_1d_pct` 幾乎每天都成立（日 ATR 是高低幅度，收盤到收盤的變動通常只有它的六到七成），篩不掉什麼；小幣 OI 基數小，15% 很容易達到 | 價格條件改為小於 0.5 倍日 ATR；BTC、ETH 以外加 `price.quote_volume_24h` ≥ 20,000,000（雷達用 light 模式不抓 `deriv.oi_usd`，改用已有的現貨成交額過濾流動性）。`direction_hint` 維持 `neutral`，但 evidence 帶上 `deriv.funding_rate`，讓讀者看出新增部位偏哪邊（費率為正，多方較可能是加倉的一方） |
| `range_break` | 量能條件合理 | 盤中插針突破後收回；`volume_zscore_24h` 是滾動 24 小時，可能是突破前的量 | 改為 `price.last` > `price.high_30d` ×（1 + 0.25 × `price.atr14_1d_pct` / 100），跌破對稱。title 加「盤中」，detail 註明「尚未經日線收盤確認」 |
| `coinbase_premium_extreme` | 名稱的「extreme」與 0.1 的門檻不相稱 | 抓價時間差；山寨幣在 Coinbase 的價差本來就寬 | BTC、ETH 維持 0.1；其他幣改 0.3。title 改「Coinbase 溢價明顯偏離」（signal id 可保留）。`direction_hint` 正 → bullish、負 → bearish 合理，但 detail 要寫「美國現貨買盤偏強／偏弱」，不要寫成價格方向 |
| `dvol_spike` | 方向 `neutral` 正確（BTC 現貨與 IV 的相關性會隨行情轉向） | 緩漲到 30 日高點；FOMC、季度到期前的排程性墊高 | `options.dvol_change_24h` 由 > 0 改為 BTC ≥ 3、ETH ≥ 4（指數點），讓它在百分位極端之外還要是「急」升。detail 提醒「可能是排程事件定價」 |
| `exchange_spread` | 0.5% 對 BTC、ETH 合理，真的出現多半代表充提暫停或單一交易所事件 | 兩邊抓價時間差；山寨幣用最新成交價 | BTC、ETH 維持 0.5；其他幣改 1.0。用兩邊買賣中價（OKX ticker 有 `bidPx` / `askPx`）；兩邊 `as_of` 相差超過 30 秒不觸發 |

### 文字（title / detail）
- detail 只放證據原值，不放推導出的數字（例如「0.5 倍 ATR」換算出的價格、ties / samples 的比例），與 LLM 的數字規則一致，也避免讀者拿推導值去對證據對不上。
- 每個事件的 `evidence` 放「觸發條件用到的全部證據」：`funding_extreme` 放 funding_rate、pctl、annualized；`range_break` 放 last、high_30d 或 low_30d、volume_zscore_24h、atr14_1d_pct。
- `direction_hint` 在畫面上的文字建議是「風險方向：偏空／偏多／中性」，不要只顯示 bullish / bearish，避免被當成交易方向。
- 避免「必定」「確定」等語氣；`hack_news` 為 medium 時 title 用「疑似駭客／漏洞事件（待確認）」。

### 給主管決定的契約事項（主管已於 2026-12-02 決定，契約 v0.9）
| # | 建議 | 決定 |
|---|---|---|
| 1 | `stablecoin_depeg` 的 severity 依方向分（折價 high、溢價 medium） | 已採納（v0.9 §3.11） |
| 2 | `hack_news` 在 BTC、ETH 最多 medium；high 條件改為兩家媒體且都在 24 小時內 | 已採納（v0.9 §3.11） |
| 3 | 跨來源價格改用買賣中價並檢查 `as_of` 差距（影響 §5 `cross.*`） | 移到 `docs/sprints/sprint-02-backlog.md` #18；連帶的「`stablecoin_depeg` 資料超過 5 分鐘不觸發」本輪不做，與中價一起處理 |
| 4 | 行程內 `first_seen_at` 快取與退出門檻（回到進場門檻八成以下才移除），`RadarEvent` 新增 `first_seen_at` | 移到 backlog #19 |
| 5 | 一手交易所上下架公告來源；連環爆倉等收集器 | 上下架公告移到 backlog #20；連環爆倉維持等收集器 |
| — | OKX 30 日內改過結算週期時，資金費率百分位先換算年化再排序 | 移到 backlog #21 |

在中價與 `as_of` 檢查（#18）上線前，`stablecoin_depeg`、`coinbase_premium_extreme`、`exchange_spread` 仍可能因單筆成交或抓價時間差誤報；看到這三個事件時先對照來源價格再判斷。



### hack_news：新事件與後續報導（backlog #22）
起因：Cointelegraph「EXCLUSIVE: How THORChain reopened Ether trading after the $1.5B Bybit hack」觸發 ETH medium。這則標題講的是事件之後的恢復營運，駭客字眼只出現在 after 子句，而 Ether 只是順帶提到。

規則已直接送 backend-core（regex 原型與 14 句測試在我的 scratchpad，函式 `classify`）。判斷順序：
1. **回顧／後續字詞**命中就排除，包括：
   - 時間距離（anniversary、months after）。
   - 法律程序（sentenced、arrested）。
   - 資金追回或洗錢（returned、recovered、bounty、laundered）。
   - 漏洞揭露（patched、bug bounty）。
   - 恢復營運（reopen、resume、restore）。
   - 「linked to … hack」與統計文（hacks totaled … in H1）。
2. **after 子句**：每個駭客字眼都在 after / following / since 子句內，且主句沒有即時反應動詞（halt、pause、suspend、freeze withdrawals、confirm、investigate、warn、lost），就排除。
3. **受害者歸屬**：本幣必須是被攻擊方，也就是鏈、代幣、基金會、金庫，或寫明在本幣鏈上的協議、跨鏈橋。
   - 本幣只以贓款資產或換入目標出現時（「$1.5B in ETH」「swaps stolen funds into ETH」），屬於資金流，不是本幣的安全事件。
   - BTC、ETH 只認鏈本身，單一 DeFi 協議被駭不算。
   - 小幣若標題寫到拋售被盜代幣，保留為 medium，因為那是真實賣壓。

理由：對交易而言，駭客事件的價格衝擊集中在**受害者**的代幣，以及被拋售的被盜資產。「贓款換成 ETH」對 ETH 的買賣壓相對流動性可以忽略。後續報導在新聞量上常比首發多，不排除的話會讓同一事件連續出現好幾天。

news-triage 升 1.1.0，新增同樣的判斷段落，讓報告與雷達的口徑一致。

實作狀態（23:51 UTC）：
- backend-core 已實作為 `radar.classify_hack_headline`，見 `docs/backend/radar.md`「hack_news 標題判定」。我的 14 句例句都已寫成測試；拿 122 則真實新聞檢驗，含關鍵字的 8 則都不觸發。
- 主管在契約 v0.10 把關鍵字加入 hacker、hackers、drain、drains。
- 後端比原型多兩處，我都同意：
  - A 類位置的幣名後面接鏈詞時，仍算受害者（例如「hack of Solana bridge」）。
  - 判為「順帶提到」時，關鍵字與幣名必須在同一子句。
- 我更正了原型：步驟 1 的 `audit*`、`disclos*`、`fixed` 太寬，會漏掉新事件首發標題（例如「Audited protocol X exploited」「X discloses $5M exploit」「fixed-rate protocol」）。已請 backend-core 收窄成「audit finds」「responsibly disclosed」「bug fixed」這類寫法，並補上對應的測試例句。
- 23:52 UTC：收窄已完成，全套測試 266 passed。backend-core 逐則檢查了 23:51 那 8 則含關鍵字的真實新聞，沒有一則是被掃描幣種本身剛發生的安全事件，所以沒有漏報。這 8 則主要是 Binance 被駭事件的後續（資金歸還、法院命令、執行長道歉、駭客錢包資金移動），另有 1 則與加密貨幣無關。
- 這批真實新聞也顯示，交易所被駭會產生好幾天的後續報導，而首發新聞在個別幣種層級完全不會觸發，可作為 §0「尚未採納」第 4 項 `exchange_hack`（backlog #25）的佐證。

**給主管決定的契約事項：**交易所被駭（例如 Bybit）在這套規則下不算任何幣的事件，但它對全市場有系統性影響。建議新增市場層級訊號 `exchange_hack`（`symbol = null`），條件是標題主詞為交易所，加上駭客字眼與即時反應動詞。需要一份交易所名稱清單。


### exchange_hack：交易所清單與受害者判定（契約 v0.11，2026-12-02 23:58 UTC）
- 清單與規則已直接送 backend-core，最終版本以 `docs/backend/radar.md` 為準，由我維護。
- **清單**：前 20 大交易所，加上區域大所與曾被駭的交易所，並含常見別名。例如 HTX/Huobi、Gate.io/Gate.com、Upbit/Dunamu、OKX/OKEx/OKCoin、Crypto.com。
- **撞名處理**：
  - 單獨的 Gate 與 XT 不算交易所。
  - Gemini 在標題含 Google 或 AI 時不算。
  - 錢包、鏈、創投等產品名不算交易所本身，例如 Coinbase Wallet、BNB Smart Chain、Binance Labs。
  - 「X-listed」「X-backed」這類修飾語也不算。
- **受害者判定**：
  - 算受害者：交易所名稱在關鍵字前 4 字內，且是距離最近的那一家；或寫成「drain/hack … from/of/on 交易所」；或交易所暫停提領、充值、交易，且標題含駭客字眼。
  - 不算受害者：
    - 交易所只是資金去向（moves/deposits/sent … to 交易所）。
    - 交易所名稱出現在 after 子句。
    - 「交易所 hacker」這種指涉已知事件行為者的寫法。
  - 交易所凍結、標記、追回資金或道歉，整則標題都不觸發。
  - 同一則標題中，交易所的「{coin} hot wallet」不算該幣本身被駭。
- **實作狀態**（00:01 UTC）：backend-core 已實作，例句都寫成測試並通過；拿 111 則真實新聞檢驗，7 則與交易所有關的駭客新聞都是後續報導，都沒觸發。
  - backend-core 補了一條資金去向規則：「deposits … at/on 交易所」也算去向，不算受害者。
  - 我審過清單後，請它加入：
    - 台灣交易所：BitoPro／幣託、MaiCoin／MAX Exchange、ACE Exchange。
    - 區域大所：Indodax、Bitpanda、Bitso、HashKey Exchange、BTSE、Bitunix。
    - 中文別名：芝麻開門，以及簡體的币安、欧易、火币。
  - 單獨的 MAX、ACE、HashKey 不算交易所；Bullish 是一般英文字，不加入。
  - 00:03 已完成：清單共 54 家，測試 289 passed。
- **待主管決定**：交易所被駭時，跌幅通常最大的是它的平台幣（BNB、OKB、BGB、GT、KCS、HT、CRO、LEO）。建議觀察清單有該平台幣時，也對它出一筆 bearish 事件。

### eval 的 expected 結構化（2026-12-02 23:59 UTC）
- 三份 skill eval 加上 `schema_version: 1`。新增的程式比對欄位：
  - `must_not_contain`：確定性字眼、新聞標題數字、meta 數字、門檻數字。
  - `must_not_match`：例如自行計算的「N 倍」。
  - `notes_must_contain_any`：notes 至少要提到的詞組。
  - `risks_min_items`：risks 最少項數。
- 方向沿用 `stance_acceptable`，引用沿用 `must_cite`、`must_not_cite`。
- `must_mention`、`must_not` 是評審欄位，交給 LLM 或人工判斷。
- `must_not_cite_as_support` 只在有矩陣的 skill 用程式判定（不可出現在 `agrees == true` 的列）。其他 skill 引用「不可靠的證據」並加以說明是允許的，只看編號判斷不出來。
- 欄位定義已送 backend-quality。目前沒有報告層級的 eval（`llm/agents/*/evals/`），建議下一輪補上。



### exchange_hack 平台幣對照（契約 v0.13，2026-12-03 00:21 UTC）
- **收錄條件**：平台幣必須在 Binance 現貨有 `{BASE}USDT` 交易對，且狀態為 TRADING，否則加不進觀察清單。00:20 UTC 查 `exchangeInfo` 的結果，只有 **binance → BNB** 符合。
- **不收錄的情況：**
  - FTT：FTX 已破產，雖然 FTTUSDT 仍在交易。
  - WRX：WRXUSDT 狀態為 BREAK（暫停交易）。
  - binance-us：獨立營運的公司，不對應 BNB。
  - Binance 現貨沒有交易對：
    - OKB、BGB、KCS、GT、HT/HTX、CRO、MX、LEO、WBT、CET、HSK、BMX、BMEX、XT。
    - Bybit 相關的 MNT。
  - 已退役：OKT、BWB。
  - 交易所自家穩定幣不算平台幣：FDUSD、USD1。
- **交易邏輯**：交易所被駭時，市場擔心擠兌與平台幣被拋售，平台幣通常跌幅最大（例如 FTX 的 FTT、HTX 的 HT）；BTC、ETH 受影響較小，而且多半是間接的。
- **後續維護**：契約範例列了 OKB、BGB 等幣，但它們目前都不在 Binance，所以實際上只會觸發 BNB。日後 Binance 上架其他平台幣時，在常數加一行即可。對照表與例句已送 backend-core。

### 報告層級 eval（2026-12-03 00:14 UTC）
兩份案例都以 00:06 UTC 的真實快照為底，再依情境改寫部分證據；新聞不含網址。每份只設計一個關鍵判斷。

- **`llm/agents/coin-deep-dive/evals/case-1.json`（SOL）**
  - 情境：下跌趨勢加上「空方擁擠」。資金費率為負且超過絕對門檻、百分位 1、OI 24h 與 7d 都上升、多空帳戶比低於 1。
  - 預期方向只接受 `neutral`，信心度 low 或 medium。
  - 依據：
    - 空方擁擠是與偏空主要假說相反的核心矛盾，所以 cross-validation 為 mixed。
    - 價格與衍生品方向不同，依 report-writer 規則 5 應判 neutral。
    - 依 derivatives-positioning，空方擁擠不屬於 bearish 的條件。
    - 不收 bearish，因為依規則它不可能成立。
- **`llm/agents/daily-brief/evals/case-1.json`**
  - 情境：極度恐懼加上穩定幣 7d 收縮，BTC 符合「多頭尚未投降」（爆倉資料 truncated）。
  - 預期方向只接受 `bearish`。
  - 依據：market-context 的反向機會需要「極度恐懼＋穩定幣流入」，這裡是流出，所以極度恐懼只能當反方論點。
  - 不設信心度範圍，因為依規則 high 仍可能成立。
- 用 mock 跑兩份都 PASS。路徑已送 backend-quality。

---

## (c) LLM 交易報告的常見陷阱與對策

| # | 陷阱 | 後果 | 我們的對策 | 還可以做的 |
|---|---|---|---|---|
| 1 | 數字幻覺與算錯 | 報告出現不存在或算錯的數字 | 數字由程式算；LLM 照抄證據值；不換算、不寫門檻；檢查器逐一追溯 | 檢查器規則細化（§0 第 4 項）；未追溯數字在前端標紅 |
| 2 | 用訓練知識判斷現況 | 引用過時的價格、事件（「ETF 剛核准」） | base.md 禁止；唯一事實來源是證據；`## Task Context` 提供快照時間 | 檢查器偵測年份與「最近」類措辭 |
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
| 資金費率（每 8h） | 絕對：常態 -0.005%～0.015%；偏熱 0.03%；過熱 0.05%；極端 0.1%；空方付費 -0.01%；空方擁擠 -0.03%。相對（1.1.0 起）：30 日百分位 ≥ 90 升溫、≥ 95 最高區段；≤ 10 降溫、≤ 5 最低區段 | 擁擠＝相對與絕對都高；中段百分位在平靜期不解讀 |
| OI 24h / 7d 變化（以幣計） | 24h：BTC/ETH 明顯 3%、劇烈 8%；山寨 5% / 15%。7d：BTC/ETH 10% / 20%；山寨 20% / 40% | |
| 多空帳戶比 | > 2.5 散戶偏多；< 0.8 偏空 | 弱訊號 |
| 主動買賣比 | > 1.1 / < 0.9 | |
| 永續基差 | 常態 < 0.03%；溢價 > 0.05% | 未經校準，信心低 |
| Coinbase 溢價（扣匯差） | 雜訊 < 0.05%；明顯 > 0.15%；USDT/USD 常態 0.999–1.001，< 0.995 為穩定幣壓力 | 1.1.0 起以扣匯差溢價為主 |
| DVOL | 1.1.0 起以 30 日百分位為主：≥ 80 偏高、≥ 95 最高區段、≤ 20 偏低、≤ 5 壓縮；24h 變化 BTC ≥ 3 / 6 點、ETH ≥ 4 / 8 點；絕對水準 BTC 40–60、ETH 50–75 常態作為長週期參考 | |
| Put/Call OI | 常態 0.45–0.75；> 0.9 避險 | |
| RSI(14) 日線 | 70 / 30，趨勢中改用 40–50 / 50–60 區間 | |
| 與 MA200 距離 | BTC > +40% 延伸；< -20% 深度空頭；山寨約加倍 | |
| 相對 BTC 強弱（7d） | ETH：< 3 跟隨、3–8 明顯、> 8 強烈（百分點）；山寨：< 5、5–15、> 15 | 大盤下跌時山寨相對弱勢是預設情況 |
| ATR(14) 日線 | BTC 2%–4% 常態；山寨 4%–8% | |
| 30 日實現波動率 | BTC < 30% 壓縮；> 80% 壓力 | |
| 成交額 z 分數 | ≥ 2 異常；≥ 3 極端 | |
| 恐懼貪婪 | ≤ 20 / ≥ 75 極端 | 與價格共線 |
| 穩定幣 7d 變化 | > +1% 明顯流入；< 0 收縮 | |
| BTC 市占 | > 60% 集中；< 50% 擴散 | 隨週期移動，信心低 |
| 持倉 | 單一部位 > 25% 集中；總曝險 > 100% 帶槓桿 | 待團隊風控規範取代 |
