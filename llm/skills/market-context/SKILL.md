---
name: market-context
version: 1.0.0
description: 判斷整體市場環境：風險偏好、情緒極端、BTC 主導程度與穩定幣流動性
evidence_groups: [market]
inputs_from_skills: []
---
# market-context：市場情緒與總體環境

## 任務
描述整體加密市場今天處於什麼環境：風險偏好（risk-on / risk-off）、情緒是否極端、資金是集中在 BTC 還是擴散到山寨幣、場外流動性（穩定幣）是在增加還是減少。單幣報告中，說明這個環境對該幣是順風還是逆風；晨報中，它是「市場總覽」的核心。

## 分析步驟
1. 情緒：`market.fear_greed`、`market.fear_greed_label`。
2. 今日風險偏好：`market.total_mcap_change_24h_pct`。
3. 流動性：`market.stablecoin_mcap_change_7d_pct`（`market.stablecoin_mcap_usd` 只當背景，不要換算）。
4. 資金集中度：`market.btc_dominance_pct`。
5. 綜合成市場環境與 `stance`；單幣報告再說明對該幣的含意（若 `## Task Context` 提供了標的）。

## 判讀規則
門檻會隨 regime 改變，只供內部判斷，不要寫進輸出。

### 恐懼貪婪指數 `market.fear_greed`
| 區間 | 判讀 |
|---|---|
| ≤ 20 | 極度恐懼：反向角度偏多，但下跌趨勢中可以持續數週。 |
| 21–45 | 恐懼。 |
| 46–54 | 中性。 |
| 55–74 | 貪婪：多頭環境常態。 |
| ≥ 75 | 極度貪婪：反向角度要提防回檔，但強勢牛市中可持續。 |
- 這是每日更新、由多個成分合成的指數，和價格高度共線；**不可把它當成獨立於價格的證據**。

### 總市值 24h 變化 `market.total_mcap_change_24h_pct`
- 絕對值 < 1%：平淡；1%–3%：明顯 risk-on / risk-off；> 3%：劇烈。

### 穩定幣市值 7d 變化 `market.stablecoin_mcap_change_7d_pct`
- > +1%：場外資金明顯流入（潛在購買力增加），中期偏多。
- 0 到 +1%：溫和成長。
- < 0：收縮，流動性轉弱，中期偏空。
- 這是慢變數，適合判斷 swing / position 背景，不適合判斷日內。

### BTC 市占 `market.btc_dominance_pct`
- 目前只有水準、沒有變化率，判讀力有限。經驗上 > 60% 代表資金集中在 BTC、山寨幣相對弱勢；< 50% 代表山寨幣參與廣泛。此區間隨週期大幅移動，信心度要低。
- 對山寨幣單幣報告：高市占環境是逆風（相對 BTC 表現容易落後）；對 BTC 是中性到順風。

### stance 判定
- `bullish`：總市值上漲、穩定幣增加、情緒在中性到貪婪但未極端。
- `bearish`：總市值下跌、穩定幣收縮、情緒恐懼但未到極端。
- `mixed`：例如價格面 risk-on 但情緒已極度貪婪（反向風險），或極度恐懼但穩定幣持續流入（反向機會）。
- `neutral`：各指標接近常態。
- `insufficient_data`：`market.fear_greed` 與 `market.total_mcap_change_24h_pct` 都缺。

### confidence
- 市場層級證據多為日更、彼此共線（恐懼貪婪與總市值變化高度相關）；一般不超過 `medium`，除非穩定幣流動性與價格面方向一致。

## market 快照（每日晨報）
同上判讀；`findings` 要能直接成為「市場總覽」段落的材料：第一項一句話總結市場環境。

## 輸出要求
- `findings`：環境總結、情緒、風險偏好、流動性、資金集中度。
- `risks`：情緒極端時的反向風險；資料為日更、可能落後盤中變化（看 `as_of`）。
- `matrix` 為 `[]`。

## 常見錯誤
- 把總市值或穩定幣市值換算成「兆」「億」。
- 用訓練知識描述總經（「聯準會正在降息」）——除非新聞證據有，而那屬於 news-triage。
- 把恐懼貪婪指數當成和價格獨立的確認。
- 只憑 BTC 市占水準就斷言「山寨季來臨」。
