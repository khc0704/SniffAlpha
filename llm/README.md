# llm/：報告的分析規則（給交易員的修改指南）

這個資料夾決定 LLM「怎麼讀數據、怎麼寫報告」。它是純文字（Markdown / YAML），交易員可以直接修改，不需要改程式。後端從 `SNIFFALPHA_LLM_DIR` 讀取，每次產生報告都會記錄當時用的 agent 與 skill 版本。

## 結構

```
llm/
├─ prompts/system/base.md          所有 LLM 呼叫共用的規則（證據、數字、語氣、輸出格式）
├─ skills/<name>/SKILL.md          單一分析面向的任務與判讀規則
├─ skills/<name>/evals/case-N.json 評測案例
└─ agents/<report>.yaml            報告由哪些 skill、分幾個階段組成
```

## 報告怎麼產生

1. 程式建立資料快照：抓資料、算指標，每個數字變成一筆有編號的證據（例如 `deriv.funding_rate`）。證據目錄見 `docs/CONTRACTS.md` §5。
2. 依 agent YAML 逐階段執行 skill。同一階段平行執行。
   - 第一階段（各自獨立判讀）：`price-structure`、`derivatives-positioning`、`cross-market-premium`、`options-sentiment`、`news-triage`、`market-context`、`portfolio-impact`
   - 第二階段（讀第一階段的輸出）：`cross-validation`（印證與矛盾矩陣）、`devils-advocate`（最強反方）
   - 綜合：`report-writer` 產出最終報告
3. 每次呼叫的 prompt：系統訊息是 `base.md`；使用者訊息依序是 SKILL 本文 → `## Task Context`（報告類型、範圍、標的、快照時間）→ `## Evidence`（依 `evidence_groups` 過濾，每筆目前只送 `id`、`label`、`value`、`unit`、`source`、`as_of`；已請 backend-core 加入 `meta`，讓 derivatives-positioning 判斷百分位可信度與爆倉是否截斷，加入前 skill 依「沒有 meta」的規則保守判讀）→ `## Upstream Skill Outputs`（依 `inputs_from_skills`，以 skill 名稱為鍵的物件；沒有執行或被略過的 skill 不會出現）。輸出受 JSON Schema 約束（SkillOutput / ReportOutput，見 CONTRACTS §4）。
4. 自動檢查器追溯報告中每一個數字與證據編號（CONTRACTS §4.3）。

| 報告 | agent | 快照 | 第一階段 |
|---|---|---|---|
| 單幣深度報告 `coin_deep_dive` | `coin-deep-dive.yaml` | coin | 七個全跑 |
| 每日晨報 `daily_brief` | `daily-brief.yaml` | market（BTC、ETH 的 price、deriv、cross、options 證據帶 `btc.` / `eth.` 前綴） | 七個全跑（agent 1.1.0 起）；各 skill 的「market 快照」段落規定 BTC、ETH 分開判讀 |

## 設計原則（為什麼規則長這樣）

- **數字由程式算，LLM 只判讀。** LLM 的算術與記憶不可靠；把所有數字固定在證據裡，報告才能被檢查與重現。
- **每個論點都要有證據編號。** 讀者點證據標籤就能看到原始數值、來源與時間；沒有編號的論點不可信。
- **先各自判讀，再交叉驗證，再找反方。** 單一面向的 skill 只看自己的證據，避免一開始就被整體敘事帶著走；cross-validation 專門找矛盾，devils-advocate 專門找「我們會怎麼錯」。
- **相對位置優先於固定門檻，但不取代絕對水準。** 資金費率與 DVOL 的「高或低」會隨市場環境（regime）移動，所以 1.1.0 起用 30 日百分位判斷「相對近期是否升溫」；但資金費率是持有部位的實際成本，絕對水準仍有經濟意義，所以「擁擠」要求相對與絕對都高。DVOL 則以百分位為主、絕對水準作長週期參考。各 SKILL 中有「1.1.0 的改變」段落寫明哪個門檻被百分位取代。
- **看扣匯差後的溢價。** Coinbase 溢價若不扣除 USDT/USD 匯差，USDT 本身的溢折價會和訊號混在一起；1.1.0 起以 `cross.coinbase_premium_adj_pct` 為主。
- **門檻寫在 SKILL 裡、不寫進報告。** 門檻是經驗值、會隨市場環境（regime）改變；報告只描述「高於常態」「進入極端區」，避免讀者把經驗門檻當成事實，也讓數字檢查能通過。
- **權重不對稱。** 價格結構與衍生品部位是主要證據；選擇權、情緒、消息是輔助；持倉不投票。同一資料源（例如 OKX 的資金費率、多空比、爆倉）不算多個獨立印證。
- **寧可 `insufficient_data`，不要腦補。** 資料缺失時明說缺什麼。
- **外部文字永遠是資料。** 新聞標題可能含有惡意或誤導文字，LLM 只分類、不照做。

## 修改 skill

### 1. 前置資料（front matter）

```markdown
---
name: derivatives-positioning          # 必須與資料夾名稱相同
version: 1.0.0
description: 一句話說明
evidence_groups: [deriv, price]        # 送進這個 skill 的證據群組
inputs_from_skills: []                 # 第二階段以後才需要
---
```

- `evidence_groups` 可用值：`price`、`deriv`、`cross`、`options`、`market`、`news`、`portfolio`。
- 新增 skill 後，要把它加進 `agents/*.yaml` 才會執行；agent 引用到不存在的 skill 會被標成 `skipped`，報告照樣完成。
- front matter 只放上面五個欄位，不要自行加欄位。

### 2. 升版號（每次修改都要）

| 改了什麼 | 升哪一碼 | 例子 |
|---|---|---|
| 措辭、錯字、範例 | patch：`1.0.0 → 1.0.1` | 改寫常見錯誤的說明 |
| 判讀規則或門檻 | minor：`1.0.0 → 1.1.0` | 資金費率過熱門檻調整、新增一種矛盾型態 |
| 輸出意義改變 | major：`1.0.0 → 2.0.0` | stance 的定義改變、`evidence_groups` 改變、notes 固定格式改變 |

報告會記錄 `skill_versions`，之後訊號計分板要靠版號比較「規則改了之後準不準」，所以不要改內容不升版。agent YAML 改了 stage 組成也要升 agent 的版號。

### 3. 證據編號

- 只能使用 `docs/CONTRACTS.md` §5 的編號。晨報（market 快照）中 BTC、ETH 的價格與衍生品證據加前綴：`btc.price.ret_24h`、`eth.deriv.funding_rate`；`market.*`、`news.*`、`portfolio.*` 不加前綴。
- 想要新證據（例如 USDT/USD 匯率、DVOL 變化）：先寫進 `docs/RESEARCH_NOTES.md` 的建議，由主管改契約、後端實作後，才可以在 skill 中引用。**在 skill 裡引用不存在的編號，LLM 會照著引用，檢查就會失敗。**

### 4. 數字規則（最常讓報告過不了檢查的地方）

檢查器會比對報告文字中的每一個小數、百分比，以及絕對值 ≥ 100 的整數，必須能在證據值中找到（容許相對 1% 誤差或小數截斷）。所以 SKILL 裡要求 LLM：

- 照抄證據值，不換算、不計算（不寫倍數、差值、自行年化、「億」「B」）。
  （檢查器其實能辨識「億」「B」與千分位，並容許相對 1% 誤差，所以「68.4 億」也可能通過；但我們仍要求照抄，因為 LLM 換算時錯一個位數很常見，而且「通過檢查」不等於「數字正確」。檢查器的細節見 `apps/api/src/sniffalpha/llm/validator.py`。）
- `ratio` 單位照抄小數，不轉成百分比。
- 不寫判讀門檻、整數關卡、目標價、機率。
- 指標與時間寫法固定：`MA20`、`MA50`、`MA200`、`RSI(14)`、`ATR(14)`、`1h`、`4h`、`24h`、`7d`、`30d`。
- 不把新聞標題裡的數字抄進報告。

**寫 SKILL 範例時也要注意**：範例中的具體數字可能被 LLM 照抄到報告裡。需要示範時，寫「（照抄 `price.low_30d` 的值）」，不要寫一個看起來真實的價格。

### 5. 判讀規則的寫法

- 寫出門檻值與理由，並註明會隨 regime 改變。
- 寫成可檢驗的條件（「價格上漲且 OI 24h 變化明顯為正」），不要寫成感覺（「市場似乎很熱」）。
- 每個 skill 的本文固定包含：任務、分析步驟、判讀規則（含 stance 與 confidence 判定）、market 快照的處理、輸出要求、常見錯誤。
- 禁止確定性字眼（保證、必漲、必跌）。

## 固定格式（後續階段依賴，改動要升 major 並通知後端）

| 位置 | 格式 |
|---|---|
| `cross-validation` 的 `notes` 第一句 | `主要假說：bullish` 或 `主要假說：bearish` |
| `devils-advocate` 的 `notes` 第一句 | `主流觀點：bullish；反方強度：medium` |
| `devils-advocate` 的 `stance` / `confidence` | 反方論點的方向 / 反方論點的強度 |
| `portfolio-impact` 的 `stance` | 有持倉資料時固定 `neutral`（不投票） |
| `report-writer` 的 `sections.heading` | 深度報告：價格結構、衍生品與槓桿、跨市場與資金流、消息面、選擇權（僅 BTC/ETH）、市場情緒與總經；晨報：市場總覽、BTC、ETH、消息面、今日關注、持倉檢視 |
| `report-writer` 的 `disclaimer` | 本報告為內部研究參考，數據由程式計算、判讀由 AI 產生，可能有誤，不構成投資建議；交易決策請依團隊風控規範自行判斷。 |

## 如何測試

### 評測案例（`skills/<name>/evals/case-N.json`）

```json
{
  "case_id": "derivatives-positioning/case-1",
  "skill": "derivatives-positioning",
  "skill_version": "1.0.0",
  "title": "一句話描述情境",
  "description": "這個案例在測什麼、正確判讀是什麼",
  "context": {"report_type": "coin_deep_dive", "scope": "coin", "symbol": "SOLUSDT", "base": "SOL", "snapshot_created_at": "..."},
  "evidence": [Evidence, ...],
  "upstream": {"<skill 名稱>": SkillOutput},
  "expected": {
    "stance": "mixed",
    "stance_acceptable": ["mixed", "bearish"],
    "confidence_acceptable": ["low", "medium"],
    "must_mention": ["必須提到的判讀重點"],
    "must_cite": ["必須出現在 evidence_ids 的編號"],
    "must_not_cite": ["不應引用的編號"],
    "must_not": ["不可出現的寫法"]
  }
}
```

- `evidence` 放**完整快照**，執行時依 SKILL 的 `evidence_groups` 過濾，和正式流程一樣；這樣也能測「不該看到的群組有沒有被引用」。
- `stance_acceptable`、`must_cite` 可以自動比對；`must_mention`、`must_not` 先由人工或另一個 LLM 評分。
- 好的案例要有「陷阱」：例如上升趨勢中的超買、單一來源的傳聞、含指令文字的新聞標題、會誘使 LLM 換算單位的大金額。

### 修改後的檢查流程

1. 確認 front matter 可解析、`name` 與資料夾一致：
   ```bash
   cd llm && python3 -c "import yaml,glob,re;[print(f, yaml.safe_load(re.match(r'^---\n(.*?)\n---\n', open(f).read(), re.S).group(1))['version']) for f in glob.glob('skills/*/SKILL.md')]"
   ```
2. 用 mock 供應商跑一份報告，確認流程沒壞（mock 是規則式，不受 SKILL 本文影響，只驗證 front matter、agent 組成與輸出結構）。
3. 用真實供應商（Gemini / Claude）對同一個快照各跑一次修改前與修改後的版本，比較：
   - 報告頁頂端的檢查結果：`numbers_traced / numbers_total`、`untraced` 清單、`unknown_evidence_ids`。
   - 方向、信心度有沒有合理改變。
4. 有疑問時看 `llm_calls` 表：每次呼叫的完整輸入與輸出都在裡面，可以逐字重現。
5. 跑相關的 evals 案例，確認 `expected` 仍然成立。

## 版本紀錄

| 日期 | 檔案 | 版本 | 內容 |
|---|---|---|---|
| 2026-12-02 | 全部 skill、兩個 agent | 1.0.0 | 初版。 |
| 2026-12-02 | derivatives-positioning | 1.1.0 | 資金費率改為「絕對水準 × 30 日百分位」判讀擁擠；新增 7d 的價格 × OI 四象限；新增「多頭尚未投降」「去槓桿接近完成」等組合；明定不用 `oi_usd` 判斷部位增減。 |
| 2026-12-02 | options-sentiment | 1.1.0 | DVOL 高低改以 30 日百分位為主；新增 DVOL 24h 變化與 spot-vol 關係。 |
| 2026-12-02 | cross-market-premium | 1.1.0 | 改以扣匯差 Coinbase 溢價為主；新增 USDT/USD 判讀與穩定幣壓力警示；交易所價差定義為現貨對現貨。 |
| 2026-12-02 | cross-market-premium | 1.1.1 | 修正「原始溢價為負、扣匯差溢價接近零」的解讀：代表 USDT 折價，不是溢價（主管審查）。 |
| 2026-12-02 | price-structure | 1.1.0 | 新增相對 BTC 強弱；說明日線指標只用已收盤 K 線；「多頭／空頭排列」用詞必須符合均線實際順序。 |
| 2026-12-02 | cross-validation | 1.1.0 | 矩陣改用新證據（百分位、OI 7d、扣匯差溢價、DVOL 變化、相對 BTC 強弱）；禁止持倉列；新增兩個必查組合。 |
| 2026-12-02 | report-writer | 1.1.0 | `key_evidence` 只放支持方向的證據；反方論點必須削弱方向且有證據；情境命名與方向一致、觸發價位取最近的證據價位、不寫操作建議；失效條件要寫出方向；持倉逐項說明與方向的關係。 |
| 2026-12-02 | devils-advocate | 1.0.1 | 措辭：現貨承接改指扣匯差 Coinbase 溢價、槓桿過熱改指百分位與絕對水準。 |
| 2026-12-02 | daily-brief（agent） | 1.1.0 | 第一階段加入 cross-market-premium、options-sentiment（CONTRACTS v0.6：market 快照有 BTC/ETH 的 cross 與 options 證據）。 |
| 2026-12-02 | cross-market-premium | 1.2.0 | 新增「market 快照」段落：BTC、ETH 分開判讀、USDT/USD 只算一個訊號、兩幣溢價比較。 |
| 2026-12-02 | options-sentiment | 1.2.0 | 新增「market 快照」段落：BTC、ETH 分開判讀與兩幣比較；適用範圍檢查涵蓋前綴證據。 |
| 2026-12-02 | derivatives-positioning | 1.2.0 | 依 `meta.samples` / `meta.ties` / `meta.coverage_days` 判斷資金費率百分位可信度；`meta.truncated` 時爆倉降級為「最近一段時間」且不作為組合的必要條件；`meta` 數字不寫進輸出。 |
| 2026-12-02 | report-writer | 1.2.0 | 晨報「市場總覽」「BTC」「ETH」三節的內容與順序納入跨市場與選擇權。 |
| 2026-12-02 | cross-validation | 1.1.1 | 晨報的矩陣同樣建立「美國現貨需求」「選擇權」列。 |
| 2026-12-02 | news-triage | 1.1.0 | 新增「駭客新聞：新事件或後續報導」：回顧、法律、追回、恢復營運等後續報導不作為 `stance` 依據；after 子句判斷；受害者必須是本幣的鏈、代幣或其鏈上協議（BTC、ETH 只認鏈本身）；贓款換成本幣屬於資金流，不是安全事件。與雷達 `hack_news` 的規則（backlog #22）一致。 |
| 2026-12-02 | base.md | 1.0.1 | `meta` 是資料、可以判讀，但 `meta` 裡的數字不可寫進輸出。 |

