# Sprint 02 待辦（Backlog）

Sprint 01 期間各成員提出、主管決定延後的項目。排序為主管初步建議的優先序。標「✓ 已完成」的已在 Sprint 01.8–01.13 做掉，其餘為 Sprint 02 待辦。

**Sprint 02 建議優先序**：#8 真實 Gemini 跑通 → #5 data_gaps / stale → #20 一手公告來源 → #4 交割基差與 skew → #31 LLM 評審。

## 資料與證據
1. 晨報 market 快照補上 `btc.cross.coinbase_premium_adj_pct`、`btc.options.dvol*`，讓 daily-brief 能跑 cross-market-premium 與 options-sentiment。（研究員） **✓ 已完成（Sprint 01.8）**
2. `deriv.funding_rate_pctl_30d` 的 `meta` 加上樣本期數與「與當期同值的期數」，避免平靜期百分位失真。（研究員） **✓ 已完成（Sprint 01.8）**
3. 爆倉證據加 `meta.coverage_from` / `meta.truncated`，標示 OKX 資料覆蓋範圍。（研究員） **✓ 已完成（Sprint 01.8）**
4. 交割合約年化基差、25-delta skew。（研究員）
5. `data_gaps`、`meta.stale` 標示；同源指標標註。（backend-core）
6. RSS 幣名過濾誤判（例如 cryptography 被當成加密貨幣新聞）。（研究員 mock 審閱）

## 報告引擎
7. Anthropic `output_config.effort` 可設定，report-writer 預設 `high`。（backend-llm） **✓ 已完成（Sprint 01.10）**
8. 用真實 Gemini key 跑一輪完整報告，確認各家結構化輸出接受 `ReportOutput` schema；必要時調整 120 秒逾時或改串流。（backend-llm）
9. eval runner：讀取 `llm/skills/*/evals/*.json`，對真實供應商跑並比對 `expected`。（研究員＋後端） **✓ 已完成（Sprint 01.11）**
10. 簡體字與禁用字詞掃描加入檢查器。（backend-core 建議） **✓ 已完成（Sprint 01.10）**

## 記分板與決策
11. 記分板 v1：到期時定格價格，結果不再隨現價變動。 **✓ 已完成（Sprint 01.11）**
12. 決策紀錄與記分板整合：已採用（adopted）的報告與決策對照。 **✓ 已完成（Sprint 01.13）**

## 前端
13. 圖表的表格檢視與無障礙替代（DESIGN Known Gaps）。 **✓ 已完成（Sprint 01.10）**
14. MockProvider 可選延遲，讓「生成中」畫面在展示時看得到。 **✓ 已完成（Sprint 01.10）**

## Sprint 01.9 期間新增
15. MockProvider 把 7 日 OI 變化 6.71% 說成「沒有明顯變化」；mock 的 OI 判讀門檻要和 derivatives-structure SKILL 對齊。（主管驗收） **✓ 已完成（Sprint 01.10）**
16. OKX 爆倉資料分頁：目前只取第一頁，高波動日會被 `meta.truncated` 截斷，需補分頁或改用彙總端點。（主管驗收） **✓ 已完成（Sprint 01.10）**
17. 雷達 v1：加入需要歷史或持續時間的訊號（資金費率連續極端、OI 連續累積、鏈上大額轉入交易所），需要極小量的訊號歷史儲存。（研究員）
18. 跨來源價格（Coinbase、OKX、USDT-USD）改用買賣中價並檢查各來源 `as_of` 差距；`stablecoin_depeg` 資料超過 5 分鐘不觸發。影響 §5 `cross.*`。（研究員雷達審閱 #3） **✓ 已完成（Sprint 01.12）**
19. 雷達 v0.1：行程內 `first_seen_at` 快取與退出門檻（回到進場門檻八成以下才移除），`RadarEvent` 新增 `first_seen_at`。（研究員雷達審閱 #4） **✓ 已完成（Sprint 01.13）**
20. 一手交易所上下架公告來源（OKX `/api/v5/support/announcements` 等），供雷達與 news-triage 使用。（研究員雷達審閱 #5）
21. OKX 30 日內改過結算週期時，資金費率百分位先換算年化再排序。（研究員）
22. `hack_news` 回顧報導誤報：例如「How THORChain reopened Ether trading after the $1.5B Bybit hack」在 48h 內又提到 ETH 就觸發 medium。需研究員訂「新事件 vs 回顧」規則（例如 after/since + 過去事件、被攻擊對象必須是該幣或其生態協議）。（backend-core、frontend-core 實測） **✓ 已完成（Sprint 01.10）**
23. 雷達證據 chip 在觸控裝置無法開啟 tooltip，點擊會落到整列並跳轉幣種頁。（frontend-core） **✓ 已完成（Sprint 01.10）**
24. 雷達快取以 symbols 集合為 key 未清理過期項目；同時兩個未命中請求會重複抓取（v0 可接受）。（主管審查）
25. 市場層級 `exchange_hack` 雷達訊號（`symbol = null`）：交易所被駭依受害者歸屬規則不會算到任何幣，但有系統性影響；需交易所名稱清單與契約變更。（研究員 #22 審閱） **✓ 已完成（Sprint 01.11）**
26. 圖表說明寫「時間為瀏覽器本地時區」，但讀數與表格是台北時間、時間軸刻度跟瀏覽器；統一為台北時間或明確標示。（frontend-admin） **✓ 已完成（Sprint 01.11）**
27. 極小跌幅顯示「▼ −0.00%」：`trendOf`／`Change` 方向應依顯示值判斷。（frontend-admin） **✓ 已完成（Sprint 01.11）**
28. K 線 TABLE 切換鈕移進 `coin-view.tsx` 的 Panel `actions`，與週期按鈕同列。（frontend-admin → frontend-core） **✓ 已完成（Sprint 01.11）**
29. `exchange_hack` 平台幣連動：觀察清單含被駭交易所的平台幣（例如 BNB、OKB、HT、GT）時，對該幣另出 bearish 事件；需契約變更。（研究員） **✓ 已完成（Sprint 01.13）**
30. 報告層級 eval：daily-brief 與 coin-deep-dive 各一份 `llm/agents/*/evals/`，並讓 eval runner 支援。（研究員） **✓ 已完成（Sprint 01.12）**
31. eval 的 `must_mention`、`must_not`、`must_not_cite_as_support`（非 cross-validation）需 LLM 或人工評審，評審流程待定。（研究員）
32. 記分板定格永久失敗（例如交易對下架）的報告每次佔用 20 筆額度；需失敗次數或冷卻時間。（backend-llm） **✓ 已完成（Sprint 01.12）**
33. `services/radar.py` 已達 637 行：把駭客標題判定（hack_news／exchange_hack、交易所清單）拆成 `services/hack_headlines.py`。（主管審查） **✓ 已完成（Sprint 01.12）**
34. 記分板手機卡片的螢幕閱讀器文字（aria-label）會蓋掉卡片內容，聽不到漲跌與狀態；改寫為完整摘要。（frontend-admin）
