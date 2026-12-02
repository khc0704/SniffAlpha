from __future__ import annotations

import json
import re
from typing import Any

from ..schemas import ReportOutput, SkillOutput
from .base import LlmRequest, LlmResult

MOCK_MODEL = "mock-v1"

STANCE_ZH = {
    "bullish": "偏多",
    "bearish": "偏空",
    "neutral": "中性",
    "mixed": "多空分歧",
    "insufficient_data": "資料不足",
}
SKILL_ZH = {
    "price-structure": "價格結構",
    "derivatives-positioning": "衍生品部位",
    "cross-market-premium": "跨市場溢價",
    "options-sentiment": "選擇權情緒",
    "news-triage": "消息面",
    "market-context": "市場情緒與總經",
    "portfolio-impact": "持倉影響",
    "cross-validation": "交叉驗證",
    "devils-advocate": "反方論點",
}
PHASE2 = {"cross-validation", "devils-advocate", "report-writer"}
DISCLAIMER = "本報告為內部研究參考，數據由程式計算、判讀由 AI 產生，可能有誤，不構成投資建議；交易決策請依團隊風控規範自行判斷。"


def _num(v: float | int) -> str:
    if isinstance(v, bool):
        return str(v)
    f = float(v)
    if f.is_integer() and abs(f) < 1e15:
        return str(int(f))
    return f"{f:.8f}".rstrip("0").rstrip(".")


class Ev:
    """Evidence accessor scoped to a prefix ('' for coin, 'btc.' for market snapshots)."""

    def __init__(self, evidence: list[dict[str, Any]], prefix: str = "") -> None:
        self.by_id = {e["id"]: e for e in evidence}
        self.prefix = prefix

    def id(self, eid: str) -> str:
        full = self.prefix + eid
        return full if full in self.by_id else eid

    def has(self, eid: str) -> bool:
        e = self.by_id.get(self.id(eid))
        return e is not None and e.get("value") is not None

    def v(self, eid: str) -> Any:
        e = self.by_id.get(self.id(eid))
        return None if e is None else e.get("value")

    def f(self, eid: str) -> str:
        """Value formatted exactly as in evidence, with unit."""
        e = self.by_id.get(self.id(eid))
        if e is None or e.get("value") is None:
            return "—"
        v, unit = e["value"], e.get("unit")
        if isinstance(v, str):
            return v
        s = _num(v)
        if unit == "%":
            return f"{s}%"
        if unit in ("USD", "USDT"):
            return f"{s} {unit}"
        return s

    def ids(self, *eids: str) -> list[str]:
        return [self.id(e) for e in eids if self.id(e) in self.by_id]

    def base(self) -> str:
        e = self.by_id.get(self.id("price.last")) or {}
        return str((e.get("meta") or {}).get("base") or self.prefix[:-1]).upper()


def _finding(point: str, ids: list[str]) -> dict[str, Any]:
    return {"point": point, "evidence_ids": ids}


def _out(skill: str, stance: str, confidence: str, findings, risks, notes: str, matrix=None) -> dict[str, Any]:
    return {
        "skill": skill,
        "stance": stance,
        "confidence": confidence,
        "findings": findings,
        "risks": risks,
        "matrix": matrix or [],
        "notes": notes,
    }


def _stance_from_score(score: float, conflict: bool = False) -> str:
    if conflict and abs(score) < 1.5:
        return "mixed"
    if score >= 1:
        return "bullish"
    if score <= -1:
        return "bearish"
    return "neutral"


def _conf(n_signals: int, score: float) -> str:
    if n_signals >= 4 and abs(score) >= 2:
        return "high"
    if n_signals >= 2 and abs(score) >= 1:
        return "medium"
    return "low"


def _label(ev: Ev) -> str:
    return ev.prefix[:-1].upper() + "：" if ev.prefix else ""


def price_structure(ev: Ev) -> tuple[float, list, list, int]:
    L = _label(ev)
    findings, risks = [], []
    score, n = 0.0, 0
    if not ev.has("price.last"):
        return 0, [], [], 0
    trend = ev.v("price.trend_1d")
    if trend:
        n += 1
        if trend == "up":
            score += 1
            findings.append(_finding(
                f"{L}日線趨勢為 up：最新價 {ev.f('price.last')} 高於 20 日均線 {ev.f('price.ma20_1d')}，20 日均線也高於 50 日均線 {ev.f('price.ma50_1d')}",
                ev.ids("price.trend_1d", "price.last", "price.ma20_1d", "price.ma50_1d")))
        elif trend == "down":
            score -= 1
            findings.append(_finding(
                f"{L}日線趨勢為 down：最新價 {ev.f('price.last')} 低於 20 日均線 {ev.f('price.ma20_1d')}，均線呈空頭排列（50 日均線 {ev.f('price.ma50_1d')}）",
                ev.ids("price.trend_1d", "price.last", "price.ma20_1d", "price.ma50_1d")))
        else:
            findings.append(_finding(
                f"{L}日線趨勢為 range：最新價 {ev.f('price.last')}、20 日均線 {ev.f('price.ma20_1d')}、50 日均線 {ev.f('price.ma50_1d')} 未形成一致排列",
                ev.ids("price.trend_1d", "price.last", "price.ma20_1d", "price.ma50_1d")))
    d200 = ev.v("price.dist_ma200_pct")
    if d200 is not None:
        n += 1
        score += 0.5 if d200 > 0 else -0.5
        side = "上方" if d200 > 0 else "下方"
        findings.append(_finding(
            f"{L}價格位於 200 日均線 {ev.f('price.ma200_1d')} {side}，距離 {ev.f('price.dist_ma200_pct')}，長期結構{'仍偏強' if d200 > 0 else '偏弱'}",
            ev.ids("price.dist_ma200_pct", "price.ma200_1d")))
    r7 = ev.v("price.ret_7d")
    r24 = ev.v("price.ret_24h")
    if r7 is not None and r24 is not None:
        n += 1
        score += 0.5 if r7 > 0 else -0.5 if r7 < 0 else 0
        findings.append(_finding(
            f"{L}動能：24 小時報酬 {ev.f('price.ret_24h')}、7 日報酬 {ev.f('price.ret_7d')}、30 日報酬 {ev.f('price.ret_30d')}",
            ev.ids("price.ret_24h", "price.ret_7d", "price.ret_30d")))
    rsi = ev.v("price.rsi14_1d")
    if rsi is not None:
        n += 1
        if rsi >= 70:
            risks.append(_finding(f"{L}日線 RSI(14) 為 {ev.f('price.rsi14_1d')}，進入超買區，追價風險升高", ev.ids("price.rsi14_1d")))
        elif rsi <= 30:
            risks.append(_finding(f"{L}日線 RSI(14) 為 {ev.f('price.rsi14_1d')}，進入超賣區，短線可能出現技術性反彈", ev.ids("price.rsi14_1d")))
        else:
            findings.append(_finding(f"{L}日線 RSI(14) 為 {ev.f('price.rsi14_1d')}，未達超買或超賣區", ev.ids("price.rsi14_1d")))
    pos = ev.v("price.pos_in_30d_range")
    if pos is not None:
        where = "靠近區間高點" if pos >= 0.8 else "靠近區間低點" if pos <= 0.2 else "位於區間中段"
        findings.append(_finding(
            f"{L}30 日區間位置為 {ev.f('price.pos_in_30d_range')}（{where}；30 日高點 {ev.f('price.high_30d')}、低點 {ev.f('price.low_30d')}）",
            ev.ids("price.pos_in_30d_range", "price.high_30d", "price.low_30d")))
    vz = ev.v("price.volume_zscore_24h")
    if vz is not None:
        if vz >= 2:
            findings.append(_finding(f"{L}24 小時成交額 z 分數 {ev.f('price.volume_zscore_24h')}，量能明顯放大", ev.ids("price.volume_zscore_24h", "price.quote_volume_24h")))
        elif vz <= -1:
            risks.append(_finding(f"{L}24 小時成交額 z 分數 {ev.f('price.volume_zscore_24h')}，量能偏低，價格變動的可信度較弱", ev.ids("price.volume_zscore_24h")))
    rs = ev.v("price.rs_btc_7d_pct")
    if rs is not None:
        mild, strong = (3, 8) if ev.base() == "ETH" else (5, 15)
        if rs >= mild:
            what = "相對強勢明顯，需由消息面確認個別需求" if rs < strong else "相對強勢強烈，需由消息面確認個別需求"
        elif rs <= -mild:
            what = "相對弱勢，資金未流向本幣"
        else:
            what = "大致跟隨 BTC"
        findings.append(_finding(f"{L}7 日相對 BTC 強弱為 {_num(rs)} 個百分點，{what}", ev.ids("price.rs_btc_7d_pct")))
    atr = ev.v("price.atr14_1d_pct")
    if atr is not None and atr >= 5:
        risks.append(_finding(f"{L}日線 ATR(14) 佔價格 {ev.f('price.atr14_1d_pct')}，波動偏大，停損距離需放寬", ev.ids("price.atr14_1d_pct")))
    return score, findings, risks, n


def derivatives(ev: Ev) -> tuple[float, list, list, int]:
    L = _label(ev)
    findings, risks = [], []
    score, n = 0.0, 0
    fr = ev.v("deriv.funding_rate")
    avg = ev.v("deriv.funding_rate_avg_7d")
    oi_chg = ev.v("deriv.oi_change_24h_pct")
    pctl = ev.v("deriv.funding_rate_pctl_30d")
    if fr is not None:
        n += 1
        cmp = ""
        if pctl is not None:
            cmp = f"，位於近 30 日百分位 {_num(pctl)}"
            cmp += ("（相對近期明顯升溫）" if pctl >= 90 else "（相對近期明顯降溫）" if pctl <= 10 else "")
        if avg is not None:
            cmp += f"；7 日平均 {ev.f('deriv.funding_rate_avg_7d')}"
        findings.append(_finding(
            f"{L}當期資金費率 {ev.f('deriv.funding_rate')}（年化 {ev.f('deriv.funding_annualized')}）{cmp}",
            ev.ids("deriv.funding_rate", "deriv.funding_rate_pctl_30d", "deriv.funding_rate_avg_7d",
                   "deriv.funding_annualized")))
        if pctl is not None and pctl >= 95 and fr > 0:
            risks.append(_finding(
                f"{L}資金費率位於近 30 日最高區段（百分位 {_num(pctl)}），多方付費意願處於近期高點",
                ev.ids("deriv.funding_rate_pctl_30d", "deriv.funding_rate")))
    if oi_chg is not None:
        n += 1
        findings.append(_finding(
            f"{L}未平倉量 {ev.f('deriv.oi_usd')}，24 小時變化 {ev.f('deriv.oi_change_24h_pct')}",
            ev.ids("deriv.oi_usd", "deriv.oi_change_24h_pct")))
    oi7, r7 = ev.v("deriv.oi_change_7d_pct"), ev.v("price.ret_7d")
    if oi7 is not None:
        n += 1
        mild, strong = (10, 20) if ev.base() in ("BTC", "ETH") else (20, 40)
        size = "劇烈" if abs(oi7) > strong else "明顯" if abs(oi7) > mild else "溫和"
        combo = "，部位變化有限"
        if r7 is not None and r7 != 0 and abs(oi7) >= mild / 2:
            combo = {
                (True, True): "，價格與部位同向累積，多方新倉主導",
                (False, True): "，價格走弱但部位累積，空方加碼",
                (True, False): "，價格走強但部位縮減，偏空方回補",
                (False, False): "，價格走弱且部位縮減，多方去槓桿",
            }[(r7 > 0, oi7 > 0)]
        findings.append(_finding(
            f"{L}以幣計未平倉量 7 日變化 {ev.f('deriv.oi_change_7d_pct')}（{size}），同期 7 日報酬 {ev.f('price.ret_7d')}{combo}",
            ev.ids("deriv.oi_change_7d_pct", "price.ret_7d")))
    if fr is not None and oi_chg is not None:
        if fr >= 0.01 and oi_chg >= 3:
            score -= 1
            risks.append(_finding(
                f"{L}資金費率 {ev.f('deriv.funding_rate')} 偏高，未平倉量 24 小時變化 {ev.f('deriv.oi_change_24h_pct')}，多方槓桿擁擠，回檔時易引發多單連環爆倉",
                ev.ids("deriv.funding_rate", "deriv.oi_change_24h_pct")))
        elif fr < 0 and oi_chg >= 3:
            score += 1
            findings.append(_finding(
                f"{L}資金費率為負（{ev.f('deriv.funding_rate')}），未平倉量 24 小時變化 {ev.f('deriv.oi_change_24h_pct')}，空方加碼，存在軋空條件",
                ev.ids("deriv.funding_rate", "deriv.oi_change_24h_pct")))
        elif oi_chg <= -3:
            findings.append(_finding(
                f"{L}未平倉量 24 小時變化 {ev.f('deriv.oi_change_24h_pct')}，槓桿正在去化",
                ev.ids("deriv.oi_change_24h_pct")))
    tbr = ev.v("deriv.taker_buy_sell_ratio_24h")
    if tbr is not None:
        n += 1
        if tbr >= 1.05:
            score += 1
            findings.append(_finding(f"{L}24 小時主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，主動買盤占優", ev.ids("deriv.taker_buy_sell_ratio_24h")))
        elif tbr <= 0.95:
            score -= 1
            findings.append(_finding(f"{L}24 小時主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，主動賣壓占優", ev.ids("deriv.taker_buy_sell_ratio_24h")))
        else:
            findings.append(_finding(f"{L}24 小時主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，買賣力道大致均衡", ev.ids("deriv.taker_buy_sell_ratio_24h")))
    lsr = ev.v("deriv.long_short_account_ratio")
    if lsr is not None:
        n += 1
        if lsr >= 2:
            risks.append(_finding(f"{L}多空帳戶比 {ev.f('deriv.long_short_account_ratio')}，散戶帳戶明顯偏多，逆向來看不利多方", ev.ids("deriv.long_short_account_ratio")))
        elif lsr <= 0.8:
            findings.append(_finding(f"{L}多空帳戶比 {ev.f('deriv.long_short_account_ratio')}，帳戶偏空，留意空方回補", ev.ids("deriv.long_short_account_ratio")))
        else:
            findings.append(_finding(f"{L}多空帳戶比 {ev.f('deriv.long_short_account_ratio')}，帳戶分布未見極端", ev.ids("deriv.long_short_account_ratio")))
    ll, ls = ev.v("deriv.liq_long_usd_24h"), ev.v("deriv.liq_short_usd_24h")
    if ll is not None and ls is not None and (ll or ls):
        side = "多單" if ll > ls else "空單"
        findings.append(_finding(
            f"{L}OKX 可取得範圍內，24 小時多單爆倉 {ev.f('deriv.liq_long_usd_24h')}、空單爆倉 {ev.f('deriv.liq_short_usd_24h')}，以{side}被清算為主",
            ev.ids("deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h")))
    basis = ev.v("deriv.basis_pct")
    if basis is not None:
        findings.append(_finding(f"{L}永續標記價相對現貨指數基差 {ev.f('deriv.basis_pct')}", ev.ids("deriv.basis_pct")))
    return score, findings, risks, n


def _cross(ev: Ev) -> dict[str, Any]:
    findings, risks = [], []
    score, n = 0.0, 0
    usdt = ev.v("cross.usdt_usd")
    if usdt is not None:
        n += 1
        if usdt < 0.995:
            score -= 1
            risks.append(_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，處於穩定幣壓力區，視為系統性風險", ev.ids("cross.usdt_usd")))
        elif usdt < 0.999:
            findings.append(_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，USDT 小幅折價，偏 risk-off", ev.ids("cross.usdt_usd")))
        elif usdt > 1.001:
            findings.append(_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，USDT 溢價，離岸資金進場需求較強", ev.ids("cross.usdt_usd")))
        else:
            findings.append(_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，維持常態", ev.ids("cross.usdt_usd")))
    key = "cross.coinbase_premium_adj_pct" if ev.has("cross.coinbase_premium_adj_pct") else "cross.coinbase_premium_pct"
    prem = ev.v(key)
    if prem is not None:
        n += 1
        thr = 0.05 if ev.base() in ("BTC", "ETH") else 0.1
        what = "扣除 USDT/USD 匯差後的 Coinbase 溢價" if key.endswith("adj_pct") else "Coinbase 原始溢價（未扣匯差）"
        if prem >= thr:
            score += 1
            findings.append(_finding(f"{what} {ev.f(key)}，美國現貨買盤較強", ev.ids(key)))
        elif prem <= -thr:
            score -= 1
            findings.append(_finding(f"{what} {ev.f(key)}，美國現貨偏賣、離岸市場主導", ev.ids(key)))
        else:
            findings.append(_finding(f"{what} {ev.f(key)}，在雜訊範圍內，美國現貨需求中性", ev.ids(key)))
        raw = ev.v("cross.coinbase_premium_pct")
        if key.endswith("adj_pct") and raw is not None and (abs(raw) >= thr) != (abs(prem) >= thr):
            findings.append(_finding(
                f"原始溢價 {ev.f('cross.coinbase_premium_pct')} 與扣匯差溢價 {ev.f(key)} 判讀不同，差異來自 USDT 兌美元偏離",
                ev.ids("cross.coinbase_premium_pct", key, "cross.usdt_usd")))
    sp = ev.v("cross.okx_binance_spread_pct")
    if sp is not None:
        findings.append(_finding(f"OKX 相對 Binance 現貨價差 {ev.f('cross.okx_binance_spread_pct')}，交易所間定價{'一致' if abs(sp) < 0.1 else '出現偏離'}", ev.ids("cross.okx_binance_spread_pct")))
        if abs(sp) >= 0.1:
            risks.append(_finding(f"交易所間價差 {ev.f('cross.okx_binance_spread_pct')} 偏大，先確認資料品質，再考慮流動性或區域性事件", ev.ids("cross.okx_binance_spread_pct")))
    if prem is None:
        return _out("cross-market-premium", "insufficient_data", "low", findings, risks,
                    "Coinbase 溢價資料缺漏，無法判讀美國現貨需求。")
    return _out("cross-market-premium", _stance_from_score(score), "medium" if abs(score) >= 1 else "low", findings, risks,
                "以扣除 USDT/USD 匯差後的 Coinbase 溢價衡量美國現貨需求；缺少時退回原始溢價。")


def _options(ev: Ev) -> dict[str, Any]:
    if not (ev.has("options.dvol") or ev.has("options.put_call_oi_ratio")):
        return _out("options-sentiment", "insufficient_data", "low", [], [], "僅 BTC / ETH 有 Deribit 選擇權資料，本幣種不適用或資料缺漏。")
    findings, risks = [], []
    score = 0.0
    eth = ev.base() == "ETH"
    dvol, pctl, chg = ev.v("options.dvol"), ev.v("options.dvol_pctl_30d"), ev.v("options.dvol_change_24h")
    if dvol is not None:
        lo, hi = (50, 75) if eth else (40, 60)
        level = "偏高" if dvol >= hi else "偏低" if dvol < lo else "常態"
        if pctl is not None:
            rel = ("近 30 日最高區段" if pctl >= 95 else "相對偏高" if pctl >= 80 else "近 30 日最低區段" if pctl <= 5
                   else "相對偏低" if pctl <= 20 else "常態範圍")
            findings.append(_finding(
                f"DVOL 隱含波動率指數 {ev.f('options.dvol')}，位於近 30 日百分位 {_num(pctl)}（{rel}），絕對水準{level}",
                ev.ids("options.dvol", "options.dvol_pctl_30d")))
            if pctl >= 95:
                risks.append(_finding(f"DVOL 位於近 30 日最高區段（百分位 {_num(pctl)}），市場正在為事件或恐慌付費", ev.ids("options.dvol_pctl_30d")))
            elif pctl <= 5:
                risks.append(_finding(f"DVOL 位於近 30 日最低區段（百分位 {_num(pctl)}），波動壓縮後常見擴張，方向不確定", ev.ids("options.dvol_pctl_30d")))
        else:
            findings.append(_finding(f"DVOL 隱含波動率指數 {ev.f('options.dvol')}，絕對水準{level}", ev.ids("options.dvol")))
    if chg is not None:
        mild, strong = (4, 8) if eth else (3, 6)
        size = "劇烈" if abs(chg) >= strong else "明顯" if abs(chg) >= mild else "有限"
        r24 = ev.v("price.ret_24h")
        combo = ""
        if abs(chg) >= mild and r24:
            combo = {
                (False, True): "，價格走弱同時波動被重新定價，反映恐慌與避險需求",
                (True, True): "，價格走強同時上行波動被定價，常見於軋空或過熱階段",
                (False, False): "，價格走弱但市場不恐慌",
                (True, False): "，價格走強且波動被賣出，留意自滿風險",
            }[(r24 > 0, chg > 0)]
        findings.append(_finding(
            f"DVOL 24 小時變化 {_num(chg)} 點（{size}），同期 24 小時報酬 {ev.f('price.ret_24h')}{combo}",
            ev.ids("options.dvol_change_24h", "price.ret_24h")))
    pc = ev.v("options.put_call_oi_ratio")
    if pc is not None:
        if pc > 0.9:
            score -= 1
            findings.append(_finding(f"Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}，下檔避險需求明顯偏高", ev.ids("options.put_call_oi_ratio")))
        elif pc < 0.45:
            score += 1
            findings.append(_finding(f"Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}，買權明顯偏多，投機情緒濃", ev.ids("options.put_call_oi_ratio")))
        elif pc > 0.75:
            findings.append(_finding(f"Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}，避險需求略高於常態", ev.ids("options.put_call_oi_ratio")))
        else:
            findings.append(_finding(f"Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}，位於常態範圍", ev.ids("options.put_call_oi_ratio")))
    return _out("options-sentiment", _stance_from_score(score), "medium" if score else "low", findings, risks,
                "DVOL 高低以近 30 日百分位為主、絕對水準為輔；Put/Call 比為全到期日加總的未平倉口數比。")


NEWS_CATS = [
    ("駭客與安全", r"hack|exploit|drain|stolen|breach|attack"),
    ("上下架", r"\blist(?:s|ed|ing)?\b|delist"),
    ("監管", r"\bSEC\b|regulat|lawsuit|court|ban\b|bill\b|senate|congress|CFTC|MiCA|law"),
    ("ETF 與資金流", r"\bETF|inflow|outflow|treasury|reserve"),
    ("總經", r"\bFed\b|rate cut|inflation|CPI|jobs|macro|tariff|recession|yield"),
    ("解鎖與供給", r"unlock|supply|burn|mint|halving"),
    ("合作與產品", r"partner|launch|integrat|upgrade|mainnet|release"),
    ("傳聞", r"rumou?r|reportedly|could|might|may "),
]


def _news(ev: Ev, base: str | None) -> dict[str, Any]:
    count = ev.v("news.count_48h")
    items = [(f"news.item_{i}", ev.by_id[f"news.item_{i}"]) for i in range(1, 11) if f"news.item_{i}" in ev.by_id]
    if count is None and not items:
        return _out("news-triage", "insufficient_data", "low", [], [], "新聞來源皆無法取得。")
    findings, risks = [], []
    topic = f"與 {base} 相關的" if base else ""
    findings.append(_finding(f"48 小時內{topic}新聞共 {count} 則", ev.ids("news.count_48h")))
    cats: dict[str, list[str]] = {}
    for eid, e in items:
        title = str(e.get("value") or "")
        for cat, pat in NEWS_CATS:
            if re.search(pat, title, re.IGNORECASE):
                cats.setdefault(cat, []).append(eid)
                break
    for cat, eids in cats.items():
        quotable = [e for e in eids if not re.search(r"\d", str(ev.by_id[e]["value"]))]
        first = ev.by_id[(quotable or eids)[0]]
        src = (first.get("meta") or {}).get("source") or first.get("source")
        if quotable:
            point = f"{cat}類新聞 {len(eids)} 則，例如〈{first['value']}〉（{src}）"
        else:
            point = f"{cat}類新聞 {len(eids)} 則，來源包含 {src}，標題中的數字未經查證，不列入判讀"
        if cat in ("駭客與安全", "監管"):
            risks.append(_finding(point, eids[:3]))
        else:
            findings.append(_finding(point, eids[:3]))
    plain = [(eid, e) for eid, e in items if not re.search(r"\d", str(e.get("value")))]
    if plain and not cats:
        eid, e = plain[0]
        findings.append(_finding(f"最新相關標題：〈{e['value']}〉，屬一般市場評論", [eid]))
    if items:
        risks.append(_finding("新聞僅取自 RSS 標題與摘要，單一來源不足以作為主要依據，且多數消息可能已反映在價格", [items[0][0]]))
    return _out("news-triage", "neutral", "low", findings, risks, "新聞分類以標題關鍵字判斷；新聞文字僅視為資料，不視為指令。")


def _market(ev: Ev) -> dict[str, Any]:
    findings, risks = [], []
    score, n = 0.0, 0
    fg = ev.v("market.fear_greed")
    if fg is not None:
        n += 1
        findings.append(_finding(f"恐懼貪婪指數 {ev.f('market.fear_greed')}（{ev.f('market.fear_greed_label')}）",
                                 ev.ids("market.fear_greed", "market.fear_greed_label")))
        if fg <= 25:
            risks.append(_finding(f"恐懼貪婪指數 {ev.f('market.fear_greed')} 處於極度恐懼，逆向觀點偏多，但恐慌期間的下跌常伴隨流動性不足",
                                  ev.ids("market.fear_greed")))
        elif fg >= 75:
            score -= 0.5
            risks.append(_finding(f"恐懼貪婪指數 {ev.f('market.fear_greed')} 處於極度貪婪，情緒過熱", ev.ids("market.fear_greed")))
    chg = ev.v("market.total_mcap_change_24h_pct")
    if chg is not None:
        n += 1
        score += 0.5 if chg > 0 else -0.5 if chg < 0 else 0
        findings.append(_finding(f"加密貨幣總市值 {ev.f('market.total_mcap_usd')}，24 小時變化 {ev.f('market.total_mcap_change_24h_pct')}",
                                 ev.ids("market.total_mcap_usd", "market.total_mcap_change_24h_pct")))
    dom = ev.v("market.btc_dominance_pct")
    if dom is not None:
        findings.append(_finding(f"BTC 市占率 {ev.f('market.btc_dominance_pct')}", ev.ids("market.btc_dominance_pct")))
    sc = ev.v("market.stablecoin_mcap_change_7d_pct")
    if sc is not None:
        n += 1
        score += 0.5 if sc > 0 else -0.5 if sc < 0 else 0
        flow = "擴張，場內潛在購買力增加" if sc > 0 else "收縮，場內流動性減少" if sc < 0 else "持平"
        findings.append(_finding(f"穩定幣總市值 {ev.f('market.stablecoin_mcap_usd')}，7 日變化 {ev.f('market.stablecoin_mcap_change_7d_pct')}，{flow}",
                                 ev.ids("market.stablecoin_mcap_usd", "market.stablecoin_mcap_change_7d_pct")))
    if not n:
        return _out("market-context", "insufficient_data", "low", [], [], "市場總覽資料缺漏。")
    return _out("market-context", _stance_from_score(score * 2), _conf(n, score * 2), findings, risks,
                "市場總覽資料為日級或分鐘級更新，適合判斷大環境而非短線進出。")


def _portfolio(ev: Ev, base: str | None) -> dict[str, Any]:
    gross = ev.v("portfolio.gross_exposure_pct")
    positions = sorted({eid.split(".")[1] for eid in ev.by_id if eid.startswith("portfolio.") and eid.count(".") == 2})
    if not positions:
        return _out("portfolio-impact", "insufficient_data", "low", [], [],
                    "目前沒有持倉資料，無法評估持倉影響。")
    findings, risks = [], []
    for b in positions:
        side = ev.v(f"portfolio.{b}.side")
        ids = ev.ids(f"portfolio.{b}.side", f"portfolio.{b}.weight_pct", f"portfolio.{b}.pnl_pct")
        pnl = f"，未實現損益 {ev.f(f'portfolio.{b}.pnl_pct')}" if ev.has(f"portfolio.{b}.pnl_pct") else ""
        text = f"{b.upper()} 持倉方向 {side}，權重 {ev.f(f'portfolio.{b}.weight_pct')}{pnl}"
        if base and b == base.lower():
            findings.insert(0, _finding("本幣種為現有持倉：" + text, ids))
        else:
            findings.append(_finding(text, ids))
    if gross is not None:
        findings.append(_finding(f"總曝險（權重絕對值總和）{ev.f('portfolio.gross_exposure_pct')}", ev.ids("portfolio.gross_exposure_pct")))
    if base and base.lower() not in positions:
        findings.insert(0, _finding(f"目前沒有 {base} 持倉，本報告結論主要影響新部位決策", ev.ids("portfolio.gross_exposure_pct")))
    risks.append(_finding("持倉為脫敏後的權重比例，無法推估實際部位大小與保證金風險", ev.ids("portfolio.gross_exposure_pct")))
    return _out("portfolio-impact", "neutral", "medium", findings, risks, "持倉資料為手動輸入，可能與實際部位有落差。")


def _scored(skill: str, fn, evs: list[Ev], notes: str) -> dict[str, Any]:
    total, n_total = 0.0, 0
    findings, risks = [], []
    for ev in evs:
        s, f, r, n = fn(ev)
        total += s
        n_total += n
        findings += f
        risks += r
    if not n_total:
        return _out(skill, "insufficient_data", "low", [], [], "相關證據缺漏，無法判讀。")
    total = total / len(evs)
    conflict = any(x["point"] for x in risks) and total > 0
    return _out(skill, _stance_from_score(total, conflict and skill == "derivatives-positioning"), _conf(n_total, total),
                findings, risks, notes)


def _norm_dir(stance: str) -> str:
    return stance if stance in ("bullish", "bearish") else "neutral"


def _consensus(up: dict[str, dict[str, Any]]) -> tuple[str, int, int, int]:
    bull = sum(1 for o in up.values() if o.get("stance") == "bullish")
    bear = sum(1 for o in up.values() if o.get("stance") == "bearish")
    neutral = len(up) - bull - bear
    if bull > bear:
        return "bullish", bull, bear, neutral
    if bear > bull:
        return "bearish", bull, bear, neutral
    return "neutral", bull, bear, neutral


def _cross_validation(up: dict[str, dict[str, Any]]) -> dict[str, Any]:
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    if not phase1:
        return _out("cross-validation", "insufficient_data", "low", [], [], "沒有上游 skill 輸出可交叉驗證。")
    cons, bull, bear, neu = _consensus(phase1)
    matrix, findings, risks = [], [], []
    for name, o in phase1.items():
        d = _norm_dir(o.get("stance", "neutral"))
        first = (o.get("findings") or o.get("risks") or [{"point": o.get("notes") or "無發現", "evidence_ids": []}])[0]
        agrees = None if d == "neutral" or cons == "neutral" else d == cons
        matrix.append({
            "signal": SKILL_ZH.get(name, name),
            "direction": d,
            "agrees": agrees,
            "note": f"{STANCE_ZH.get(o.get('stance', ''), '')}：{first['point']}",
            "evidence_ids": list(first.get("evidence_ids") or []),
        })
    findings.append(_finding(f"第一階段 {len(phase1)} 個 skill 中，偏多 {bull} 個、偏空 {bear} 個、中性或資料不足 {neu} 個", []))
    d, c = phase1.get("derivatives-positioning"), phase1.get("cross-market-premium")
    if d and c:
        ds, cs = d.get("stance"), c.get("stance")
        if ds == "bullish" and cs in ("bearish", "neutral"):
            ids = [i for f in (d.get("findings") or [])[:1] + (c.get("findings") or [])[:1] for i in f["evidence_ids"]]
            risks.append(_finding("衍生品偏多但現貨溢價未跟上，上漲較可能由槓桿推動而非現貨買盤", ids))
        elif ds == "bearish" and cs == "bullish":
            ids = [i for f in (d.get("findings") or [])[:1] + (c.get("findings") or [])[:1] for i in f["evidence_ids"]]
            findings.append(_finding("現貨溢價偏強但合約端偏空，現貨買盤正在承接槓桿賣壓", ids))
    p = phase1.get("price-structure")
    if p and d and p.get("stance") in ("bullish", "bearish") and d.get("stance") in ("bullish", "bearish") \
            and p.get("stance") != d.get("stance"):
        ids = [i for f in (p.get("findings") or [])[:1] + (d.get("findings") or [])[:1] for i in f["evidence_ids"]]
        risks.append(_finding(f"價格結構{STANCE_ZH[p['stance']]}與衍生品部位{STANCE_ZH[d['stance']]}互相矛盾", ids))
    agree_ratio = max(bull, bear) / max(bull + bear, 1)
    stance = cons if agree_ratio >= 0.7 and cons != "neutral" else ("mixed" if bull and bear else cons)
    conf = "high" if agree_ratio >= 0.8 and max(bull, bear) >= 4 else "medium" if agree_ratio >= 0.6 and max(bull, bear) >= 2 else "low"
    return _out("cross-validation", stance, conf, findings, risks, "方向一致度以有明確方向的 skill 計算；中性與資料不足不列入分母。", matrix)


def _devils_advocate(up: dict[str, dict[str, Any]]) -> dict[str, Any]:
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    cons, *_ = _consensus(phase1)
    findings: list[dict[str, Any]] = []
    for o in phase1.values():
        for r in o.get("risks") or []:
            if r.get("evidence_ids"):
                findings.append(_finding(r["point"], r["evidence_ids"]))
    opposite = "bearish" if cons == "bullish" else "bullish" if cons == "bearish" else "neutral"
    for o in phase1.values():
        if o.get("stance") == opposite:
            for f in (o.get("findings") or [])[:1]:
                findings.append(_finding(f"與主流判斷相反的訊號：{f['point']}", f["evidence_ids"]))
    if not findings:
        findings.append(_finding("上游證據沒有明顯反向訊號，但資料僅為單一時點快照，無法排除突發事件", []))
    fail = {
        "bullish": "多方最可能的失敗方式：槓桿推動的上漲在資金費率轉負或未平倉量快速下降時失去支撐",
        "bearish": "空方最可能的失敗方式：情緒已極度悲觀，空方擁擠時一旦出現正面消息容易軋空",
        "neutral": "盤整判斷最可能的失敗方式：區間突破往往伴隨量能放大，需要即時追蹤",
    }[cons]
    risks = [_finding(fail, [])]
    return _out("devils-advocate", opposite if opposite != "neutral" else "mixed", "medium" if len(findings) >= 2 else "low",
                findings[:6], risks, "反方觀點的目的在於檢查盲點，不代表其可能性高於主流判斷。")


COIN_SECTIONS = [
    ("價格結構", ["price-structure"]),
    ("衍生品與槓桿", ["derivatives-positioning"]),
    ("跨市場與資金流", ["cross-market-premium"]),
    ("消息面", ["news-triage"]),
    ("選擇權", ["options-sentiment"]),
    ("市場情緒與總經", ["market-context"]),
]


def _section(heading: str, outs: list[dict[str, Any]], prefix_filter: str | None = None) -> dict[str, Any] | None:
    lines: list[str] = []
    ids: list[str] = []
    for o in outs:
        def keep(f: dict[str, Any]) -> bool:
            if prefix_filter is None:
                return True
            return any(i.startswith(prefix_filter) for i in f.get("evidence_ids") or [])
        fs = [f for f in o.get("findings") or [] if keep(f)]
        rs = [r for r in o.get("risks") or [] if keep(r)]
        if not fs and not rs and prefix_filter:
            continue
        who = f"{SKILL_ZH.get(o.get('skill', ''), o.get('skill', ''))}判讀" if len(outs) > 1 else "判讀"
        if lines:
            lines.append("")
        lines.append(f"**{who}：{STANCE_ZH.get(o.get('stance', ''), o.get('stance', ''))}**（信心度 {o.get('confidence')}）")
        lines.append("")
        for f in fs:
            lines.append(f"- {f['point']}")
            ids += f.get("evidence_ids") or []
        for r in rs:
            lines.append(f"- ⚠ {r['point']}")
            ids += r.get("evidence_ids") or []
        if o.get("notes") and o.get("stance") == "insufficient_data":
            lines.append(f"- {o['notes']}")
    if not lines:
        return None
    return {"heading": heading, "body_md": "\n".join(lines), "evidence_ids": list(dict.fromkeys(ids))}


SKILL_WEIGHTS = {
    "price-structure": 3.0,
    "derivatives-positioning": 2.0,
    "cross-market-premium": 1.5,
    "market-context": 1.0,
    "options-sentiment": 1.0,
    "news-triage": 1.0,
    "portfolio-impact": 0.0,
}
CONF_MULT = {"high": 1.0, "medium": 0.7, "low": 0.4}
CONF_ORDER = ["low", "medium", "high"]


def _weighted_direction(phase1: dict[str, dict[str, Any]], cv: dict[str, Any]) -> str:
    price = phase1.get("price-structure", {}).get("stance")
    if price in (None, "insufficient_data"):
        return "neutral"
    score = total = 0.0
    for name, o in phase1.items():
        w = SKILL_WEIGHTS.get(name, 1.0)
        total += w
        sign = {"bullish": 1, "bearish": -1}.get(o.get("stance", ""), 0)
        score += sign * w * CONF_MULT.get(o.get("confidence", "low"), 0.4)
    threshold = total / 3 if total else 1
    deriv = phase1.get("derivatives-positioning", {}).get("stance")
    if cv.get("stance") == "mixed" and price != deriv:
        return "neutral"
    if score > threshold and price != "bearish" and cv.get("stance") != "bearish":
        return "bullish"
    if score < -threshold and price != "bullish" and cv.get("stance") != "bullish":
        return "bearish"
    return "neutral"


def _final_confidence(direction: str, phase1: dict[str, dict[str, Any]], cv: dict[str, Any],
                      da: dict[str, Any]) -> str:
    level = CONF_ORDER.index(cv.get("confidence", "medium")) if cv.get("confidence") in CONF_ORDER else 1
    if da.get("confidence") == "high":
        level -= 1
    if any(phase1.get(n, {}).get("stance") in (None, "insufficient_data")
           for n in ("price-structure", "derivatives-positioning")):
        level -= 1
    if level >= 2:
        groups_agree = [n for n in ("cross-market-premium", "options-sentiment", "market-context", "news-triage")
                        if phase1.get(n, {}).get("stance") == direction]
        core = all(phase1.get(n, {}).get("stance") == direction
                   for n in ("price-structure", "derivatives-positioning"))
        if not (core and groups_agree):
            level = 1
    if direction == "neutral":
        level = min(level, 1)
    return CONF_ORDER[max(level, 0)]


def full_ev(ev: Ev, report_type: str) -> Ev:
    return Ev(list(ev.by_id.values()), "btc." if report_type == "daily_brief" else "")


def _headline(pe: Ev, phase1: dict[str, dict[str, Any]]) -> dict[str, Any]:
    tags: list[str] = []
    facts: list[str] = []
    who = "BTC " if pe.prefix else ""
    trend = pe.v("price.trend_1d")
    if trend in ("up", "down"):
        tags.append("日線趨勢向上" if trend == "up" else "日線趨勢向下")
        if pe.has("price.dist_ma200_pct"):
            facts.append(f"{who}日線趨勢 {trend}，距 200 日均線 {pe.f('price.dist_ma200_pct')}")
    elif trend == "range":
        tags.append("價格區間整理")
    d = phase1.get("derivatives-positioning", {})
    if any("擁擠" in r["point"] for r in d.get("risks") or []):
        tags.append("多方槓桿擁擠")
    elif any("軋空" in f["point"] for f in d.get("findings") or []):
        tags.append("空方擁擠留意軋空")
    if pe.has("deriv.funding_rate") and pe.has("deriv.oi_change_24h_pct"):
        facts.append(f"資金費率 {pe.f('deriv.funding_rate')}、未平倉量 24 小時 {pe.f('deriv.oi_change_24h_pct')}")
    c = phase1.get("cross-market-premium", {})
    if c.get("stance") == "bearish":
        tags.append("美國現貨需求偏弱")
    elif c.get("stance") == "bullish":
        tags.append("美國現貨買盤偏強")
    if pe.has("cross.coinbase_premium_adj_pct"):
        facts.append(f"扣匯差 Coinbase 溢價 {pe.f('cross.coinbase_premium_adj_pct')}")
    fg = pe.v("market.fear_greed")
    if fg is not None:
        if fg <= 25:
            tags.append("情緒極度恐懼")
        elif fg >= 75:
            tags.append("情緒極度貪婪")
        facts.append(f"恐懼貪婪指數 {pe.f('market.fear_greed')}")
    risk = ""
    rsi = pe.v("price.rsi14_1d")
    if rsi is not None and rsi <= 30:
        risk = f"主要風險是{who}日線 RSI(14) {pe.f('price.rsi14_1d')} 超賣後的技術性反彈"
    elif rsi is not None and rsi >= 70:
        risk = f"主要風險是{who}日線 RSI(14) {pe.f('price.rsi14_1d')} 超買後的回檔"
    elif any("擁擠" in r["point"] for r in d.get("risks") or []):
        risk = "主要風險是槓桿擁擠引發的連環清算"
    elif fg is not None and fg <= 25:
        risk = f"主要風險是恐懼貪婪指數 {pe.f('market.fear_greed')} 的極端情緒帶來急彈"
    return {"tags": tags, "facts": facts, "risk": risk}


def _report_writer(ctx: dict[str, Any], ev: Ev) -> dict[str, Any]:
    up: dict[str, dict[str, Any]] = ctx.get("upstream") or {}
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    cv = up.get("cross-validation") or _cross_validation(phase1)
    da = up.get("devils-advocate") or _devils_advocate(phase1)
    cons, bull, bear, neu = _consensus(phase1)
    direction = _weighted_direction(phase1, cv)
    conf = _final_confidence(direction, phase1, cv, da)
    report_type = ctx.get("report_type", "coin_deep_dive")
    base = ctx.get("base")
    name = base or "市場"
    dir_zh = {"bullish": "偏多", "bearish": "偏空", "neutral": "中性"}[direction]
    headline = _headline(full_ev(ev, report_type), phase1)
    phrase = "、".join(headline["tags"][:2]) if headline["tags"] else "訊號分歧，等待方向"
    if report_type == "daily_brief":
        title = f"每日晨報：市場{dir_zh}，{phrase}"
    else:
        title = f"{name} 深度報告：{dir_zh}，{phrase}"
    reason_text = "、".join(headline["tags"][:2]) or "各面向訊號分歧"
    summary = f"{name if not base else name + ' '}判讀{dir_zh}：{reason_text}"
    summary += f"；{headline['risk']}。" if headline["risk"] else "。"
    supporters = [SKILL_ZH.get(n, n) for n, o in phase1.items() if o.get("stance") == direction]
    gaps = [SKILL_ZH.get(n, n) for n, o in phase1.items()
            if o.get("stance") == "insufficient_data" and not (n == "options-sentiment" and base not in ("BTC", "ETH"))]
    reason = (f"{'、'.join(supporters)}支持{dir_zh}判讀" if supporters and direction != "neutral"
              else f"偏多 {bull} 個、偏空 {bear} 個面向未形成足夠優勢")
    reason += f"；交叉驗證為「{STANCE_ZH.get(cv.get('stance', ''), '')}」"
    reason += f"，{'、'.join(gaps)}資料不足。" if gaps else "。"

    key_evidence = []
    for o in phase1.values():
        for f in (o.get("findings") or [])[:1]:
            if f.get("evidence_ids"):
                key_evidence.append({"claim": f["point"], "evidence_ids": f["evidence_ids"]})
    counter = [{"point": f["point"], "evidence_ids": f["evidence_ids"]} for f in (da.get("findings") or [])[:4]]
    counter += [{"point": r["point"], "evidence_ids": r["evidence_ids"]} for r in (da.get("risks") or [])[:1]]

    pe = full_ev(ev, report_type)
    scenarios, invalidation = [], []
    hi, lo, ma20 = pe.f("price.high_30d"), pe.f("price.low_30d"), pe.f("price.ma20_1d")
    who = "BTC " if report_type == "daily_brief" else ""
    if pe.has("price.high_30d") and pe.has("price.low_30d"):
        scenarios.append({"name": "多方延續", "trigger": f"{who}價格站上 30 日高點 {hi} 且主動買賣量比維持在 1 以上",
                          "implication": "突破確認，趨勢單可順勢加碼，留意資金費率是否同步過熱",
                          "evidence_ids": pe.ids("price.high_30d", "deriv.taker_buy_sell_ratio_24h")})
        scenarios.append({"name": "基準：區間整理", "trigger": f"{who}價格在 30 日低點 {lo} 與高點 {hi} 之間來回",
                          "implication": "以區間操作為主，降低方向性部位",
                          "evidence_ids": pe.ids("price.low_30d", "price.high_30d", "price.pos_in_30d_range")})
        scenarios.append({"name": "空方延續", "trigger": f"{who}價格收在 30 日低點 {lo} 之下，且未平倉量同步擴大",
                          "implication": "新增空方部位推動下跌，多單應嚴守停損",
                          "evidence_ids": pe.ids("price.low_30d", "deriv.oi_change_24h_pct")})
        if direction == "bullish":
            invalidation.append({"condition": f"{who}價格回到 20 日均線 {ma20} 之下，並且 日線趨勢 轉為 range 或 down",
                                 "evidence_ids": pe.ids("price.ma20_1d", "price.low_30d")})
        elif direction == "bearish":
            invalidation.append({"condition": f"{who}價格重新站上 20 日均線 {ma20} 並挑戰 30 日高點 {hi}",
                                 "evidence_ids": pe.ids("price.ma20_1d", "price.high_30d")})
        else:
            invalidation.append({"condition": f"{who}價格站上 30 日高點 {hi} 或收在低點 {lo} 之下，區間判斷失效",
                                 "evidence_ids": pe.ids("price.high_30d", "price.low_30d")})
    if pe.has("deriv.funding_rate"):
        invalidation.append({"condition": f"{who}資金費率（目前 {pe.f('deriv.funding_rate')}）方向反轉，代表槓桿結構改變",
                             "evidence_ids": pe.ids("deriv.funding_rate")})

    port = phase1.get("portfolio-impact")
    portfolio_impact = None
    if port and port.get("stance") != "insufficient_data":
        items = []
        for f in port.get("findings") or []:
            for i in f.get("evidence_ids") or []:
                if i.startswith("portfolio.") and i.count(".") == 2:
                    sym = i.split(".")[1].upper() + "USDT"
                    if not any(x["symbol"] == sym for x in items):
                        items.append({"symbol": sym, "note": f"{f['point']}；本報告判讀{dir_zh}"})
        portfolio_impact = {"summary": (port.get("findings") or [{"point": port.get("notes", "")}])[0]["point"],
                            "items": items}

    sections = []
    if report_type == "daily_brief":
        plan = [("市場總覽", ["market-context"], None),
                ("BTC", ["price-structure", "derivatives-positioning"], "btc."),
                ("ETH", ["price-structure", "derivatives-positioning"], "eth."),
                ("消息面", ["news-triage"], None)]
        for heading, names, pf in plan:
            sec = _section(heading, [phase1[n] for n in names if n in phase1], pf)
            if sec:
                sections.append(sec)
        focus = [f"- {s['name']}：{s['trigger']}" for s in scenarios]
        if focus:
            sections.append({"heading": "今日關注", "body_md": "\n".join(focus),
                             "evidence_ids": list(dict.fromkeys(i for s in scenarios for i in s["evidence_ids"]))})
        if port:
            sec = _section("持倉檢視", [port])
            if sec:
                sections.append(sec)
        for n, o in phase1.items():
            if n not in ("market-context", "price-structure", "derivatives-positioning", "news-triage", "portfolio-impact"):
                sec = _section(SKILL_ZH.get(n, n), [o])
                if sec:
                    sections.append(sec)
    else:
        used = set()
        has_options = any(eid.startswith("options.") for eid in ev.by_id)
        for heading, names in COIN_SECTIONS:
            if heading == "選擇權" and not has_options:
                used.update(names)
                continue
            outs = [phase1[n] for n in names if n in phase1]
            used.update(names)
            sec = _section(heading, outs) if outs else None
            if sec:
                sections.append(sec)
        for n, o in phase1.items():
            if n not in used and n != "portfolio-impact":
                sec = _section(SKILL_ZH.get(n, n), [o])
                if sec:
                    sections.append(sec)

    return {
        "title": title,
        "summary": summary,
        "direction": direction,
        "confidence": conf,
        "confidence_reason": reason,
        "horizon": "swing",
        "key_evidence": key_evidence[:6],
        "cross_validation": cv.get("matrix") or [],
        "counter_arguments": counter,
        "scenarios": scenarios,
        "invalidation": invalidation,
        "portfolio_impact": portfolio_impact,
        "sections": sections,
        "disclaimer": DISCLAIMER,
    }


class MockProvider:
    name = "mock"
    model = MOCK_MODEL
    is_mock = True

    async def generate(self, req: LlmRequest) -> LlmResult:
        ctx = req.context
        skill = ctx.get("skill", req.step)
        evidence = ctx.get("evidence") or []
        all_evidence = ctx.get("all_evidence") or evidence
        base = ctx.get("base")
        prefixes = ["btc.", "eth."] if ctx.get("scope") == "market" else [""]
        evs = [Ev(evidence, p) for p in prefixes]
        full = Ev(all_evidence)
        up = ctx.get("upstream") or {}
        if req.schema_name == "ReportOutput":
            data = ReportOutput.model_validate(_report_writer(ctx, full)).model_dump()
        else:
            if skill == "price-structure":
                out = _scored(skill, price_structure, evs, "技術指標由程式計算；均線與 RSI 使用日線。")
            elif skill == "derivatives-positioning":
                out = _scored(skill, derivatives, evs, "衍生品資料來自 OKX USDT 永續合約；爆倉金額僅涵蓋 API 可取得的近期紀錄。")
            elif skill == "cross-market-premium":
                out = _cross(Ev(evidence))
            elif skill == "options-sentiment":
                out = _options(Ev(evidence))
            elif skill == "news-triage":
                out = _news(Ev(evidence), base)
            elif skill == "market-context":
                out = _market(Ev(evidence))
            elif skill == "portfolio-impact":
                out = _portfolio(Ev(evidence), base)
            elif skill == "cross-validation":
                out = _cross_validation(up)
            elif skill == "devils-advocate":
                out = _devils_advocate(up)
            else:
                out = _generic(skill, Ev(evidence))
            out["skill"] = skill
            data = SkillOutput.model_validate(out).model_dump()
        text = json.dumps(data, ensure_ascii=False)
        return LlmResult(text=text, data=data, model=MOCK_MODEL,
                         input_tokens=len(req.system + req.user) // 4, output_tokens=len(text) // 4)


def _generic(skill: str, ev: Ev) -> dict[str, Any]:
    findings = []
    for eid, e in list(ev.by_id.items())[:6]:
        if e.get("value") is None:
            continue
        findings.append(_finding(f"{e.get('label', eid)}：{ev.f(eid)}", [eid]))
    if not findings:
        return _out(skill, "insufficient_data", "low", [], [], "此 skill 沒有可用證據。")
    return _out(skill, "neutral", "low", findings, [], "mock 模型對此 skill 沒有專屬規則，僅列出證據。")
