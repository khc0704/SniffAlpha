---
version: alpha
name: SniffAlpha-neon-terminal
description: "SniffAlpha 是加密基金內部使用的投資研究前台。視覺語言稱為「Neon Terminal」：近乎全黑的藍紫色底，霓虹青色是主要互動色，霓虹洋紅與電光紫是強調色；資料以等寬字體呈現，面板用切角幾何與 HUD 角框，加上極淡的掃描線與網格。它應該像一台高密度、可長時間盯盤的交易終端，而不是一張遊戲海報：氛圍來自少量、精準的霓虹光，可讀性永遠優先。"
colors:
  primary: "#00F0FF"
  on-primary: "#04030A"
  primary-dim: "#0A7C88"
  accent-magenta: "#FF2BD6"
  accent-violet: "#8B5CFF"
  accent-yellow: "#FFE53B"
  canvas: "#07060D"
  surface-1: "#0E0D1A"
  surface-2: "#15132A"
  surface-3: "#1D1A38"
  hairline: "#2A2550"
  hairline-strong: "#3D3675"
  ink: "#E6F1FF"
  ink-muted: "#8B93B8"
  ink-faint: "#5B6185"
  market-up: "#00FF9C"
  market-down: "#FF3B6B"
  semantic-success: "#00FF9C"
  semantic-warning: "#FFB020"
  semantic-danger: "#FF5A36"
  semantic-info: "#00F0FF"
  chart-1: "#00F0FF"
  chart-2: "#FF2BD6"
  chart-3: "#FFE53B"
  chart-4: "#8B5CFF"
  chart-5: "#FF8A3D"
  chart-6: "#7CFFCB"
typography:
  display-xl:
    fontFamily: Orbitron
    fontSize: 48px
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: 2px
  display-lg:
    fontFamily: Orbitron
    fontSize: 32px
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: 1.5px
  headline:
    fontFamily: Chakra Petch
    fontSize: 24px
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: 0.5px
  title:
    fontFamily: Chakra Petch
    fontSize: 18px
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: 0.5px
  label:
    fontFamily: Chakra Petch
    fontSize: 12px
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: 1.5px
  body-lg:
    fontFamily: Noto Sans TC
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.7
    letterSpacing: 0px
  body:
    fontFamily: Noto Sans TC
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.65
    letterSpacing: 0px
  body-sm:
    fontFamily: Noto Sans TC
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.55
    letterSpacing: 0px
  caption:
    fontFamily: Noto Sans TC
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: 0.2px
  data-xl:
    fontFamily: JetBrains Mono
    fontSize: 28px
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: -0.5px
    fontFeature: tnum
  data:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: 0px
    fontFeature: tnum
  data-sm:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: 0px
    fontFeature: tnum
  button:
    fontFamily: Chakra Petch
    fontSize: 14px
    fontWeight: 600
    lineHeight: 1
    letterSpacing: 1px
  code:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
rounded:
  none: 0px
  xs: 2px
  sm: 4px
  md: 6px
  pill: 9999px
chamfer:
  sm: 6px
  md: 10px
  lg: 16px
spacing:
  hair: 1px
  xxs: 2px
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  xxl: 32px
  section: 48px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    chamfer: "{chamfer.sm}"
    padding: 10px 18px
    height: 36px
  button-primary-hover:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    chamfer: "{chamfer.sm}"
    glow: "{colors.primary}"
  button-secondary:
    backgroundColor: transparent
    textColor: "{colors.primary}"
    borderColor: "{colors.primary-dim}"
    typography: "{typography.button}"
    chamfer: "{chamfer.sm}"
    padding: 10px 18px
    height: 36px
  button-ghost:
    backgroundColor: transparent
    textColor: "{colors.ink-muted}"
    typography: "{typography.button}"
    rounded: "{rounded.xs}"
    padding: 8px 12px
  button-danger:
    backgroundColor: transparent
    textColor: "{colors.semantic-danger}"
    borderColor: "{colors.semantic-danger}"
    typography: "{typography.button}"
    chamfer: "{chamfer.sm}"
    padding: 10px 18px
  input:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    borderColor: "{colors.hairline-strong}"
    typography: "{typography.data}"
    rounded: "{rounded.xs}"
    padding: 8px 12px
    height: 36px
  input-focused:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.ink}"
    borderColor: "{colors.primary}"
    glow: "{colors.primary}"
  panel:
    backgroundColor: "{colors.surface-1}"
    borderColor: "{colors.hairline}"
    chamfer: "{chamfer.md}"
    padding: 16px
  panel-raised:
    backgroundColor: "{colors.surface-2}"
    borderColor: "{colors.hairline-strong}"
    chamfer: "{chamfer.md}"
    padding: 16px
  stat-tile:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    labelTypography: "{typography.label}"
    valueTypography: "{typography.data-xl}"
    chamfer: "{chamfer.sm}"
    padding: 12px 16px
  nav-item:
    backgroundColor: transparent
    textColor: "{colors.ink-muted}"
    typography: "{typography.button}"
    padding: 10px 16px
  nav-item-active:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.primary}"
    indicatorColor: "{colors.primary}"
    typography: "{typography.button}"
  table-header:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink-muted}"
    typography: "{typography.label}"
    height: 32px
  table-row:
    backgroundColor: transparent
    textColor: "{colors.ink}"
    borderColor: "{colors.hairline}"
    typography: "{typography.data}"
    height: 40px
  table-row-hover:
    backgroundColor: "{colors.surface-2}"
  badge-bullish:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.market-up}"
    borderColor: "{colors.market-up}"
    typography: "{typography.label}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  badge-bearish:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.market-down}"
    borderColor: "{colors.market-down}"
    typography: "{typography.label}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  badge-neutral:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.accent-yellow}"
    borderColor: "{colors.accent-yellow}"
    typography: "{typography.label}"
    rounded: "{rounded.xs}"
    padding: 2px 8px
  badge-confidence-high:
    textColor: "{colors.primary}"
    borderColor: "{colors.primary}"
    typography: "{typography.label}"
  badge-confidence-medium:
    textColor: "{colors.accent-violet}"
    borderColor: "{colors.accent-violet}"
    typography: "{typography.label}"
  badge-confidence-low:
    textColor: "{colors.ink-muted}"
    borderColor: "{colors.hairline-strong}"
    typography: "{typography.label}"
  evidence-chip:
    backgroundColor: "{colors.surface-3}"
    textColor: "{colors.primary}"
    typography: "{typography.data-sm}"
    rounded: "{rounded.xs}"
    padding: 1px 6px
  ticker-chip:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink}"
    borderColor: "{colors.hairline}"
    typography: "{typography.data-sm}"
    rounded: "{rounded.xs}"
    padding: 4px 8px
  toast:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink}"
    borderColor: "{colors.hairline-strong}"
    typography: "{typography.body-sm}"
    chamfer: "{chamfer.sm}"
    padding: 12px 16px
  status-bar:
    backgroundColor: "{colors.surface-1}"
    textColor: "{colors.ink-muted}"
    borderColor: "{colors.hairline}"
    typography: "{typography.data-sm}"
    height: 32px
---

## Overview

SniffAlpha 是公司內部給 quant trader 與研究員使用的加密貨幣投資研究前台：觀察清單即時看板、單幣數據快照、LLM 研究報告、事件雷達與訊號計分板。使用者每天會長時間盯著它，所以這套設計的第一原則是**資料可讀性優先**，第二原則才是**賽博朋克氛圍**。

視覺語言叫 **Neon Terminal（霓虹終端）**。底色是近乎全黑、帶一點藍紫的 `{colors.canvas}`，面板用 `{colors.surface-1}` 到 `{colors.surface-3}` 三層逐漸提亮。唯一的主要互動色是霓虹青 `{colors.primary}`，洋紅 `{colors.accent-magenta}` 與電光紫 `{colors.accent-violet}` 只做強調與品牌點綴。所有價格、數字、證據編號一律用等寬字體 `{typography.data}`，並開啟等寬數字（`tnum`），讓欄位對齊、跳動時不晃。

氛圍來自四個「簽名元素」，並且都要克制使用：切角幾何（chamfer）、HUD 角框、極淡的掃描線與網格背景、以及只出現在焦點與即時狀態上的霓虹光暈（glow）。

**Key Characteristics:**
- 深色唯一主題：近黑藍紫底 `{colors.canvas}`，沒有淺色模式。
- 單一主互動色：霓虹青 `{colors.primary}` 用於主按鈕、焦點、選中狀態、連結。
- 市場語意色固定：上漲／看多 `{colors.market-up}`，下跌／看空 `{colors.market-down}`，且必須同時搭配 ▲▼ 符號或文字，不能只靠顏色。
- 數字全部等寬：`{typography.data}`、`{typography.data-xl}`，開 `tnum`。
- 切角面板：面板與主按鈕用 `clip-path` 切掉右上與左下角，取代圓角。
- 終端式標籤：區塊標題前綴 `//`，狀態用方括號，例如 `[LIVE]`、`[STALE]`、`[MOCK]`。
- 光暈只給「活著的東西」：焦點、即時資料、正在生成的報告；靜態內容不發光。

## Colors

> Source: 原創調色盤。對比度以 `{colors.canvas}` 為底計算，正文色均達 WCAG AA（4.5:1）以上。

### Brand & Accent
- **Neon Cyan** ({colors.primary}): 唯一主互動色。主按鈕底色、焦點環、選中的導覽項目、連結、證據編號、高信心度徽章。
- **On Primary** ({colors.on-primary}): 放在霓虹青底上的文字顏色，幾乎全黑。
- **Cyan Dim** ({colors.primary-dim}): 次要按鈕的邊框、未選中但可互動的輪廓線。
- **Neon Magenta** ({colors.accent-magenta}): 品牌點綴：Logo 的第二色、報告中的「反方論點」區塊標記、AI 生成中的掃描動畫。不可用於大面積底色。
- **Electric Violet** ({colors.accent-violet}): 中信心度徽章、次要強調、圖表第四序列。
- **Acid Yellow** ({colors.accent-yellow}): 中性訊號、需要注意但不是錯誤的提示（例如資料延遲 `[STALE]`）。

### Surface
- **Canvas** ({colors.canvas}): 頁面底色，近黑帶藍紫。
- **Surface 1** ({colors.surface-1}): 一般面板、側邊導覽列、狀態列。
- **Surface 2** ({colors.surface-2}): 浮起的面板、表頭、hover 列、選中的導覽項目。
- **Surface 3** ({colors.surface-3}): 最高層：證據標籤底色、下拉選單、tooltip。
- **Hairline** ({colors.hairline}): 預設的 1px 分隔線與面板邊框。
- **Hairline Strong** ({colors.hairline-strong}): 輸入框邊框、浮起面板的邊框。

### Text
- **Ink** ({colors.ink}): 主要文字，偏冷的白。
- **Ink Muted** ({colors.ink-muted}): 次要文字、表頭、說明文字、時間戳。對比約 6.5:1。
- **Ink Faint** ({colors.ink-faint}): 只用於停用狀態、裝飾性文字與佔位字。對比不足 4.5:1，**不可用於需要閱讀的內容**。

### Semantic
- **Market Up** ({colors.market-up}): 上漲、看多、多單、正報酬。
- **Market Down** ({colors.market-down}): 下跌、看空、空單、負報酬。
- **Success** ({colors.semantic-success}): 操作成功、資料健康 `[LIVE]`。
- **Warning** ({colors.semantic-warning}): 資料延遲、速率限制、需要人工確認。
- **Danger** ({colors.semantic-danger}): 系統錯誤、驗證失敗、刪除。刻意使用偏橘的紅，和 `{colors.market-down}` 區分「系統出錯」與「價格下跌」。
- **Info** ({colors.semantic-info}): 一般資訊提示，與主色相同。

> 漲跌色慣例：預設採用加密市場的國際慣例（綠漲紅跌）。未來接入台股時，提供使用者偏好設定切換為「紅漲綠跌」，實作時只交換 `market-up` 與 `market-down` 兩個 CSS 變數，元件不得寫死顏色。

### Data Visualization
- 序列色依序使用 `{colors.chart-1}` 到 `{colors.chart-6}`。同一張圖最多 4 條序列；超過時改用小倍數圖（small multiples）。
- K 線：上漲實體 `{colors.market-up}`，下跌實體 `{colors.market-down}`，影線同色、透明度 80%。
- 成交量柱：沿用 K 線漲跌色，透明度 35%。
- 格線用 `{colors.hairline}`，十字游標用 `{colors.primary-dim}` 虛線，座標軸文字用 `{typography.data-sm}` + `{colors.ink-muted}`。
- 圖表背景透明，直接坐在面板 `{colors.surface-1}` 上。

### Signature Glow
- **Neon glow**：`0 0 0 1px {colors.primary}, 0 0 12px rgba(0,240,255,0.35)`。只給焦點、即時狀態指示燈、主按鈕 hover。
- **Magenta glow**：`0 0 12px rgba(255,43,214,0.35)`。只給 AI 正在生成的報告卡片。
- **Brand gradient**：`linear-gradient(90deg, {colors.primary} 0%, {colors.accent-violet} 50%, {colors.accent-magenta} 100%)`。只用於 Logo 字標、頁首 2px 頂線、報告生成進度條。

## Typography

### Font Family
- **Orbitron** — 品牌字標與 `display-*` 大標，只用大寫拉丁字母。Fallback：`Chakra Petch, sans-serif`。
- **Chakra Petch** — 介面標題、導覽、按鈕、標籤（label）。帶科技感但可讀。Fallback：`Noto Sans TC, sans-serif`。
- **Noto Sans TC** — 所有繁體中文與長篇內文（報告正文、說明文字）。Fallback：`PingFang TC, Microsoft JhengHei, sans-serif`。
- **JetBrains Mono** — 價格、數字、交易對、證據編號、程式碼。一律開啟 `font-variant-numeric: tabular-nums`。Fallback：`ui-monospace, SFMono-Regular, monospace`。

### Hierarchy

| Token | Size | Weight | Line Height | Letter Spacing | Use |
|---|---|---|---|---|---|
| `{typography.display-xl}` | 48px | 700 | 1.05 | 2px | 登入頁品牌大標 |
| `{typography.display-lg}` | 32px | 700 | 1.1 | 1.5px | 頁面主標（拉丁大寫，例如 `MARKET BOARD`） |
| `{typography.headline}` | 24px | 600 | 1.25 | 0.5px | 區塊標題、報告標題 |
| `{typography.title}` | 18px | 600 | 1.3 | 0.5px | 面板標題、卡片標題 |
| `{typography.label}` | 12px | 600 | 1.2 | 1.5px | 大寫標籤、表頭、徽章、`// SECTION` 前綴 |
| `{typography.body-lg}` | 16px | 400 | 1.7 | 0 | 報告正文 |
| `{typography.body}` | 14px | 400 | 1.65 | 0 | 一般介面文字 |
| `{typography.body-sm}` | 13px | 400 | 1.55 | 0 | 次要說明、toast |
| `{typography.caption}` | 12px | 400 | 1.4 | 0.2px | 時間戳、資料來源註記 |
| `{typography.data-xl}` | 28px | 600 | 1.1 | -0.5px | 數據磚的主數值（價格、漲跌幅） |
| `{typography.data}` | 14px | 500 | 1.4 | 0 | 表格數字、輸入框 |
| `{typography.data-sm}` | 12px | 500 | 1.3 | 0 | 證據編號、圖表座標、狀態列 |
| `{typography.button}` | 14px | 600 | 1 | 1px | 按鈕（拉丁字大寫，中文正常） |
| `{typography.code}` | 13px | 400 | 1.5 | 0 | JSON、prompt、程式碼片段 |

### Principles
- **數字永遠等寬**：任何會變動或需要對齊的數字都用 `data-*` 字級，並開 `tnum`。
- **中文不加字距**：`letterSpacing` 只對拉丁大寫標籤生效；中文字串套用 label 時，字距歸零。
- **大寫只給拉丁字**：`display-*`、`label`、`button` 的大寫轉換（`text-transform: uppercase`）不影響中文。
- **報告正文要寬鬆**：報告閱讀頁正文用 `{typography.body-lg}`，行寬上限 72 個全形字。
- **正負號明示**：漲跌幅一律帶 `+` / `−` 號與 ▲▼ 符號，例如 `▲ +2.41%`。

### Note on Font Substitutes
四套字體全部透過 npm 的 `@fontsource/*` 套件自帶，不依賴 Google Fonts CDN（沙盒與公司內網都可能無法連外）。Noto Sans TC 只載入 400 / 500 / 700 三個字重以控制體積。

## Layout

### Spacing System
- 基本單位 4px。Token：`hair` 1 · `xxs` 2 · `xs` 4 · `sm` 8 · `md` 12 · `lg` 16 · `xl` 24 · `xxl` 32 · `section` 48。
- 面板內距 `{spacing.lg}`；面板之間間距 `{spacing.lg}`；表格儲存格左右內距 `{spacing.md}`。
- 頁面區塊之間用 `{spacing.xl}` 到 `{spacing.section}`。

### Grid & Container
- **App Shell**：左側導覽列 240px（可收合為 64px 圖示列）＋ 頂部狀態列 32px ＋ 主內容區。
- **狀態列**固定顯示：資料健康燈 `[LIVE]` / `[STALE]` / `[MOCK]`、UTC 時間、台北時間、目前 LLM 供應商、登入使用者。
- 主內容區流體寬度，內距 `{spacing.xl}`；超寬螢幕（≥1920px）內容最大寬度 1680px 置中。
- 看板與數據頁使用 12 欄網格，欄距 `{spacing.lg}`。報告閱讀頁使用「正文 8 欄 ＋ 證據側欄 4 欄」。

### Density Philosophy
- **密，但要能呼吸**：交易員需要一眼看到很多數字，表格列高 40px、表頭 32px；但每個面板只回答一個問題。
- **分組靠細線與底色，不靠留白**：同組資料用 `{colors.hairline}` 分隔，不同組用面板區隔。
- **最重要的數字最大**：一個面板最多一個 `{typography.data-xl}` 主數值。

## Elevation & Depth

| Level | Treatment | Use |
|---|---|---|
| 0 | 無邊框，直接在 `{colors.canvas}` | 頁面背景、網格背景層 |
| 1 | `{colors.surface-1}` ＋ 1px `{colors.hairline}` 邊框 | 一般面板、導覽列、狀態列 |
| 2 | `{colors.surface-2}` ＋ 1px `{colors.hairline-strong}` 邊框 | 浮起面板、hover 列、表頭 |
| 3 | `{colors.surface-3}` ＋ 1px `{colors.hairline-strong}` ＋ `0 8px 24px rgba(0,0,0,0.6)` | 下拉選單、tooltip、對話框 |
| Glow | Level 1–3 ＋ `0 0 0 1px {colors.primary}, 0 0 12px rgba(0,240,255,0.35)` | 焦點、即時狀態、主按鈕 hover |

### Decorative Depth
- **網格背景**：`{colors.canvas}` 上疊 40px 間距的網格線，顏色 `rgba(0,240,255,0.04)`，只出現在 Level 0。
- **掃描線**：全頁疊一層 `repeating-linear-gradient(0deg, rgba(255,255,255,0.015) 0 1px, transparent 1px 3px)`，`pointer-events: none`。肉眼應該「幾乎看不到」。
- **HUD 角框**：重點面板（報告結論、數據磚）四角加 8px 長、1px 粗的 `{colors.primary-dim}` 角括線，取代完整邊框的強調。
- **頂部品牌線**：App Shell 最上方 2px 的 brand gradient。

## Shapes

### Border Radius Scale

| Token | Value | Use |
|---|---|---|
| `{rounded.none}` | 0px | 表格、狀態列、導覽列 |
| `{rounded.xs}` | 2px | 輸入框、徽章、證據標籤、ticker chip |
| `{rounded.sm}` | 4px | 下拉選單、tooltip |
| `{rounded.md}` | 6px | 對話框 |
| `{rounded.pill}` | 9999px | 只給狀態指示燈（圓點） |

### Chamfer Geometry
- 切角取代圓角，作為面板與主要按鈕的簽名形狀。用 `clip-path` 切掉**右上角與左下角**：
  `clip-path: polygon(0 0, calc(100% - var(--chamfer)) 0, 100% var(--chamfer), 100% 100%, var(--chamfer) 100%, 0 calc(100% - var(--chamfer)));`
- 尺寸：`{chamfer.sm}` 6px（按鈕、數據磚、toast）、`{chamfer.md}` 10px（面板）、`{chamfer.lg}` 16px（登入卡、報告結論卡）。
- `clip-path` 會切掉 `border`，所以切角元件的邊框改用「外層 1px 底色 ＋ 內層同樣切角」的雙層結構，或用 `drop-shadow` 濾鏡。
- 輸入框、表格、徽章**不切角**，保持可預期的矩形。

## Components

### Buttons
**`button-primary`** — 霓虹青實心切角按鈕。每個畫面最多一個，例如「產生報告」「登入」。
- Background `{colors.primary}`，text `{colors.on-primary}`，type `{typography.button}`，padding 10px 18px，height 36px，chamfer `{chamfer.sm}`。
- Hover：加上 neon glow。Active：亮度 90%。Disabled：底色 `{colors.surface-3}`，文字 `{colors.ink-faint}`，無光暈。
- Loading：文字換成 `PROCESSING…`，左側 12px 旋轉方塊。

**`button-secondary`** — 霓虹青外框切角按鈕，次要動作。
- Background transparent，text `{colors.primary}`，border 1px `{colors.primary-dim}`，chamfer `{chamfer.sm}`。Hover 時邊框變 `{colors.primary}`。

**`button-ghost`** — 無框文字按鈕，用於表格列內操作、工具列。
- Text `{colors.ink-muted}`，hover 時文字 `{colors.ink}`、底色 `{colors.surface-2}`。

**`button-danger`** — 刪除、撤銷權限。Text 與 border `{colors.semantic-danger}`，必須搭配確認對話框。

### Inputs & Forms
**`input`** — 黑底細框輸入框，文字用等寬字體。
- Background `{colors.canvas}`，border 1px `{colors.hairline-strong}`，text `{colors.ink}`，type `{typography.data}`，height 36px，rounded `{rounded.xs}`。
- Focus（`input-focused`）：邊框 `{colors.primary}` ＋ neon glow。Error：邊框 `{colors.semantic-danger}`，下方 `{typography.caption}` 錯誤訊息。
- Label 在輸入框上方，用 `{typography.label}` ＋ `{colors.ink-muted}`。
- 機密欄位（API key）：存檔後只顯示 `••••••••ab12`（末四碼），永遠不回填完整值。

### Panels & Cards
**`panel`** — 基本容器。Background `{colors.surface-1}`，1px `{colors.hairline}` 邊框，chamfer `{chamfer.md}`，padding 16px。
- 標題列：左側 `{typography.label}` 的 `// PANEL_NAME`，右側放狀態或動作。

**`panel-raised`** — 浮起面板：`{colors.surface-2}` ＋ `{colors.hairline-strong}`。用於報告結論、對話框內容。

**`stat-tile`** — 數據磚。上方 `{typography.label}` 標籤，中間 `{typography.data-xl}` 主數值，下方 `{typography.data-sm}` 變化量（帶 ▲▼ 與漲跌色）。四角 HUD 角框。

### Data Display
**`table`** — 表頭 `table-header`（`{colors.surface-2}`、`{typography.label}`、32px），列 `table-row`（40px、`{typography.data}`、底線 `{colors.hairline}`），hover `table-row-hover`。
- 數字欄靠右對齊；文字欄靠左；漲跌欄帶顏色與 ▲▼。
- 價格更新時，該格底色閃 `market-up` 或 `market-down` 的 15% 透明度，600ms 淡出。

**`ticker-chip`** — 交易對小標籤，例如 `BTCUSDT`。等寬字、`{rounded.xs}`、1px `{colors.hairline}`。

**`evidence-chip`** — 報告中的證據編號，例如 `deriv.funding_8h`。`{colors.surface-3}` 底、`{colors.primary}` 字、`{typography.data-sm}`。Hover 顯示 tooltip：數值、單位、來源、資料時間。點擊時捲動到右側證據欄對應列並高亮。

### Badges & Signals
- **`badge-bullish` / `badge-bearish` / `badge-neutral`** — 方向徽章，文字固定為 `▲ 看多`、`▼ 看空`、`◆ 中性`。
- **`badge-confidence-high` / `-medium` / `-low`** — 信心度徽章，文字 `HIGH` / `MED` / `LOW`，外框與文字同色。
- **角色徽章 `RoleBadge`** — badge 形狀：`ADMIN 管理員` 用 `{colors.accent-violet}`；`TRADER 交易員` 用 `{colors.ink}` 字＋`{colors.hairline-strong}` 框；`RESEARCHER 研究員` 用 `{colors.ink-muted}`。
- **狀態燈** — 8px 圓點：`[LIVE]` `{colors.semantic-success}` 加呼吸光暈；`[STALE]` `{colors.accent-yellow}`；`[ERROR]` `{colors.semantic-danger}`；`[MOCK]` `{colors.accent-magenta}`（表示目前使用假模型或假資料）。

### Report Viewer
- **結論卡**：`panel-raised`，chamfer `{chamfer.lg}`，HUD 角框。內含方向徽章、信心度徽章、一句話結論（`{typography.headline}`）、時間範圍。
- **區塊順序**：結論摘要 → 關鍵證據 → 交叉驗證矩陣 → 反方論點 → 情境與觸發條件 → 失效條件 → 對持倉的影響 → 資料時間與模型資訊。
- **反方論點區塊**左側 2px `{colors.accent-magenta}` 直線標記。
- **交叉驗證矩陣**：表格，每列一個訊號，欄位為「訊號 / 方向 / 是否印證 / 證據」，印證用 `✓`（`{colors.market-up}`），矛盾用 `✕`（`{colors.market-down}`），中性用 `—`。
- **右側證據欄**：列出本報告引用的所有證據（編號、數值、來源、時間）。
- **驗證狀態**：報告頂部顯示自動檢查結果，例如 `[VALIDATED] 23/23 numbers traced`；未通過時用 `{colors.semantic-warning}` 標出未追溯到的數字。警告（`方向疑慮`、`數字僅見於新聞標題`）也用 `{colors.semantic-warning}` 列出，但不改變 PASSED / FAILED。
- **生成中**：卡片 magenta glow ＋ 頂部 brand gradient 進度條 ＋ 終端風格的步驟日誌（`> running skill: derivatives-positioning … OK`）。
- **回饋列**：報告底部三個 `button-secondary`：`有用`、`沒用`、`已採用`。

### Scoreboard
- **頁首數據磚**：`stat-tile` ×4：已到期命中率（`hits / matured`）、暫時命中率（標 `PROVISIONAL`，`{colors.accent-yellow}` label）、方向性報告數、已到期數。命中率用 `{typography.data-xl}`，分母小於 5 時旁邊加 `{typography.caption}`「樣本不足」並把數字降為 `{colors.ink-muted}`。
- **分組表**：依信心度（HIGH / MED / LOW）與供應商各一張小表，欄位：方向性、已到期、命中、命中率。
- **明細表**：交易對（`ticker-chip`）、方向徽章、信心度徽章、時間尺度、報告時價格、現價、報告後漲跌（`▲▼` ＋ market 色）、狀態（`MATURED` 用 `{colors.ink}`；未到期用 `PROVISIONAL` `{colors.accent-yellow}` 並顯示剩餘時間）、命中（`✓` `{colors.market-up}` / `✕` `{colors.market-down}` / `—` `{colors.ink-faint}`）。整列可點開報告。mock 報告加 `[MOCK]` 標籤。
- **到期定格（v1）**：已到期且定格的項目在狀態旁加 `[FROZEN]`（`{colors.primary}`），價格欄主值顯示「定格價」、現價降為小字；已到期但尚未定格加 `[PENDING]`（`{colors.accent-yellow}`，需要注意但不是錯誤），tooltip「到期 K 線尚未收盤或抓取失敗，暫用現價」；未到期顯示「到期 {TPE 時間}」。表格下方有圖例說明兩個標籤，供觸控裝置閱讀。
- 篩選：天數（7 / 30 / 90）、交易對、供應商、是否包含 mock（預設包含，因為目前只有 mock）。
- 頁面說明文字固定：「命中只看方向與事後漲跌，不代表報酬或策略績效；樣本少時不具統計意義。」

### Radar
- **看板頂部「RADAR 事件雷達」面板**（位於數據磚與觀察清單之間）：每個事件一列：severity 標籤（`HIGH` `{colors.semantic-danger}`、`MED` `{colors.accent-yellow}`、`LOW` `{colors.ink-muted}`，皆為外框 badge）、交易對 `ticker-chip`（市場層級事件顯示 `MARKET`）、標題（`{typography.body}`）、detail（`{typography.body-sm}` `{colors.ink-muted}`）、`direction_hint` 用小型方向徽章（null 時不顯示）、證據標籤（`evidence-chip`，hover 顯示值）。整列可點進單幣頁。
- 市場層級事件（`stablecoin_depeg`、`exchange_hack`）不可點擊。`direction_hint` 一律顯示為「風險方向：偏多／偏空／中性」。沒有事件時顯示 `// ALL CLEAR — 觀察清單目前沒有異常訊號`（`{colors.semantic-success}` 的 label），這是正常狀態不是錯誤。
- 有 `HIGH` 事件時面板外框改為 `{colors.semantic-danger}` 1px，不加閃爍（遵守 Motion 規則）。
- 面板標題列右側顯示 `SCANNED n` 與資料時間；掃描失敗的幣種以一行 `[ERROR]` 小字列出。
- **單幣頁**在數據磚下方顯示該幣的事件（同樣式，無事件時不顯示面板）。
- 文案固定說明：「雷達只標示異常，不是交易訊號。」

### Decision Log
- **列表**：時間軸式表格，欄位：時間、交易對、動作徽章（`open_long` ▲ LONG / `open_short` ▼ SHORT 用 market 色；`add` `reduce` `close` `hold` `stand_aside` 用 `badge-tag`）、論點摘要（單行截斷）、決策時價格、報告後漲跌（▲▼）、狀態（`OPEN` `{colors.primary}`、`CLOSED` `{colors.ink-muted}`、`INVALIDATED` `{colors.semantic-danger}`）、建立者。點開為右側抽屜（`panel-raised`）顯示完整論點、失效條件、連結報告、檢討日與事後備註。
- **新增決策**：對話框表單；從報告頁進入時預先帶入 symbol 與 report，並在表單上方顯示報告的方向徽章與標題。論點欄必填，提示文字「為什麼做這個決定？依據哪些證據？」；失效條件提示「什麼情況代表我錯了？」。
- **入口**：報告頁回饋列旁的 `button-primary`「記錄決策 LOG DECISION」；單幣頁按鈕列；決策頁右上角。
- 檢討日已過且仍為 `OPEN` 的決策，在列表顯示 `REVIEW DUE`（`{colors.accent-yellow}`）。

### Navigation
- **側邊導覽列**：`{colors.surface-1}`，頂部 Logo 字標（Orbitron，brand gradient）。項目 `nav-item`；選中 `nav-item-active`，左側 2px `{colors.primary}` 指示條。
- 項目順序：`看板 BOARD`、`報告 REPORTS`、`記分板 SCOREBOARD`、`決策 DECISIONS`、`持倉 PORTFOLIO`、`設定 SETTINGS`、（admin）`使用者 USERS`。
- **頂部狀態列** `status-bar`：32px，`{typography.data-sm}`，見 Grid & Container。

### Menus
- **列操作下拉選單**（例如使用者列表的 `MANAGE ▾`）：Level 3 浮層（`{colors.surface-3}`、`{colors.hairline-strong}` 框、`{rounded.sm}`、Level 3 陰影）。項目為 `{typography.body-sm}` 中文＋`{typography.label}` 英文；hover 底色 `{colors.surface-2}`、文字 `{colors.primary}`；危險項目（停用、刪除）文字用 `{colors.semantic-danger}`，執行前一律二次確認。

### Feedback
**`toast`** — 右下角，`{colors.surface-2}`，chamfer `{chamfer.sm}`，左側 2px 語意色條。4 秒自動消失，錯誤類不自動消失。
- **空狀態**：置中的 `{typography.label}` 文字，例如 `// NO SIGNAL — 尚無報告`，下方一個 `button-secondary` 引導動作。
- **權限不足（403）**：置中 `{typography.data-xl}` 的 `403`（`{colors.semantic-danger}`）＋ `// ACCESS DENIED — …` label ＋ `button-secondary` 回看板；不發出該頁的資料請求。
- **錯誤狀態**：`[ERROR]` 標籤 ＋ 一句人話說明 ＋ 重試按鈕；技術細節收在可展開的 `{typography.code}` 區塊。

## Motion
- 時長：微互動 120ms、面板展開 200ms、頁面轉場 320ms；緩動 `cubic-bezier(0.2, 0.8, 0.2, 1)`。
- **數字跳動**：只閃底色，不做數字滾動動畫。
- **Glitch 效果**：只允許出現在登入頁的品牌字標，每次最多 300ms，間隔至少 8 秒。
- **呼吸光暈**：只給 `[LIVE]` 狀態燈，週期 2 秒。
- `prefers-reduced-motion: reduce` 時：關閉 glitch、呼吸光暈、掃描線與閃爍，只保留顏色變化。

## Accessibility
- 正文對比 ≥ 4.5:1，大字與圖示 ≥ 3:1。`{colors.ink-faint}` 不可用於可閱讀的內容。
- **不只靠顏色**：漲跌、方向、印證與否，一律同時有符號（▲▼◆✓✕）或文字。
- 焦點環：所有可互動元素 `:focus-visible` 時顯示 2px `{colors.primary}` 外框 ＋ neon glow，不可移除。
- 圖示按鈕必須有 `aria-label`；狀態燈必須有文字（例如 `[LIVE]`），不能只有圓點。
- 表格使用語意化 `<table>`，數字欄 `<td>` 加 `aria-label` 帶單位。

## Do's and Don'ts

### Do
- 用 `{colors.primary}` 標示**唯一**的主要動作與焦點。
- 讓所有數字使用 `data-*` 字級與 `tnum`。
- 在每個數據旁邊標註資料時間與來源（`{typography.caption}`、`{colors.ink-muted}`）。
- 用 `//` 前綴與方括號狀態標籤，維持終端語氣。
- 透過 CSS 變數（`--color-primary` 等）與 Tailwind theme 取用 token。
- 資料過期時明確標示 `[STALE]`，不要假裝它是即時的。

### Don't
- **不要**大面積使用洋紅、紫色或漸層當底色；霓虹是點綴，不是牆紙。
- **不要**讓靜態內容發光；光暈只屬於焦點與即時狀態。
- **不要**寫死任何 hex 色碼；新顏色先加進這份文件的 front matter。
- **不要**用圓角卡片；面板一律切角或直角。
- **不要**在報告正文使用 Orbitron 或全大寫。
- **不要**只用紅綠表示漲跌；一定要有 ▲▼ 或正負號。
- **不要**加上任何模仿特定遊戲、電影或品牌的圖像、字標或標語。

## Responsive Behavior

### Breakpoints

| Name | Width | Key Changes |
|---|---|---|
| Mobile | < 768px | 導覽列改為底部 5 鍵列；表格只顯示交易對、價格、24h 漲跌三欄；報告證據欄移到正文下方 |
| Tablet | 768–1279px | 導覽列收合為 64px 圖示列；看板 2 欄 |
| Desktop | 1280–1919px | 完整導覽列 240px；看板 3 欄；報告頁正文 ＋ 證據側欄 |
| Wide | ≥ 1920px | 內容最大寬 1680px 置中；看板 4 欄 |

### Touch Targets
- 觸控裝置上可點擊元素最小 44×44px；桌面密集表格的列內按鈕可維持 32px 高。

### Collapsing Strategy
- **優先保留數字**：空間不足時先隱藏說明文字與次要欄位，最後才縮小數字。
- **側欄下移**：證據側欄、過濾器在窄螢幕時移到主內容下方，並預設收合。
- **圖表固定比例**：K 線圖在手機上高度 240px，桌面 420px。

### Data Density on Small Screens
- 手機版是「查看」用途，不是主要工作環境；產生報告、管理使用者等操作在手機上仍可用，但不為其優化版面。

## Iteration Guide
1. 任何 UI 改動前先讀這份文件；新 token 先加在 front matter，再寫程式。
2. 前端從 front matter 產生 CSS 變數（`apps/web/src/styles/tokens.css`）並對應到 Tailwind theme；元件只用 token，不寫死數值。
3. 新元件必須在本文件 `## Components` 補上一段規格（用途、底色、文字、字級、內距、形狀、狀態）。
4. 每次 UI 變更都用 Playwright 截取桌面（1440×900）與手機（390×844）截圖做審查。
5. 檢查對比度：新的文字與底色組合需 ≥ 4.5:1。
6. 加了動畫就要同時處理 `prefers-reduced-motion`。
7. 漲跌色只透過 `market-up` / `market-down` 變數使用，確保之後可切換「紅漲綠跌」。

## Known Gaps
- 只有深色主題，沒有淺色模式。
- 「紅漲綠跌」偏好設定尚未設計 UI，只預留了變數交換機制。
- 圖表的無障礙替代（表格檢視、語音描述）尚未定義。
- 行動版只定義了看板與報告閱讀，其餘頁面沿用桌面版的收合規則。
- 事件雷達、訊號計分板、決策日誌的專屬元件將在對應階段補上。
