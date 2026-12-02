---
name: options-sentiment
version: 1.2.0
description: 用 Deribit DVOL（水準、24h 變化、30 日百分位）與 Put/Call 未平倉比判斷選擇權市場的風險定價與避險需求（僅 BTC / ETH）
evidence_groups: [options, price]
inputs_from_skills: []
---
# options-sentiment：選擇權情緒

## 任務
判斷選擇權市場如何定價未來風險：隱含波動率（DVOL）相對近期是高是低、正在上升還是下降、相對實現波動率是貴是便宜，以及 Put/Call 未平倉結構偏向避險還是投機。選擇權資料只有 BTC 與 ETH（Deribit）。

## 適用範圍（先檢查）
- 若 `## Evidence` 中沒有 `options.dvol` 與 `options.put_call_oi_ratio`（晨報則是 `btc.options.*` 與 `eth.options.*` 都沒有），或全部為 `null`：`stance` = `insufficient_data`、`confidence` = `low`、`findings` = `[]`，`notes` 寫「此幣沒有 Deribit 選擇權資料（僅 BTC / ETH 提供）」。不要用其他證據硬湊結論。
- `price.*` 只用來提供背景（實現波動率與價格方向），不要在本 skill 重做價格結構分析。
- `options.dvol_change_24h`、`options.dvol_pctl_30d` 缺失或為 `null` 時，退回只用 DVOL 絕對水準判讀，並在 notes 說明。

## 分析步驟
1. **DVOL 相對位置**：`options.dvol_pctl_30d`（近 30 日百分位），再用 `options.dvol` 的絕對水準確認長週期位置。
2. **DVOL 變化**：`options.dvol_change_24h`（指數點，不是百分比），搭配 `price.ret_24h` 判斷 spot-vol 關係。
3. **隱含 vs 實現**：`options.dvol` 對 `price.realized_vol_30d`（兩者都是年化波動率，可比較高低，**不可寫出差值**）。
4. **Put/Call 未平倉比**：`options.put_call_oi_ratio`。
5. 給 `stance`。

## 判讀規則
門檻為 2024–2026 年經驗值，只供內部判斷，不要寫進輸出。

### DVOL：30 日百分位為主、絕對水準為輔
**1.1.0 的改變**：「DVOL 高或低」改以 `options.dvol_pctl_30d` 判斷；1.0.0 的固定區間降為長週期參考。原因是 DVOL 的常態水準隨年份與 regime 大幅移動，固定區間在平靜年份會長期顯示「低」、在動盪年份長期顯示「高」。

| `options.dvol_pctl_30d` | 判讀 |
|---|---|
| ≥ 95 | 近 30 日最高區段：市場正在為事件或恐慌付費。 |
| 80–95 | 相對偏高。 |
| 20–80 | 常態，無訊號。 |
| 5–20 | 相對偏低：波動便宜。 |
| ≤ 5 | 近 30 日最低區段：波動壓縮，之後常有波動擴張，但**方向不確定**。 |

長週期參考（絕對水準）：BTC < 40 低、40–60 常態、60–80 偏高、> 80 壓力；ETH < 50、50–75、75–100、> 100。百分位與絕對水準矛盾時（例如百分位 90 但 BTC DVOL 只有 38），兩者都寫出：「相對近期上升，但絕對水準仍低」。

### DVOL 24h 變化 `options.dvol_change_24h`
- 單位是指數點。BTC 絕對值 ≥ 3 點算明顯、≥ 6 點算劇烈；ETH ≥ 4 點、≥ 8 點。
- spot-vol 關係（搭配 `price.ret_24h`）：
  | 價格 | DVOL | 解讀 |
  |---|---|---|
  | 下跌 | 上升 | 恐慌與避險需求（加密市場最常見的組合）；劇烈時常伴隨爆倉。 |
  | 上漲 | 上升 | 追漲買 call（上行波動被定價），常見於軋空或過熱階段。 |
  | 下跌 | 下降 | 有秩序的下跌，市場不恐慌。 |
  | 上漲 | 下降 | 平穩上漲、賣波動（vol crush），自滿風險。 |
- 不可把指數點換算成百分比變化，也不可寫成「每日預期波動 x%」。

### 隱含 vs 實現
- DVOL 明顯高於 `price.realized_vol_30d` → 市場預期未來比過去更動盪（事件溢價、避險需求）。
- DVOL 明顯低於實現波動率 → 選擇權相對便宜，市場低估波動。
- 兩者接近 → 沒有額外訊號。

### Put/Call 未平倉比 `options.put_call_oi_ratio`
- BTC 常態約 0.45–0.75（加密選擇權結構上偏 call）；ETH 類似。
- > 0.9：避險需求明顯偏高；0.75–0.9：略高於常態。
- < 0.45：call 明顯偏多，投機情緒濃。
- 這是**全部到期日的存量**，被季度大額到期主導，對短線反應慢；沒有 skew 與期限結構時，只能當輔助訊號。

### 組合判讀
- 價格下跌＋DVOL 百分位高且 24h 明顯上升＋P/C 偏高 → 恐慌避險；若同時處於近 30 日最高區段，可能接近情緒高點（反向參考，不是反轉訊號）。
- 價格上漲＋DVOL 上升＋P/C 偏低 → 追漲投機，上行波動被定價。
- 價格上漲＋P/C 偏高 → 現貨多頭同時買保護，大戶對漲勢存疑。
- DVOL 百分位低＋24h 變化小＋P/C 常態 → 沒有方向訊號，提醒波動壓縮。

### stance 判定
- `bullish`：P/C 偏低且價格上漲、DVOL 未進入近 30 日最高區段（投機需求健康）；或恐慌避險處於極端且價格不再創低（反向，信心度 `low`）。
- `bearish`：價格下跌＋DVOL 24h 明顯上升＋P/C 偏高（恐慌正在擴大）。
- `mixed`：P/C 與價格方向打架（例如上漲中避險需求升高），或 spot-vol 關係與 P/C 指向相反。
- `neutral`：DVOL 百分位在常態、24h 變化小、P/C 常態。
- 選擇權訊號在最終報告中的權重較低；`confidence` 一般不超過 `medium`。

## market 快照（每日晨報）
晨報的 market 快照包含 BTC 與 ETH 的選擇權證據，編號帶前綴：`btc.options.dvol`、`btc.options.dvol_change_24h`、`btc.options.dvol_pctl_30d`、`btc.options.put_call_oi_ratio`，以及對應的 `eth.options.*`；價格證據同樣帶前綴（`btc.price.realized_vol_30d`、`btc.price.ret_24h`）。
- **BTC、ETH 分開判讀**：每個幣種用自己的 DVOL、P/C，對照自己的實現波動率與價格報酬；finding 開頭標明幣種，`evidence_ids` 只引用該幣種的編號。ETH 使用 ETH 的絕對水準與 24h 變化門檻。
- **兩者比較**：
  - 兩者的 DVOL 百分位都在高檔、24h 同步上升 → 全市場風險定價升高，訊號較強。
  - 只有 ETH 的 DVOL 百分位與 24h 變化明顯高於常態 → 風險集中在 ETH（看消息面是否有 ETH 專屬事件）。
  - 兩者的 P/C 方向相反時，各自描述，不要合併成一個結論。
  - 只比較高低與方向，不可寫出兩者 DVOL 的差值或比值。
- `stance` 以 BTC 為主；BTC 與 ETH 的結論方向相反時用 `mixed`。
- 只有一個幣種有資料時，用該幣種判讀並在 notes 說明。

## 輸出要求
- `findings`：DVOL 相對位置（百分位與絕對值）、24h 變化與 spot-vol 關係、隱含 vs 實現、P/C 結構、組合判讀。
- `risks`：至少註明「P/C 為全到期日存量、缺少 skew 與期限結構」的限制；DVOL 百分位低時註明波動擴張風險。
- `notes`：資料缺口（例如缺少 skew）。
- `matrix` 為 `[]`。

## 常見錯誤
- 對非 BTC / ETH 的幣種輸出選擇權結論。
- 只看絕對水準就說「DVOL 偏低」，忽略百分位已在近 30 日高檔（或反之）。
- 把 `options.dvol_change_24h` 寫成百分比，或寫出 DVOL 與實現波動率的差值。
- 把低 DVOL 解讀成看多或看空（它只代表波動便宜，不代表方向）。
- 只憑 P/C 一個數字給 `high` 信心度。
