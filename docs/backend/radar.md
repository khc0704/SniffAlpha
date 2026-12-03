# 事件雷達（Radar v0）後端

契約：`docs/CONTRACTS.md` §3.11（v0.9）。程式：`apps/api/src/sniffalpha/services/radar.py`、`routers/radar.py`；測試：`tests/test_radar.py`。

## 資料流

```
GET /api/radar[?symbols=...]
  └─ routers/radar.py
       ├─ 省略 symbols：呼叫者觀察清單前 20 檔
       ├─ 帶 symbols：逗號分隔、去重；超過 20 檔回 400 too_many_symbols
       └─ 每檔走 resolve_symbol；無法解析的直接寫進 errors（不進 scanned）
  └─ radar.scan(targets, errors)
       ├─ 快取命中（60 秒）→ 直接回傳
       ├─ asyncio.gather：
       │    ├─ _market_events()：usdt_evidence() 一次 → stablecoin_depeg
       │    └─ _scan_coin(symbol, base) × N（平行）
       │         └─ coin_evidence()
       │              ├─ gather：price_evidence、deriv_evidence(light=True)、news_evidence、
       │              │          options_evidence（只有 BTC、ETH）
       │              └─ cross_evidence(base, 最新價)
       │         └─ coin_events()：逐條規則套用
       └─ 合併、排序、寫入快取
```

證據全部重用 `services/snapshot.py` 的建構器，所以雷達看到的證據 id、數值、四捨五入與報告快照完全一致。

### 輕量衍生品模式

`deriv_evidence(base, light=True)` 只抓資金費率、資金費率歷史、1H 未平倉量歷史，跳過即時 OI、4H OI、多空比、主動買賣、爆倉、合約資訊、標記價與指數價（那些 coroutine 直接 `close()`，以空值代替）。雷達規則只用到 `deriv.funding_rate`、`deriv.funding_rate_pctl_30d`、`deriv.funding_annualized`、`deriv.oi_change_24h_pct`，這樣每檔只打一次 OKX rubik 端點。

### 速率限制

`adapters/http.py::RateLimiter(calls, per)` 是滑動視窗限流器，只在快取未命中、真的要發請求時才取得配額。設定值低於各交易所公開上限：

| 端點 | 限制 |
|---|---|
| OKX `/api/v5/rubik/*` | 5 次／2 秒 |
| OKX `funding-rate-history` | 10 次／2 秒 |
| OKX 其他公開端點 | 20 次／2 秒 |
| Coinbase ticker | 10 次／1 秒 |

測試時 `conftest.py` 把 `RateLimiter.enabled` 設為 False。實測 20 檔：冷啟動約 6.9 秒、各來源快取暖時約 2.2 秒。

### 快取

- key：掃描 symbol 集合 ∪ 無法解析的 symbol（加 `!` 前綴），所以同一組清單不論順序共用快取。
- 有效 60 秒（`CACHE_SECONDS`），快取的是整個回應，`as_of` 在快取期間不變。
- 單元測試用 `radar.clear_cache()` 清空。

## 錯誤語意

- 單一幣種失敗（例外，或除了新聞以外的證據全部為 null）只會在 `errors` 加一筆 `{symbol, message}`，該幣不產生事件，其他幣照常。
- `scanned` 包含掃描失敗的幣；無法解析的 symbol 只出現在 `errors`。
- 穩定幣訊號只算一次（市場層級，`symbol = null`）；`usdt_evidence` 失敗只記 log，不寫進 `errors`。

## 門檻表

全部常數集中在 `radar.py::THRESHOLDS`（大幣 `MAJORS = ("BTC", "ETH")`，其餘為小幣）。改門檻時兩處一起改。

| 常數 | 值 | 用途 |
|---|---|---|
| `usdt_discount_below` | 0.995 | `cross.usdt_usd` 低於此值 → `stablecoin_depeg` high（折價） |
| `usdt_premium_above` | 1.005 | 高於此值 → `stablecoin_depeg` medium（溢價） |
| `hack_keywords` | hack、hacked、hacker、hackers、exploit、exploited、drain、drains、drained、security breach、data breach（整字、不分大小寫），或含 駭、漏洞 | 新聞標題關鍵字；單獨的 breach、hackathon 不算 |
| `hack_high_sources` | 2 | 不同媒體數達此值才可能 high |
| `hack_high_within_hours` | 24 | 該媒體所有命中新聞的 `meta.published_at` 都在此時間內才算「新鮮」 |
| `funding_pctl_high` | 98 | 百分位分支偏高門檻 |
| `funding_pctl_high_min_annualized` | 20 | 百分位偏高另需年化 ≥ 20% |
| `funding_pctl_low` | 2 | 百分位分支偏低門檻（另需 `deriv.funding_rate` < 0） |
| `funding_max_tie_ratio` | 0.3 | 百分位分支需 `meta.ties / meta.samples` < 0.3 |
| `funding_min_coverage_days` | 20 | 百分位分支需 `meta.coverage_days` ≥ 20 |
| `funding_annualized_abs` | 大幣 50、小幣 100 | 年化分支 `abs(deriv.funding_annualized)` 門檻 |
| `oi_build_pct` | 大幣 8、小幣 15 | `deriv.oi_change_24h_pct` 門檻 |
| `oi_build_max_move_atr` | 0.5 | `abs(price.ret_24h)` < 0.5 × `price.atr14_1d_pct` |
| `oi_build_other_min_quote_volume` | 20,000,000 | 小幣另需 `price.quote_volume_24h` 達此值 |
| `range_break_volume_z` | 2 | `price.volume_zscore_24h` 門檻 |
| `range_break_atr_buffer` | 0.25 | 突破緩衝 = 0.25 × `price.atr14_1d_pct` / 100 |
| `coinbase_premium_abs_pct` | 大幣 0.1、小幣 0.3 | `abs(cross.coinbase_premium_adj_pct)` 門檻 |
| `dvol_pctl` | 95 | `options.dvol_pctl_30d` 門檻 |
| `dvol_min_change` | BTC 3、ETH 4 | `options.dvol_change_24h`（指數點）門檻 |
| `exchange_spread_abs_pct` | 大幣 0.5、小幣 1.0 | `abs(cross.okx_binance_spread_pct)` 需大於此值 |
| `cross_max_gap_s` | 30 | 跨來源證據的 `meta.as_of_gap_s` 大於此值時，`stablecoin_depeg`、`coinbase_premium_extreme`、`exchange_spread` 不觸發（契約 v0.12；null 視為未知，照常判斷） |

## 規則細節

- **hack_news**：見下一節。
- **funding_extreme**：兩個分支各自判斷方向；兩分支同時成立為 high，否則 medium；兩分支方向相反時 `direction_hint = neutral`。title 依是否命中百分位分支決定。evidence 固定附費率、百分位、年化三筆。
- **oi_build_no_move**：evidence 附 OI 變化、24h 報酬、ATR、資金費率，小幣另附 24h 成交額；detail 帶資金費率原值。
- **range_break**：title 標「盤中」，detail 註明「尚未經日線收盤確認」；evidence 含 ATR（緩衝計算用到）。
- **dvol_spike**：只有 BTC、ETH 有選擇權證據；detail 提醒可能是排定事件（FOMC、CPI、到期日）定價。
- detail 一律用 `_Ev.f()` 照抄證據原值（`%` 直接接在數字後、`USD`／`USDT` 加空白），不做任何換算或推導。
- 排序：severity（high → medium → low）、symbol（市場層級事件視為空字串，排在同級最前）、signal。

## hack_news 標題判定（契約 v0.10，研究員規則）

標題判定的程式在 `services/hack_headlines.py`（`classify_hack_headline`、`is_hack_followup`、`exchange_victims`、`EXCHANGES`、`HACK_KEYWORDS`、`MAJORS` 與所有 `HACK_*`／`EXCHANGE_*` 規則常數）；`radar.py` 只負責把判定結果組成事件與嚴重度。`THRESHOLDS["hack_keywords"]` 指向 `HACK_KEYWORDS`。

新聞證據本身只有 48 小時內的項目（`news_evidence`）。每則標題由 `classify_hack_headline(title, base)` 判定，回傳 `victim`、`stolen_dump`、`incidental` 或 `None`（不觸發）。所有比對都不分大小寫，只看標題；幣名集合是 base（大小寫須相符）加上 `rss.COIN_NAMES`。

1. 前置：標題要命中 `hack_keywords`，且 `rss.matches_coin` 判定提到該幣。
2. 步驟 1，回顧／後續：命中 `HACK_RETROSPECTIVE` 就排除。涵蓋時間距離（anniversary、N years after、recap…）、法律後續（sentenced、court、seiz*…）、資金追回（returned、recover*、bounty、launder*…）、漏洞揭露（patch*、audit* finds／reveals、responsibly disclosed、bug fixed…；單獨的 audited、discloses、fixed-rate 不排除，研究員 23:51 更正）、恢復營運（reopen*、restor*、resum*…）、「linked/tied to … hack」、統計文（「hacks … in H1／totaled」），以及中文的 週年、回顧、事件後、追回、判刑、洗錢、已修復 等。
3. 步驟 2，after 子句：每一個關鍵字前面 8 個字內都有 after／following／since／amid／in the wake of／post-（中間沒有 `. ; : | —`），而且整句沒有即時反應動詞（`HACK_LIVE_REACTION`：halt*、paus*、suspend*、disabl*、confirm*、investigat*、lost…），就排除。
4. 步驟 3，受害者歸屬：
   - 資產（A 類）：幣名前面緊接 in／of／worth (of)／stolen／into／to／for（中間可夾金額），或後面緊接 stolen／taken。
   - 受害者（V 類）：幣名後 0–2 字內接生態詞（小幣用 `HACK_ECOSYSTEM_WORDS`，BTC／ETH 只用鏈本身的 `HACK_CHAIN_WORDS`）；或關鍵字後 3 字內接 on／of／from／hits／targets／against／at 再接幣名（大幣另需鏈詞）；小幣另外接受「幣名在關鍵字前 3 字內」與中文「幣名後 12 字內有 駭／漏洞」。
   - 被判為 A 類的那次出現不算 V 類；例外是 A 類位置的幣名後 0–2 字內接鏈詞（例如「hack of Solana bridge」），這時仍算受害者。這是對研究員原型的補充，避免把鏈本身被駭誤判為資產。
   - 「字」之間只接受空白、引號、括號、斜線與字中連字號；`;`、`:`、前後有空白的破折號都會切斷，避免跨子句湊對。

| 判定 | BTC、ETH | 其他幣 |
|---|---|---|
| `victim` | 觸發，最多 medium | 觸發；兩家以上媒體、且其 victim 新聞都在 24h 內為 high |
| 只有 A 類 | 不觸發 | 標題含 dump*／sell*／sold／offload* 時為 `stolen_dump`（medium），否則不觸發 |
| 都不是（順帶提到） | 不觸發 | `incidental`（medium），但關鍵字與幣名必須在同一子句（以 `HACK_CLAUSE_SPLIT` 切分） |

- high 只看 `victim` 新聞的媒體數與新鮮度；detail 列出所有命中新聞的媒體。medium 的 title 加「（待確認）」，detail 結尾「待確認是否為新事件」。
- 「順帶提到」要求同一子句是主管先前的保守規則，與研究員規則並用，避免「Solana rallies 8%; Bybit hacked wallet…」這類標題觸發。
- 交易所被駭（例如 Bybit）在這套規則下不會算進 BTC、ETH，改由市場層級的 `exchange_hack` 處理（見下一節）。
- 23:51 用 122 則真實新聞檢驗，含關鍵字的 8 則都不是被掃描幣種本身的新安全事件：Perplexity AI hacker（非加密）、Binance 被駭資金歸還（兩則）、Binance 對駭客發法院命令（兩則，提到 Bitcoin）、Binance 執行長為北韓駭客事件道歉、THORChain 在 Bybit 被駭後恢復 Ether 交易、USD1 管理方從 Binance 駭客錢包移出資金。沒有被排除掉的新事件。
- 測試 `tests/test_radar.py::HACK_CASES` 收錄研究員的例句（P1–P3、N1–N3、X1–X8）與回顧類中文例句。

## exchange_hack（契約 v0.11，市場層級）

- 資料：`market_news_items()` 讀 `rss.all_news()` 中 48 小時內的全部新聞，不依幣種過濾，也不截斷前 10 則。編號同 `news_evidence(None)`（`news.item_N`），所以前 10 則的 id 與市場快照一致。
- 和穩定幣訊號一起在 `_market_events()` 平行執行，兩者各自失敗只記 log。觀察清單是空的時候，`scanned = []`，市場層級訊號照常掃描；快取 key 為空集合，不會和其他組合撞在一起。
- 每家交易所最多一筆，`id = exchange_hack:{slug}`，`symbol = null`，`direction_hint = bearish`。title「交易所疑似遭駭：{交易所}」；兩家以上媒體且每家的命中新聞都在 24h 內為 high，其餘 medium，title 加「（待確認）」。

### 判定流程（`exchange_victims(title)`，研究員規則）

1. 標題要含 `hack_keywords`，並先通過 `is_hack_followup`（`hack_news` 的步驟 1、2）。
2. 找出所有交易所名稱（別名依長度由長到短比對，英文別名整字、不分大小寫，中韓文別名直接比對）。標題含 Google、AI、chatbot、model、LLM、app 時，Gemini 不算交易所。
3. **整句排除**：任一交易所名稱後 0–3 字內接 freez*／froze／frozen（後面接 withdrawals、deposits、trading 的除外）、block*、flag*、seiz*、recover*、track*、trac*、return*、apolog*、compensat*、reimburs*。
4. **單次出現排除**：
   - F1 資金去向：名稱前面緊接 to、into、onto、via、through、deposit*、send*、sent、transfer*、mov*，中間只能夾其他交易所名稱、and、or、逗號。另加我的規則：資金移動動詞（deposit、move、transfer、send、launder、cash out、swap、funnel）之後 4 字內接 to／into／via／through／onto／at／on／out of 再接交易所，也算去向（「Hacker deposits stolen ETH at Binance」）。
   - F3 after 子句：after／following／since／amid／in the wake of／post- 之後 8 字內（中間沒有子句符號）的名稱。
   - F4 產品名：名稱後直接接 Wallet、Web3、Smart Chain、Chain、Labs、Ventures、Research、Academy、Launchpad、Launchpool、Pay、Card，或 -backed／-listed／-linked／-owned／-incubated／-supported。
   - F6 行為者：名稱後直接接 hacker(s)、exploiter、attacker。
5. **受害者**（未被排除的那次出現）：
   - V1：在關鍵字前 4 字內，且是離關鍵字最近的交易所名稱（含已排除的名稱；最近的那個被排除就不往前找）。
   - V2：關鍵字後 3 字內接 of、on、at、against、target(s)、hit(s)、from，再接交易所名稱（可夾 the）。
   - V3：名稱後 0–3 字內接 halt*、suspend*、paus*、disabl*、stop*、freez*，再接 withdrawals、deposits、trading。
6. 「字」的計算：中間出現 `; : | — ! ?`、後面接空白的句點、前後有空白的破折號，就視為跨子句，不成立（「$1.5B」裡的點不算）。

**與 hack_news 的交叉規則**：標題有交易所受害者時，`{coin} (hot|cold)? wallet` 的寫法不算該幣受害者，「順帶提到」也不觸發該幣的 `hack_news`（例如「Upbit operator Dunamu confirms Solana hot wallet exploit」不觸發 SOL）。

### 交易所清單（`hack_headlines.py::EXCHANGES`，研究員維護）

| slug | 顯示名稱 | 別名 |
|---|---|---|
| binance-us | Binance.US | Binance.US、Binance US、Binance U.S. |
| binance | Binance | Binance、幣安、币安 |
| okx | OKX | OKX、OKEx、OKCoin、歐易、欧易 |
| bybit | Bybit | Bybit |
| coinbase | Coinbase | Coinbase、Coinbase Exchange、Coinbase Pro、Coinbase Prime |
| bitget | Bitget | Bitget |
| upbit | Upbit | Upbit、Dunamu、업비트、두나무 |
| gate | Gate.io | Gate.io、Gate.com、Gate exchange、芝麻開門、芝麻开门（單獨的 Gate 不算） |
| mexc | MEXC | MEXC、MEXC Global |
| kucoin | KuCoin | KuCoin |
| htx | HTX | HTX、Huobi、Huobi Global、火幣、火币 |
| cryptocom | Crypto.com | Crypto.com |
| kraken | Kraken | Kraken |
| bingx | BingX | BingX |
| bitfinex | Bitfinex | Bitfinex |
| lbank | LBank | LBank |
| whitebit | WhiteBIT | WhiteBIT |
| bitmart | BitMart | BitMart |
| bithumb | Bithumb | Bithumb、빗썸 |
| bitstamp | Bitstamp | Bitstamp |
| deribit | Deribit | Deribit |
| bitmex | BitMEX | BitMEX |
| phemex | Phemex | Phemex |
| gemini | Gemini | Gemini（標題含 Google／AI／chatbot／model／LLM／app 時不算） |
| bitflyer | bitFlyer | bitFlyer |
| coincheck | Coincheck | Coincheck |
| dmm | DMM Bitcoin | DMM Bitcoin |
| zaif | Zaif | Zaif |
| coinone | Coinone | Coinone |
| korbit | Korbit | Korbit |
| bitkub | Bitkub | Bitkub |
| bitvavo | Bitvavo | Bitvavo |
| wazirx | WazirX | WazirX |
| coindcx | CoinDCX | CoinDCX |
| btcturk | BtcTurk | BtcTurk |
| nobitex | Nobitex | Nobitex |
| coinex | CoinEx | CoinEx |
| poloniex | Poloniex | Poloniex |
| bigone | BigONE | BigONE |
| toobit | Toobit | Toobit |
| coinw | CoinW | CoinW |
| xt | XT.com | XT.com（單獨的 XT 不算） |
| pionex | Pionex | Pionex |
| bitrue | Bitrue | Bitrue |
| robinhood | Robinhood | Robinhood |
| bitopro | BitoPro | BitoPro、幣託 |
| maicoin | MaiCoin | MaiCoin、MAX Exchange、MAX 交易所（單獨的 MAX 不算） |
| ace | ACE Exchange | ACE Exchange、ACE 交易所（單獨的 ACE 不算） |
| indodax | Indodax | Indodax |
| bitpanda | Bitpanda | Bitpanda |
| bitso | Bitso | Bitso |
| hashkey | HashKey Exchange | HashKey Exchange、HashKey Global（單獨的 HashKey 不算，HashKey Capital 是投資機構） |
| btse | BTSE | BTSE |
| bitunix | Bitunix | Bitunix |

不列入 DEX 與鏈上協議（Hyperliquid、dYdX、Uniswap 等），它們由 `hack_news` 依幣種處理。也不列 Bullish（一般英文字）與 eXch（多半是洗錢去向，步驟 1 的 launder 已涵蓋）。共 54 家（00:05 研究員增補台灣與區域交易所、中文與簡體別名）。

- 測試：`tests/test_radar.py::EXCHANGE_CASES`，收錄研究員例句（E-P1–3、E-N1–3 與額外例句），以及 7 則真實的 Binance／Bybit 後續報導（都不觸發）。
- 00:00 用 111 則真實新聞檢驗：12 則提到交易所，其中 7 則含駭客關鍵字，全部是後續報導，沒有觸發。

## 平台幣事件（契約 v0.13）

市場層級 `exchange_hack` 成立時，若該交易所的平台幣在本次掃描範圍內（`scanned` 的 base），`radar.platform_token_events` 另出一筆幣種事件：`id = exchange_hack:{slug}:{SYMBOL}`、`symbol` 為該幣，severity、evidence 與市場層級那筆相同，`direction_hint = bearish`，title「平台幣曝險：{交易所} 疑似遭駭」，detail 開頭註明「{BASE} 是 {交易所} 的平台幣」。掃描範圍裡的 symbol 都已經過商品表解析，所以不在商品表的幣不會出事件。

對照表是 `hack_headlines.py::PLATFORM_TOKENS`（交易所 slug → 平台幣 base 的 tuple，研究員維護，00:20 依 Binance 現貨 exchangeInfo 確認）：

| slug | 平台幣 | Binance 現貨 |
|---|---|---|
| binance | BNB | BNBUSDT TRADING |

不收錄（狀態改變時在常數加一行即可）：
- Binance 有交易對但不收：FTX → FTT（已破產，不在交易所清單）；wazirx → WRX（WRXUSDT 為 BREAK，恢復 TRADING 可加回）；binance-us 不對應 BNB（獨立營運的公司）。
- Binance 現貨沒有交易對：htx → HT、HTX；okx → OKB；bitget → BGB；kucoin → KCS；gate → GT；cryptocom → CRO；mexc → MX；bitfinex → LEO；whitebit → WBT；coinex → CET；hashkey → HSK；bitmart → BMX；bitmex → BMEX；xt → XT。
- 已退役：OKT（okx）、BWB（bitget，已併入 BGB）。bybit 的 MNT 不是正式平台幣。交易所發行的穩定幣（FDUSD、USD1）不算平台幣。

## first_seen_at（契約 v0.13）

- `radar._seen` 是行程內的登錄表：事件 `id` → (首次出現時間, 最後一次出現時間)，不進資料庫，API 重啟歸零。
- 每次 `scan` 回傳前呼叫 `track_first_seen(events)`：最後一次出現距今超過 15 分鐘（`FIRST_SEEN_KEEP`）的紀錄先刪除；仍在登錄表的事件沿用原本的首次時間，否則記為現在。
- 「消失」以最後一次被看到的時間計算。不同使用者的掃描範圍不同，某次掃描沒看到某事件不代表它消失，所以不能用「這次沒出現」判斷；以最後看到的時間起算，誤差最多一個輪詢週期（約 60 秒）。
- 60 秒結果快取命中時也會呼叫 `track_first_seen`，更新最後出現時間，所以快取不會讓事件被誤判為消失；快取中的 `first_seen_at` 與登錄表一致。
- `clear_cache()` 同時清空登錄表（測試用）。時間來源是 `radar._now()`，測試以假時鐘替換。

## 延到 Sprint 02

- 用中價（mid）並檢查各來源 `as_of` 時間差，價差與溢價過舊時不觸發。
- 退出門檻（避免門檻附近忽隱忽現；`first_seen_at` 已在 v0.13 完成）。
- 上幣／下架公告訊號。
