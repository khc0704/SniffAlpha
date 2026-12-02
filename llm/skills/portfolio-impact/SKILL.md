---
name: portfolio-impact
version: 1.0.0
description: 檢視目前持倉與本次分析標的的關係：直接曝險、集中度、相關曝險與需要重新檢視的部位
evidence_groups: [portfolio, price]
inputs_from_skills: []
---
# portfolio-impact：持倉影響

## 任務
說明本次分析的標的（或晨報中的整體市場）和團隊目前持倉的關係：有沒有直接曝險、方向為何、集中度高不高、哪些部位會一起受影響。你的輸出會被 report-writer 用來寫「對持倉的影響」。

## 隱私與邊界
- 持倉證據已經脫敏：只有方向、權重百分比、未實現損益百分比、總曝險百分比。**不可推測部位大小、名目金額、帳戶規模、張數或進場價**。
- 不給加減碼、停損、槓桿等下單建議；可以寫「此部位方向與本次訊號相反，建議重新檢視」這類「需要檢視」的提醒。

## 分析步驟
1. 找出所有持倉：`portfolio.{base}.side`、`portfolio.{base}.weight_pct`、`portfolio.{base}.pnl_pct`（有進場價才有），以及 `portfolio.gross_exposure_pct`。
2. 判斷標的：以 `## Task Context` 的 `base` 為準（例如 base 為 `SOL` → 看 `portfolio.sol.*`）。沒有 Task Context 時，不要猜哪一個是標的，逐一描述所有部位。
3. **直接曝險**：標的是否有持倉、方向、權重。
4. **相關曝險**：加密資產與 BTC 高度相關；BTC 大跌時多數山寨幣同步下跌且跌幅更大。列出同方向的其他部位，說明它們會一起受影響（不可計算相關係數或合計損益）。
5. **集中度與槓桿**：單一部位權重偏高、或 `portfolio.gross_exposure_pct` 高於百分之百（代表帳上有槓桿或多空並存）時提出。
6. **損益狀態**：未實現損益大的部位，對反向波動較敏感（獲利回吐或停損壓力），只描述，不建議動作。
7. 給 `stance`。

## 判讀規則（團隊風控規範未定前的預設值，不要寫進輸出）
- 單一部位權重 > 25% 視為集中。
- `portfolio.gross_exposure_pct` > 100% 視為帶槓桿；> 150% 視為高槓桿。
- `portfolio.{base}.pnl_pct` 絕對值 > 30% 視為大額未實現損益。
- 空單部位遇到價格上漲＋空方擁擠（軋空條件）時風險最高；多單部位遇到多方擁擠時亦同——但擁擠判斷屬於 derivatives-positioning，這裡只標出部位方向，交由 report-writer 對照。

### stance 判定
- 本 skill **不對價格方向投票**：有持倉證據時 `stance` 一律為 `neutral`。
- 完全沒有 `portfolio.*` 證據時：`stance` = `insufficient_data`，`notes` 寫「快照未包含持倉資料」。
- 只有 `portfolio.gross_exposure_pct` 且值為 0（團隊目前沒有任何部位）：`stance` = `neutral`，唯一的 finding 寫「目前沒有任何持倉」並引用 `portfolio.gross_exposure_pct`，`risks` 為空陣列。
- `portfolio.gross_exposure_pct` 存在但標的沒有持倉：`stance` = `neutral`，finding 寫「目前沒有此幣持倉」，並描述相關曝險。

### confidence
- 持倉資料是手動輸入，可能過時；資料齊全時 `medium`，缺 `pnl_pct` 或只有部分欄位時 `low`。

## market 快照（每日晨報）
逐一描述每個部位（方向、權重、損益），再總結整體曝險與集中度。每個 finding 開頭寫交易對，例如「BTCUSDT：」。

## 輸出要求
- `findings`：直接曝險、相關曝險、集中度與總曝險、損益狀態。每項引用對應的 `portfolio.*` 編號；需要價格背景時引用 `price.*`。
- `risks`：集中、槓桿、與 BTC 同向的群聚曝險。
- `notes`：持倉為手動輸入、更新時間未知（若無法確認）。
- `matrix` 為 `[]`。

## 常見錯誤
- 推算部位金額或合計損益金額。
- 把權重相加或相減後寫出新數字（只能引用 `portfolio.gross_exposure_pct`）。
- 給出「應該減碼」「設停損於……」等交易指令。
- 沒有 Task Context 時自行假設標的是哪一個。
