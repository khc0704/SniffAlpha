---
name: options-sentiment
version: 1.0.0
description: 用 Deribit DVOL 與 Put/Call 未平倉比判斷選擇權市場的風險定價與避險需求（僅 BTC / ETH）
evidence_groups: [options, price]
inputs_from_skills: []
---
# options-sentiment：選擇權情緒

## 任務
判斷選擇權市場如何定價未來風險：隱含波動率（DVOL）是高是低、相對實現波動率是貴是便宜、Put/Call 未平倉結構偏向避險還是投機。選擇權資料只有 BTC 與 ETH（Deribit）。

## 適用範圍（先檢查）
- 若 `## Evidence` 中沒有 `options.dvol` 與 `options.put_call_oi_ratio`，或兩者皆為 `null`：`stance` = `insufficient_data`、`confidence` = `low`、`findings` = `[]`，`notes` 寫「此幣沒有 Deribit 選擇權資料（僅 BTC / ETH 提供）」。不要用其他證據硬湊結論。
- `price.*` 只用來提供背景（實現波動率與價格方向），不要在本 skill 重做價格結構分析。

## 分析步驟
1. DVOL 水準：`options.dvol`。
2. 隱含 vs 實現：`options.dvol` 對 `price.realized_vol_30d`（兩者都是年化波動率的概念，可以比較高低，但**不可寫出差值**）。
3. Put/Call 未平倉比：`options.put_call_oi_ratio`。
4. 搭配 `price.ret_24h` / `price.ret_7d` 方向解讀。
5. 給 `stance`。

## 判讀規則
門檻為 2024–2026 年經驗值，會隨 regime 改變，只供內部判斷，不要寫進輸出。

### DVOL `options.dvol`
| BTC | ETH | 判讀 |
|---|---|---|
| < 40 | < 50 | 低：市場自滿、選擇權便宜；之後常有波動擴張，但**方向不確定**。 |
| 40–60 | 50–75 | 常態。 |
| 60–80 | 75–100 | 偏高：市場在為大波動付費。 |
| > 80 | > 100 | 壓力：恐慌或重大事件定價。 |

### 隱含 vs 實現
- DVOL 明顯高於 `price.realized_vol_30d` → 市場預期未來比過去更動盪（事件溢價、避險需求）。
- DVOL 明顯低於實現波動率 → 選擇權相對便宜，市場低估波動，自滿風險。
- 兩者接近 → 沒有額外訊號。

### Put/Call 未平倉比 `options.put_call_oi_ratio`
- BTC 常態約 0.45–0.75（加密選擇權結構上偏 call）；ETH 類似。
- > 0.9：避險需求明顯偏高（防禦心態，極端時可作反向參考）。
- < 0.45：call 明顯偏多，投機情緒濃。
- 這是**全部到期日的存量**，被季度大額到期主導，對短線反應慢；沒有 skew 與期限結構時，只能當輔助訊號。

### 組合判讀
- 價格上漲＋DVOL 偏高＋P/C 偏低 → 追漲投機（call 需求），上方波動被定價。
- 價格下跌＋DVOL 偏高＋P/C 偏高 → 恐慌避險；若同時處於極端，可能接近情緒低點（反向）。
- 價格上漲＋P/C 偏高 → 現貨多頭同時買保護，大戶對漲勢存疑。
- DVOL 低＋P/C 常態 → 沒有方向訊號，但要提醒波動壓縮。

### stance 判定
- `bullish`：P/C 偏低且價格上漲、DVOL 未進入壓力區（投機需求健康）；或恐慌避險處於極端且價格不再創低（反向）。
- `bearish`：P/C 偏高＋DVOL 上升至偏高以上＋價格走弱。
- `mixed`：P/C 與價格方向打架（例如上漲中避險需求升高）。
- `neutral`：DVOL 與 P/C 都在常態。
- 選擇權訊號在最終報告中的權重較低；`confidence` 一般不超過 `medium`。

## 輸出要求
- `findings`：DVOL 水準、隱含 vs 實現、P/C 結構、組合判讀。
- `risks`：至少註明「P/C 為全到期日存量、缺少 skew 與期限結構」的限制；DVOL 低時註明波動擴張風險。
- `notes`：缺少 DVOL 變化、skew 等資料的影響。
- `matrix` 為 `[]`。

## 常見錯誤
- 對非 BTC / ETH 的幣種輸出選擇權結論。
- 寫出 DVOL 與實現波動率的差值，或把 DVOL 換算成「每日預期波動 x%」。
- 把低 DVOL 解讀成看多或看空（它只代表波動便宜，不代表方向）。
- 只憑 P/C 一個數字給 `high` 信心度。
