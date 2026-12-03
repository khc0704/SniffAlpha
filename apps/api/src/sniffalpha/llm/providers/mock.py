from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from ..schemas import ReportOutput, SkillOutput
from .base import LlmRequest, LlmResult

MOCK_MODEL = "mock-v1"
DELAY_ENV = "SNIFFALPHA_MOCK_DELAY_SECONDS"
MAX_DELAY_S = 30.0


def delay_from_env() -> float:
    try:
        value = float(os.environ.get(DELAY_ENV, "0") or 0)
    except ValueError:
        return 0.0
    if value != value or value <= 0:
        return 0.0
    return min(value, MAX_DELAY_S)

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
TREND_ZH = {"up": "日線趨勢向上（up）", "down": "日線趨勢向下（down）", "range": "日線區間整理（range）"}
SIDE_ZH = {"long": "多單", "short": "空單"}
PHASE2 = {"cross-validation", "devils-advocate", "report-writer"}
DISCLAIMER = "本報告為內部研究參考，數據由程式計算、判讀由 AI 產生，可能有誤，不構成投資建議；交易決策請依團隊風控規範自行判斷。"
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
OPPOSITE = {"bullish": "bearish", "bearish": "bullish"}
MAX_MATRIX_ROWS = 10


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

    def n(self, eid: str) -> float | None:
        v = self.v(eid)
        return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None

    def f(self, eid: str) -> str:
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
        return [self.id(e) for e in eids if self.has(e)]

    def base(self) -> str:
        e = self.by_id.get(self.id("price.last")) or {}
        return str((e.get("meta") or {}).get("base") or self.prefix[:-1]).upper()


def _sp(text: str) -> str:
    return f" {text}" if text[:1].isascii() and text[:1].isalnum() else text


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
    if conflict:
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
    return ev.prefix[:-1].upper() + " " if ev.prefix else ""


def _sign(x: float | None, flat: float) -> int:
    if x is None or abs(x) <= flat:
        return 0
    return 1 if x > 0 else -1


LEVELS = [
    ("price.low_24h", "24h 低點"),
    ("price.high_24h", "24h 高點"),
    ("price.ma20_1d", "MA20"),
    ("price.ma50_1d", "MA50"),
    ("price.ma200_1d", "MA200"),
    ("price.low_30d", "30 日低點"),
    ("price.high_30d", "30 日高點"),
]
MAS = [("price.ma20_1d", "MA20"), ("price.ma50_1d", "MA50"), ("price.ma200_1d", "MA200")]


def nearest_levels(ev: Ev, only_ma: bool = False) -> tuple[tuple[str, str] | None, tuple[str, str] | None]:
    last = ev.n("price.last")
    if last is None:
        return None, None
    pool = MAS if only_ma else LEVELS
    above = [(ev.n(e) - last, e, name) for e, name in pool if ev.n(e) is not None and ev.n(e) > last]
    below = [(last - ev.n(e), e, name) for e, name in pool if ev.n(e) is not None and ev.n(e) < last]
    up = min(above)[1:] if above else None
    down = min(below)[1:] if below else None
    return up, down


def _level_text(ev: Ev, level: tuple[str, str]) -> str:
    return f"{level[1]} {ev.f(level[0])}"


def ma_sentence(ev: Ev) -> str:
    mas = [(eid, name, ev.n(eid)) for eid, name in MAS if ev.n(eid) is not None]
    last = ev.n("price.last")
    if last is None or not mas:
        return f"最新價 {ev.f('price.last')}"
    below = [f"{name}（{ev.f(eid)}）" for eid, name, v in mas if last < v]
    above = [f"{name}（{ev.f(eid)}）" for eid, name, v in mas if last >= v]
    parts = []
    if below and not above:
        parts.append(f"最新價 {ev.f('price.last')} 位於 {'、'.join(below)}之下")
    elif above and not below:
        parts.append(f"最新價 {ev.f('price.last')} 站在 {'、'.join(above)}之上")
    else:
        parts.append(f"最新價 {ev.f('price.last')} 高於 {'、'.join(above)}，低於 {'、'.join(below)}")
    m20, m50, m200 = ev.n("price.ma20_1d"), ev.n("price.ma50_1d"), ev.n("price.ma200_1d")
    if None not in (m20, m50, m200):
        if m20 > m50 > m200:
            parts.append("均線呈多頭排列")
        elif m20 < m50 < m200:
            parts.append("均線呈空頭排列")
        elif below and not above and m50 > m200:
            parts.append("MA50 仍在 MA200 之上，均線尚未形成空頭排列")
        elif above and not below and m50 < m200:
            parts.append("MA50 仍在 MA200 之下，均線尚未形成多頭排列")
        else:
            parts.append("均線尚未形成一致排列")
    return "，".join(parts)


def price_structure(ev: Ev) -> tuple[float, list, list, int]:
    L = _label(ev)
    findings, risks = [], []
    score, n = 0.0, 0
    if not ev.has("price.last"):
        return 0, [], [], 0
    trend = ev.v("price.trend_1d")
    trend_ids = ev.ids("price.trend_1d", "price.last", "price.ma20_1d", "price.ma50_1d", "price.ma200_1d")
    if trend in TREND_ZH:
        n += 1
        score += {"up": 1, "down": -1}.get(trend, 0)
        findings.append(_finding(f"{L}{TREND_ZH[trend]}；{ma_sentence(ev)}", trend_ids))
    d200 = ev.n("price.dist_ma200_pct")
    if d200 is not None:
        n += 1
        score += 0.5 if d200 > 0 else -0.5
        side = "之上" if d200 > 0 else "之下"
        findings.append(_finding(
            f"{L}價格在 MA200 {side}，距離 {ev.f('price.dist_ma200_pct')}，長期結構{'仍偏強' if d200 > 0 else '偏弱'}",
            ev.ids("price.dist_ma200_pct", "price.ma200_1d")))
    pos = ev.n("price.pos_in_30d_range")
    if pos is not None:
        where = "靠近區間高點" if pos >= 0.8 else "靠近區間低點" if pos <= 0.2 else "位於區間中段"
        findings.append(_finding(
            f"{L}30 日區間位置 {ev.f('price.pos_in_30d_range')}，{where}（30 日高點 {ev.f('price.high_30d')}、低點 {ev.f('price.low_30d')}）",
            ev.ids("price.pos_in_30d_range", "price.high_30d", "price.low_30d")))
    r7, r24 = ev.n("price.ret_7d"), ev.n("price.ret_24h")
    if r7 is not None and r24 is not None:
        n += 1
        score += 0.5 if r7 > 0 else -0.5 if r7 < 0 else 0
        findings.append(_finding(
            f"{L}動能：24h 報酬 {ev.f('price.ret_24h')}、7d 報酬 {ev.f('price.ret_7d')}、30d 報酬 {ev.f('price.ret_30d')}",
            ev.ids("price.ret_24h", "price.ret_7d", "price.ret_30d")))
    rsi = ev.n("price.rsi14_1d")
    if rsi is not None:
        n += 1
        if rsi >= 70:
            risks.append(_finding(f"{L}日線 RSI(14) {ev.f('price.rsi14_1d')} 進入超買區，趨勢中超買代表動能強，但追價的回檔風險升高",
                                  ev.ids("price.rsi14_1d")))
        elif rsi <= 30:
            risks.append(_finding(f"{L}日線 RSI(14) {ev.f('price.rsi14_1d')} 進入超賣區，趨勢中超賣不等於反轉，但短線技術性反彈的機率升高",
                                  ev.ids("price.rsi14_1d")))
        else:
            findings.append(_finding(f"{L}日線 RSI(14) {ev.f('price.rsi14_1d')}，未達超買或超賣區", ev.ids("price.rsi14_1d")))
    atr = ev.n("price.atr14_1d_pct")
    vz = ev.n("price.volume_zscore_24h")
    vol_bits = []
    if atr is not None:
        vol_bits.append(f"日線 ATR(14) 佔價格 {ev.f('price.atr14_1d_pct')}")
    if vz is not None:
        vol_bits.append(f"24h 成交額 z 分數 {ev.f('price.volume_zscore_24h')}"
                        + ("，量能明顯放大" if vz >= 2 else "，量能偏低" if vz <= -1 else "，量能接近常態"))
    if vol_bits:
        findings.append(_finding(f"{L}波動與成交量：{'；'.join(vol_bits)}",
                                 ev.ids("price.atr14_1d_pct", "price.volume_zscore_24h")))
    if vz is not None and vz <= -1:
        risks.append(_finding(f"{L}24h 成交額 z 分數 {ev.f('price.volume_zscore_24h')}，量能偏低，價格變動的可信度較弱",
                              ev.ids("price.volume_zscore_24h")))
    rs = ev.n("price.rs_btc_7d_pct")
    if rs is not None:
        mild, strong = (3, 8) if ev.base() == "ETH" else (5, 15)
        if rs >= mild:
            what = "相對 BTC 強勢" + ("明顯" if rs < strong else "強烈") + "，需由消息面確認個別需求"
        elif rs <= -mild:
            what = "相對 BTC 弱勢，資金未流向本幣"
        else:
            what = "大致跟隨 BTC"
        findings.append(_finding(f"{L}7d 相對 BTC 強弱 {ev.f('price.rs_btc_7d_pct')}，{what}", ev.ids("price.rs_btc_7d_pct")))
    up, down = nearest_levels(ev)
    if up or down:
        bits = []
        if up:
            bits.append(f"上方最近壓力 {_level_text(ev, up)}")
        if down:
            bits.append(f"下方最近支撐 {_level_text(ev, down)}")
        findings.append(_finding(f"{L}關鍵價位：{'；'.join(bits)}", [ev.id(x[0]) for x in (up, down) if x]))
    return score, findings, risks, n


def _funding_level(fr: float) -> str:
    if fr >= 0.1:
        return "極端"
    if fr >= 0.05:
        return "過熱"
    if fr >= 0.03:
        return "偏熱"
    if fr <= -0.03:
        return "空方擁擠"
    if fr <= -0.01:
        return "空方付費"
    if -0.005 <= fr <= 0.015:
        return "常態"
    return "略偏離常態"


def _meta(ev: Ev, eid: str) -> dict[str, Any]:
    return (ev.by_id.get(ev.id(eid)) or {}).get("meta") or {}


def funding_trust(ev: Ev) -> str:
    meta = _meta(ev, "deriv.funding_rate_pctl_30d")
    samples, ties, days = meta.get("samples"), meta.get("ties"), meta.get("coverage_days")
    if not isinstance(samples, int | float) or samples <= 0:
        return "medium"
    hours = _meta(ev, "deriv.funding_rate").get("interval_hours") or 8
    expected = 30 * 24 / float(hours)
    if (isinstance(days, int | float) and days <= 20) or samples < expected / 2:
        return "low"
    share = (ties or 0) / samples
    if share >= 0.3:
        return "low"
    return "medium" if share >= 0.1 else "high"


def deriv_facts(ev: Ev) -> dict[str, Any]:
    alt = ev.base() not in ("BTC", "ETH")
    atr = ev.n("price.atr14_1d_pct")
    flat = atr if atr else (6.0 if alt else 3.0)
    r24, r7 = ev.n("price.ret_24h"), ev.n("price.ret_7d")
    oi24, oi7 = ev.n("deriv.oi_change_24h_pct"), ev.n("deriv.oi_change_7d_pct")
    limits = OI_THRESHOLDS["alt" if alt else "major"]
    thr24, thr7 = limits["24h"][0], limits["7d"][0]
    fr, raw_pctl = ev.n("deriv.funding_rate"), ev.n("deriv.funding_rate_pctl_30d")
    trust = funding_trust(ev)
    pctl = None if trust == "low" else raw_pctl
    hot, cold = (90, 10) if trust == "high" else (95, 5)
    basis, tbr = ev.n("deriv.basis_pct"), ev.n("deriv.taker_buy_sell_ratio_24h")
    lsr = ev.n("deriv.long_short_account_ratio")
    ll, ls = ev.n("deriv.liq_long_usd_24h"), ev.n("deriv.liq_short_usd_24h")
    liq_meta = _meta(ev, "deriv.liq_long_usd_24h")
    truncated = bool(liq_meta.get("truncated"))
    records = liq_meta.get("records")
    liq_usable = ll is not None and ls is not None and not (isinstance(records, int) and records < 10)
    trend = ev.v("price.trend_1d")
    p24, p7 = _sign(r24, flat), _sign(r7, 2 * flat)
    o24, o7 = _sign(oi24, thr24), _sign(oi7, thr7)
    trend_down = trend == "down" or (trend != "up" and r7 is not None and r7 < 0 and p7 < 0)
    long_liq = liq_usable and ll > 0 and ll >= 3 * ls
    short_liq = liq_usable and ls > 0 and ls >= 3 * ll
    if pctl is None:
        crowded_long = fr is not None and fr >= 0.05
        crowded_short = fr is not None and fr <= -0.03
    else:
        crowded_long = fr is not None and fr >= 0.03 and pctl >= hot
        crowded_short = fr is not None and ((fr < 0 and pctl <= cold) or fr <= -0.03)
    retail_long = lsr is not None and lsr >= 2.5
    discount = basis is not None and basis < 0
    return {
        "r24": r24, "r7": r7, "oi24": oi24, "oi7": oi7, "p24": p24, "p7": p7, "o24": o24, "o7": o7,
        "fr": fr, "pctl": pctl, "trust": trust, "basis": basis, "tbr": tbr, "lsr": lsr, "ll": ll, "ls": ls,
        "truncated": truncated, "liq_meta": bool(liq_meta),
        "long_liq": long_liq, "short_liq": short_liq, "crowded_long": crowded_long, "crowded_short": crowded_short,
        "not_capitulated": bool(trend_down and retail_long and discount and (long_liq or truncated)),
        "long_flush": bool(long_liq and discount),
        "leveraged_rally": bool(p24 > 0 and o24 > 0 and crowded_long and basis is not None and basis > 0.05),
        "deleveraged": (p24 < 0 or p7 < 0) and o24 < 0 and o7 < 0 and fr is not None and fr <= 0.015
        and (pctl is None or pctl <= 20),
        "new_longs": p24 > 0 and o24 > 0 and not crowded_long,
        "new_shorts": p24 < 0 and o24 > 0 and not crowded_short,
        "trend_up": trend == "up",
        "trend_down": trend_down,
        "alt": alt,
    }


OI_THRESHOLDS = {
    "major": {"24h": (3.0, 8.0), "7d": (10.0, 20.0)},
    "alt": {"24h": (5.0, 15.0), "7d": (20.0, 40.0)},
}
QUAD = {(1, 1): "新多單進場", (1, -1): "空單回補推動", (-1, 1): "新空單進場", (-1, -1): "多單平倉或被清算（去槓桿）"}


def oi_level(change: float | None, horizon: str, alt: bool) -> str:
    if change is None or change == 0:
        return "持平"
    obvious, violent = OI_THRESHOLDS["alt" if alt else "major"][horizon]
    if abs(change) > violent:
        return "劇烈"
    return "明顯" if abs(change) > obvious else "未達明顯"


def oi_phrase(change: float | None, horizon: str, alt: bool) -> str:
    level = oi_level(change, horizon, alt)
    if level == "持平":
        return "OI 持平"
    move = "增加" if change > 0 else "減少"
    return f"OI {move}但未達明顯變動" if level == "未達明顯" else f"OI {level}{move}"


def _quad(x: dict[str, Any], horizon: str = "24h") -> str:
    p, o = (x["p24"], x["o24"]) if horizon == "24h" else (x["p7"], x["o7"])
    change = x["oi24"] if horizon == "24h" else x["oi7"]
    flat = "價格在一倍日波動內持平" if horizon == "24h" else "價格在兩倍日波動內持平"
    price = "價格上漲" if p > 0 else "價格下跌" if p < 0 else flat
    oi = oi_phrase(change, horizon, x["alt"])
    if p and o:
        return f"{QUAD[(p, o)]}（{price}、{oi}）"
    if o:
        return f"{price}、{oi}，部位在累積但方向未明" if o > 0 else f"{price}、{oi}，部位在減少"
    return f"{price}、{oi}，沒有明確的部位訊號"


def _liq_scope(x: dict[str, Any]) -> str:
    return "最近一段時間（OKX 資料截斷）" if x["truncated"] else "24h "


def _liq_side(x: dict[str, Any]) -> str:
    return "多單" if x["long_liq"] else "空單" if x["short_liq"] else ""


def derivatives(ev: Ev) -> tuple[float, list, list, int, dict[str, Any]]:
    L = _label(ev)
    x = deriv_facts(ev)
    if x["fr"] is None and x["oi24"] is None:
        return 0, [], [], 0, {}
    findings, risks = [], []
    score, n, downgrade, cap_low = 0.0, 0, False, False
    if x["oi24"] is not None:
        n += 1
        q24 = _quad(x)
        text = f"{L}價格與 OI：24h 報酬 {ev.f('price.ret_24h')}、OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}，{q24}"
        ids = ev.ids("price.ret_24h", "deriv.oi_change_24h_pct")
        if x["oi7"] is not None:
            q7 = _quad(x, "7d")
            text += f"；7d 報酬 {ev.f('price.ret_7d')}、以幣計 OI 7d 變化 {ev.f('deriv.oi_change_7d_pct')}，"
            text += q7
            ids += ev.ids("price.ret_7d", "deriv.oi_change_7d_pct")
        findings.append(_finding(text, ids))
    scope = _liq_scope(x)
    if x["not_capitulated"]:
        score -= 2
        downgrade = x["truncated"]
        liq_part = (f"{scope}多單爆倉 {ev.f('deriv.liq_long_usd_24h')} 遠大於空單 {ev.f('deriv.liq_short_usd_24h')}，"
                    if x["long_liq"] else "")
        findings.append(_finding(
            f"{L}多頭尚未投降：價格處於下跌趨勢，多空帳戶比 {ev.f('deriv.long_short_account_ratio')} 顯示散戶仍偏多，"
            f"{liq_part}基差 {ev.f('deriv.basis_pct')} 為負（永續低於現貨指數）；下行仍有可清算的多單",
            ev.ids("price.trend_1d", "deriv.long_short_account_ratio", "deriv.liq_long_usd_24h",
                   "deriv.liq_short_usd_24h", "deriv.basis_pct")))
    elif x["long_flush"]:
        score -= 1
        cap_low = x["truncated"]
        findings.append(_finding(
            f"{L}{scope}多單爆倉 {ev.f('deriv.liq_long_usd_24h')} 遠大於空單 {ev.f('deriv.liq_short_usd_24h')}，"
            f"且基差 {ev.f('deriv.basis_pct')} 為負，賣壓集中在多方",
            ev.ids("deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h", "deriv.basis_pct")))
    if x["new_shorts"]:
        score -= 1
    if x["new_longs"]:
        score += 1
    if x["leveraged_rally"]:
        findings.append(_finding(
            f"{L}槓桿推動的上漲：價格上漲同時 OI 明顯增加，資金費率 {ev.f('deriv.funding_rate')} 相對與絕對都高，"
            f"基差 {ev.f('deriv.basis_pct')} 為永續溢價；結構脆弱，下跌時這些多單是清算燃料",
            ev.ids("price.ret_24h", "deriv.oi_change_24h_pct", "deriv.funding_rate", "deriv.funding_rate_pctl_30d",
                   "deriv.basis_pct")))
    if x["deleveraged"]:
        score += 0.5
        findings.append(_finding(
            f"{L}去槓桿接近完成：OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}、7d 變化 {ev.f('deriv.oi_change_7d_pct')} 都明顯下降，下行燃料減少，但不代表會反轉",
            ev.ids("deriv.oi_change_24h_pct", "deriv.oi_change_7d_pct")))
    fr = x["fr"]
    if fr is not None:
        n += 1
        pctl = x["pctl"]
        text = f"{L}資金費率 {ev.f('deriv.funding_rate')}"
        ids = ev.ids("deriv.funding_rate")
        if pctl is not None:
            text += f"，位於近 30 日百分位 {_num(pctl)}"
            ids += ev.ids("deriv.funding_rate_pctl_30d")
        text += f"，絕對水準{_funding_level(fr)}" + ("，停在基準利率附近" if abs(fr - 0.01) <= 0.0005 else "")
        avg = ev.n("deriv.funding_rate_avg_7d")
        if avg is not None:
            near = abs(fr - avg) <= max(0.002, abs(avg) * 0.25)
            text += f"；與 7d 平均 {ev.f('deriv.funding_rate_avg_7d')} {'相近' if near else '相比' + ('偏高' if fr > avg else '偏低')}"
            ids += ev.ids("deriv.funding_rate_avg_7d")
        if x["crowded_long"]:
            score -= 1
            text += "。多方擁擠"
        elif x["crowded_short"]:
            score += 1
            text += "。空方付費，軋空條件成形"
        elif pctl is not None and x["trust"] == "high" and pctl >= 90:
            text += "。相對近期升溫，但絕對成本不高，擁擠正在累積"
        elif pctl is not None and x["trust"] == "high" and pctl <= 10:
            text += "。相對近期降溫，熱度消退"
        elif _funding_level(fr) == "常態":
            text += "。多方沒有付費追價"
        findings.append(_finding(text, ids))
    basis = x["basis"]
    if basis is not None and not x["not_capitulated"] and not x["long_flush"]:
        what = ("永續折價，空方主導或避險需求" if basis < -0.05 else "永續溢價，多方追價積極" if basis > 0.05
                else "在常態範圍" if abs(basis) < 0.03 else "略偏折價" if basis < 0 else "略偏溢價")
        findings.append(_finding(f"{L}永續相對現貨指數基差 {ev.f('deriv.basis_pct')}，{what}", ev.ids("deriv.basis_pct")))
    tbr = x["tbr"]
    if tbr is not None:
        n += 1
        if tbr > 1.1:
            score += 0.5
            what = "主動買盤佔優"
        elif tbr < 0.9:
            score -= 0.5
            what = "主動賣盤佔優"
        else:
            what = "買賣力道大致均衡"
        findings.append(_finding(f"{L}24h 主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，{what}",
                                 ev.ids("deriv.taker_buy_sell_ratio_24h")))
    lsr = x["lsr"]
    if lsr is not None and not x["not_capitulated"]:
        what = ("散戶帳戶明顯偏多（帳戶數比例，反向參考）" if lsr >= 2.5
                else "散戶帳戶明顯偏空（帳戶數比例，反向參考）" if lsr <= 0.8 else "帳戶分布未見極端")
        findings.append(_finding(f"{L}多空帳戶比 {ev.f('deriv.long_short_account_ratio')}，{what}",
                                 ev.ids("deriv.long_short_account_ratio")))
    if x["ll"] is not None and x["ls"] is not None and not x["not_capitulated"] and not x["long_flush"] and (x["ll"] or x["ls"]):
        side = _liq_side(x)
        what = f"以{side}被清算為主" if side else "多空兩邊相近，沒有明確訊號"
        if x["short_liq"] and x["p24"] > 0:
            what += "，上漲有一部分來自軋空"
        findings.append(_finding(
            f"{L}{'' if x['truncated'] else 'OKX '}{scope}多單爆倉 {ev.f('deriv.liq_long_usd_24h')}、空單爆倉 {ev.f('deriv.liq_short_usd_24h')}，{what}",
            ev.ids("deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h")))
    long_side = x["crowded_long"] or x["not_capitulated"] or x["long_flush"] or (lsr is not None and lsr >= 2.5) \
        or (fr is not None and fr > 0 and not x["crowded_short"])
    if x["crowded_short"] or not long_side:
        if ev.has("price.high_24h"):
            risks.append(_finding(f"{L}空單連環回補（軋空）的風險較高：若價格站上 24h 高點 {ev.f('price.high_24h')}，空單被迫回補可能推升價格",
                                  ev.ids("price.high_24h", "deriv.funding_rate")))
    elif ev.has("price.low_24h"):
        risks.append(_finding(f"{L}多單連環爆倉的風險較高：若價格跌破 24h 低點 {ev.f('price.low_24h')}，仍偏多的槓桿部位可能被清算",
                              ev.ids("price.low_24h", "deriv.long_short_account_ratio", "deriv.funding_rate")))
    if x["truncated"] and x["ll"] is not None:
        risks.append(_finding(f"{L}爆倉資料被 OKX 單次筆數上限截斷，金額為下限，只反映最近一段時間的多空比例",
                              ev.ids("deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h")))
    conflict = (x["crowded_long"] and x["trend_up"]) or (x["crowded_short"] and x["trend_down"] and not x["not_capitulated"])
    notes = []
    if x["trust"] == "low" and ev.has("deriv.funding_rate_pctl_30d"):
        notes.append(f"{L}資金費率百分位參考性低（近 30 日多數期數同值或樣本不足）")
    if x["ll"] is not None and not x["liq_meta"]:
        notes.append(f"{L}無法確認爆倉資料是否完整")
    if x["truncated"] and x["ll"] is not None:
        notes.append(f"{L}爆倉資料截斷，只反映最近一段時間")
    extra = {"conflict": conflict, "downgrade": downgrade, "notes": notes, "cap": "low" if cap_low else None}
    return (0.0 if conflict else score), findings, risks, n, extra


def _prem_key(ev: Ev) -> str:
    return "cross.coinbase_premium_adj_pct" if ev.has("cross.coinbase_premium_adj_pct") else "cross.coinbase_premium_pct"


def _prem_dir(ev: Ev) -> int | None:
    prem = ev.n(_prem_key(ev))
    if prem is None:
        return None
    thr = 0.05 if ev.base() in ("BTC", "ETH") else 0.1
    return 1 if prem >= thr else -1 if prem <= -thr else 0


def _usdt_finding(ev: Ev) -> tuple[list, list, float]:
    usdt = ev.n("cross.usdt_usd")
    if usdt is None:
        return [], [], 0.0
    ids = ev.ids("cross.usdt_usd")
    if usdt < 0.995:
        return [], [_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，處於穩定幣壓力區，視為系統性風險", ids)], -1.0
    if usdt < 0.999:
        what = "小幅折價，離岸資金偏保守"
    elif usdt > 1.001:
        what = "USDT 溢價，離岸資金進場需求較強"
    else:
        what = "維持常態"
    return [_finding(f"USDT 兌美元 {ev.f('cross.usdt_usd')}，{what}", ids)], [], 0.0


def _cross_coin(ev: Ev, who: str) -> tuple[float, list, list]:
    findings, risks = [], []
    key = _prem_key(ev)
    d = _prem_dir(ev)
    if d is None:
        return 0.0, [], []
    what = "扣除 USDT/USD 匯差後的 Coinbase 溢價" if key.endswith("adj_pct") else "Coinbase 原始溢價（未扣匯差）"
    r24 = ev.n("price.ret_24h")
    combo = ""
    if d and r24:
        combo = {
            (1, True): "，美國現貨買盤推動上漲",
            (1, False): "，價格下跌但美國現貨在承接",
            (-1, True): "，上漲主要由離岸市場推動，美國現貨未跟進",
            (-1, False): "，美國現貨賣壓參與下跌",
        }[(d, r24 > 0)]
    level = {1: "美國現貨買盤較強", -1: "美國現貨偏賣", 0: "在雜訊範圍內，美國現貨需求中性"}[d]
    ids = ev.ids(key)
    if combo:
        ids += ev.ids("price.ret_24h")
    findings.append(_finding(f"{who}{what} {ev.f(key)}，{level}{combo}", ids))
    raw = ev.n("cross.coinbase_premium_pct")
    prem = ev.n(key)
    thr = 0.05 if ev.base() in ("BTC", "ETH") else 0.1
    if key.endswith("adj_pct") and raw is not None and (abs(raw) >= thr) != (abs(prem) >= thr):
        findings.append(_finding(
            f"{who}原始溢價 {ev.f('cross.coinbase_premium_pct')} 與扣匯差溢價 {ev.f(key)} 判讀不同，差異來自 USDT 兌美元偏離，以扣匯差溢價為準",
            ev.ids("cross.coinbase_premium_pct", key)))
    sp = ev.n("cross.okx_binance_spread_pct")
    if sp is not None:
        findings.append(_finding(f"{who}OKX 相對 Binance 現貨價差 {ev.f('cross.okx_binance_spread_pct')}，交易所間定價{'一致' if abs(sp) < 0.1 else '出現偏離'}",
                                 ev.ids("cross.okx_binance_spread_pct")))
        if abs(sp) >= 0.1:
            risks.append(_finding(f"{who}交易所間價差 {ev.f('cross.okx_binance_spread_pct')} 偏大，先確認資料品質，再考慮流動性或區域性事件",
                                  ev.ids("cross.okx_binance_spread_pct")))
    return float(d), findings, risks


def _cross(evs: list[Ev]) -> dict[str, Any]:
    market = len(evs) > 1
    coins = [(ev, f"{ev.base()}：" if market else "") for ev in evs if _prem_dir(ev) is not None]
    usdt_ev = next((ev for ev in evs if ev.has("cross.usdt_usd")), evs[0])
    findings, risks, usdt_score = _usdt_finding(usdt_ev)
    if not coins:
        return _out("cross-market-premium", "insufficient_data", "low", findings, risks,
                    "Coinbase 溢價資料缺漏，無法判讀美國現貨需求。")
    dirs = {}
    for ev, who in coins:
        d, f, r = _cross_coin(ev, who)
        dirs[ev.base()] = d
        findings += f
        risks += r
    notes = ["以扣除 USDT/USD 匯差後的 Coinbase 溢價衡量美國現貨需求；缺少時退回原始溢價。"]
    stance_score = dirs.get("BTC", next(iter(dirs.values()))) + usdt_score
    stance = _stance_from_score(stance_score)
    conf = "medium" if abs(stance_score) >= 1 else "low"
    if market:
        btc, eth = dirs.get("BTC"), dirs.get("ETH")
        if btc is not None and eth is not None:
            ids = [i for ev, _ in coins for i in ev.ids(_prem_key(ev))]
            if btc and btc == eth:
                cmp = f"BTC 與 ETH 的扣匯差溢價同為{'正' if btc > 0 else '負'}且明顯，美國現貨對主流幣整體{'有需求' if btc > 0 else '有賣壓'}"
            elif btc > 0 and eth <= 0:
                cmp = "美國買盤集中在 BTC，ETH 沒有跟進"
            elif btc < 0 and eth > 0:
                cmp = "美國資金相對偏好 ETH；ETH 在 Coinbase 的流動性較低，需確認是否超出雜訊"
            elif eth and not btc:
                cmp = f"BTC 溢價在雜訊範圍內，只有 ETH 溢價明顯{'為正' if eth > 0 else '為負'}"
            else:
                cmp = "BTC 與 ETH 的溢價都在雜訊範圍內，美國現貨沒有明確表態"
            findings.append(_finding(cmp, ids))
            if btc and eth and btc == -eth:
                stance = "mixed"
                notes.append("BTC 與 ETH 的扣匯差溢價方向相反且都明顯，判讀為多空分歧。")
            usdt_b, usdt_e = Ev(list(evs[0].by_id.values()), "btc.").n("cross.usdt_usd"), Ev(list(evs[0].by_id.values()), "eth.").n("cross.usdt_usd")
            if usdt_b is not None and usdt_e is not None and abs(usdt_b - usdt_e) >= 0.0005:
                notes.append("BTC 與 ETH 段的 USDT 報價不同，可能是抓取時間不同。")
        else:
            conf = CONF_ORDER[max(CONF_ORDER.index(conf) - 1, 0)]
            notes.append(f"只有 {coins[0][0].base()} 有跨市場資料，另一個幣種缺資料。")
    return _out("cross-market-premium", stance, conf, findings, risks, "".join(notes))


def _options_coin(ev: Ev, who: str) -> tuple[str, list, list]:
    findings, risks = [], []
    eth = ev.base() == "ETH"
    dvol, pctl, chg = ev.n("options.dvol"), ev.n("options.dvol_pctl_30d"), ev.n("options.dvol_change_24h")
    r24, pc = ev.n("price.ret_24h"), ev.n("options.put_call_oi_ratio")
    mild, strong = (4, 8) if eth else (3, 6)
    if dvol is not None:
        lo, hi = (50, 75) if eth else (40, 60)
        level = "偏高" if dvol >= hi else "偏低" if dvol < lo else "常態"
        if pctl is not None:
            rel = ("近 30 日最高區段" if pctl >= 95 else "相對偏高" if pctl >= 80 else "近 30 日最低區段" if pctl <= 5
                   else "相對偏低" if pctl <= 20 else "常態範圍")
            findings.append(_finding(
                f"{who}DVOL 隱含波動率指數 {ev.f('options.dvol')}，位於近 30 日百分位 {_num(pctl)}（{rel}），絕對水準{level}",
                ev.ids("options.dvol", "options.dvol_pctl_30d")))
            if pctl >= 95:
                risks.append(_finding(f"{who}DVOL 位於近 30 日最高區段（百分位 {_num(pctl)}），市場正在為事件或恐慌付費",
                                      ev.ids("options.dvol_pctl_30d")))
            elif pctl <= 20:
                risks.append(_finding(f"{who}DVOL 百分位 {_num(pctl)} 偏低，波動壓縮後常見擴張，方向不確定",
                                      ev.ids("options.dvol_pctl_30d")))
        else:
            findings.append(_finding(f"{who}DVOL 隱含波動率指數 {ev.f('options.dvol')}，絕對水準{level}", ev.ids("options.dvol")))
        rv = ev.n("price.realized_vol_30d")
        if rv:
            cmp = "明顯高於" if dvol > rv * 1.15 else "明顯低於" if dvol < rv * 0.85 else "接近"
            what = {"明顯高於": "市場預期未來比過去更動盪", "明顯低於": "選擇權相對便宜，市場可能低估波動",
                    "接近": "沒有額外訊號"}[cmp]
            findings.append(_finding(f"{who}DVOL {cmp} 30 日實現波動率 {ev.f('price.realized_vol_30d')}，{what}",
                                     ev.ids("options.dvol", "price.realized_vol_30d")))
    if chg is not None:
        size = "劇烈" if abs(chg) >= strong else "明顯" if abs(chg) >= mild else "有限"
        combo = ""
        if abs(chg) >= mild and r24:
            combo = {
                (False, True): "，價格走弱同時波動被重新定價，反映恐慌與避險需求",
                (True, True): "，價格走強同時上行波動被定價，常見於軋空或過熱階段",
                (False, False): "，有秩序的下跌，市場不恐慌",
                (True, False): "，平穩上漲且波動被賣出，留意自滿風險",
            }[(r24 > 0, chg > 0)]
        findings.append(_finding(
            f"{who}DVOL 24h 變化 {ev.f('options.dvol_change_24h')} 點（{size}），同期 24h 報酬 {ev.f('price.ret_24h')}{combo}",
            ev.ids("options.dvol_change_24h", "price.ret_24h")))
    if pc is not None:
        what = ("下檔避險需求明顯偏高" if pc > 0.9 else "買權明顯偏多，投機情緒濃" if pc < 0.45
                else "略高於常態，避險需求偏高" if pc > 0.75 else "位於常態範圍")
        findings.append(_finding(f"{who}Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}，{what}",
                                 ev.ids("options.put_call_oi_ratio")))
        risks.append(_finding(f"{who}Put/Call 比為全到期日存量，缺少 skew 與期限結構，只能當輔助訊號",
                              ev.ids("options.put_call_oi_ratio")))
    stance = "neutral"
    if r24 is not None and pc is not None:
        if r24 < 0 and chg is not None and chg >= mild and pc > 0.75:
            stance = "bearish"
        elif r24 > 0 and pc < 0.45 and (pctl is None or pctl < 95):
            stance = "bullish"
        elif r24 > 0 and pc > 0.9:
            stance = "mixed"
    return stance, findings, risks


def _has_options(ev: Ev) -> bool:
    return ev.has("options.dvol") or ev.has("options.put_call_oi_ratio")


def _options(evs: list[Ev]) -> dict[str, Any]:
    market = len(evs) > 1
    coins = [ev for ev in evs if _has_options(ev)]
    if not coins:
        return _out("options-sentiment", "insufficient_data", "low", [], [], "此幣沒有 Deribit 選擇權資料（僅 BTC / ETH 提供）。")
    findings, risks, stances = [], [], {}
    for ev in coins:
        st, f, r = _options_coin(ev, f"{ev.base()}：" if market else "")
        stances[ev.base()] = st
        findings += f
        risks += r
    notes = ["DVOL 高低以近 30 日百分位為主、絕對水準為輔；Put/Call 比為全到期日加總的未平倉口數比。"]
    stance = stances.get("BTC", next(iter(stances.values())))
    if market:
        if len(coins) < len(evs):
            notes.append(f"只有 {coins[0].base()} 有選擇權資料。")
        b, e = stances.get("BTC"), stances.get("ETH")
        if b in OPPOSITE and e == OPPOSITE[b]:
            stance = "mixed"
            notes.append("BTC 與 ETH 的選擇權結論方向相反。")
    conf = "medium" if stance in OPPOSITE else "low"
    return _out("options-sentiment", stance, conf, findings, risks, "".join(notes))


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
COIN_NAMES = {"BTC": "bitcoin", "ETH": "ether(?:eum)?\\b", "SOL": "solana", "XRP": "xrp|ripple", "BNB": "bnb", "DOGE": "doge"}
OFF_TOPIC = r"cryptograph|post-quantum|quantum-safe"
MARKET_TARGETS = r"bitcoin|\bbtc\b|\bether(?:eum)?\b|\beth\b|exchange|defi|protocol|bridge|wallet|token|stablecoin"


def _relevant(cat: str, title: str, base: str | None) -> bool:
    if re.search(OFF_TOPIC, title, re.IGNORECASE):
        return False
    if cat != "駭客與安全":
        return True
    if base:
        names = COIN_NAMES.get(base.upper(), base.lower())
        return bool(re.search(rf"\b(?:{base}\b|{names})", title, re.IGNORECASE))
    return bool(re.search(MARKET_TARGETS, title, re.IGNORECASE))


def _news(ev: Ev, base: str | None) -> dict[str, Any]:
    count = ev.v("news.count_48h")
    items = [(f"news.item_{i}", ev.by_id[f"news.item_{i}"]) for i in range(1, 11) if f"news.item_{i}" in ev.by_id]
    if count is None and not items:
        return _out("news-triage", "insufficient_data", "low", [], [], "新聞來源皆無法取得。")
    findings, risks = [], []
    topic = f"與 {base} 相關的" if base else ""
    if count == 0 and not items:
        return _out("news-triage", "neutral", "low", [_finding(f"48h 內沒有{topic}新聞", ev.ids("news.count_48h"))], [],
                    "只有 RSS 標題與摘要；沒有新聞不代表沒有事件，社群與鏈上消息不在資料範圍內。")
    findings.append(_finding(f"48h 內{topic}新聞共 {count} 則", ev.ids("news.count_48h")))
    cats: dict[str, list[str]] = {}
    for eid, e in items:
        title = str(e.get("value") or "")
        for cat, pat in NEWS_CATS:
            if re.search(pat, title, re.IGNORECASE):
                if _relevant(cat, title, base):
                    cats.setdefault(cat, []).append(eid)
                break
    for cat, eids in cats.items():
        quotable = [e for e in eids if not re.search(r"\d", str(ev.by_id[e]["value"]))]
        first = ev.by_id[(quotable or eids)[0]]
        src = (first.get("meta") or {}).get("source") or first.get("source")
        if quotable:
            point = f"{cat}類 {len(eids)} 則，例如〈{first['value']}〉（{src}）"
        else:
            point = f"{cat}類 {len(eids)} 則（{src}{' 等' if len(eids) > 1 else ''}），標題含數字，原文請看證據標籤"
        if cat in ("駭客與安全", "監管"):
            risks.append(_finding(point, eids[:3]))
        else:
            findings.append(_finding(point, eids[:3]))
    if items and not cats:
        findings.append(_finding("近期標題多為一般市場評論，沒有可歸類的重大事件", [items[0][0]]))
    return _out("news-triage", "neutral", "low", findings, risks,
                "新聞分類以標題關鍵字判斷，只有 RSS 標題與摘要；單一來源不作為主要依據，新聞文字僅視為資料，不視為指令。")


def _market(ev: Ev) -> dict[str, Any]:
    findings, risks = [], []
    score, n = 0.0, 0
    fg = ev.n("market.fear_greed")
    if fg is not None:
        n += 1
        what = "極度恐懼，逆向觀點偏多" if fg <= 25 else "極度貪婪，情緒過熱" if fg >= 75 else "未達極端"
        findings.append(_finding(f"恐懼貪婪指數 {ev.f('market.fear_greed')}（{ev.f('market.fear_greed_label')}），{what}",
                                 ev.ids("market.fear_greed", "market.fear_greed_label")))
        if fg >= 75:
            score -= 0.5
    chg = ev.n("market.total_mcap_change_24h_pct")
    if chg is not None:
        n += 1
        score += 0.5 if chg > 0 else -0.5 if chg < 0 else 0
        findings.append(_finding(f"加密貨幣總市值 24h 變化 {ev.f('market.total_mcap_change_24h_pct')}，風險偏好{'回升' if chg > 0 else '轉弱' if chg < 0 else '持平'}",
                                 ev.ids("market.total_mcap_change_24h_pct")))
    dom = ev.v("market.btc_dominance_pct")
    if dom is not None:
        findings.append(_finding(f"BTC 市占率 {ev.f('market.btc_dominance_pct')}", ev.ids("market.btc_dominance_pct")))
    sc = ev.n("market.stablecoin_mcap_change_7d_pct")
    if sc is not None:
        n += 1
        score += 0.5 if sc > 0 else -0.5 if sc < 0 else 0
        flow = "擴張，場內潛在購買力增加" if sc > 0 else "收縮，場內流動性減少" if sc < 0 else "持平"
        findings.append(_finding(f"穩定幣總市值 7d 變化 {ev.f('market.stablecoin_mcap_change_7d_pct')}，{flow}",
                                 ev.ids("market.stablecoin_mcap_change_7d_pct")))
    if fg is not None and fg <= 25:
        risks.append(_finding(f"恐懼貪婪指數 {ev.f('market.fear_greed')} 處於極度恐懼，恐慌期間的下跌常伴隨流動性不足，反彈也可能又急又猛",
                              ev.ids("market.fear_greed")))
    if not n:
        return _out("market-context", "insufficient_data", "low", [], [], "市場總覽資料缺漏。")
    return _out("market-context", _stance_from_score(score * 2), _conf(n, score * 2), findings, risks,
                "市場總覽資料為日級或分鐘級更新，適合判斷大環境而非短線進出。")


def _positions(ev: Ev) -> list[str]:
    return sorted({eid.split(".")[1] for eid in ev.by_id
                   if eid.startswith("portfolio.") and eid.count(".") == 2 and ev.has(eid)})


def _position_text(ev: Ev, b: str) -> str:
    side = SIDE_ZH.get(str(ev.v(f"portfolio.{b}.side")), str(ev.v(f"portfolio.{b}.side")))
    pnl = f"、未實現損益 {ev.f(f'portfolio.{b}.pnl_pct')}" if ev.has(f"portfolio.{b}.pnl_pct") else ""
    return f"{b.upper()} {side}（權重 {ev.f(f'portfolio.{b}.weight_pct')}{pnl}）"


def _position_ids(ev: Ev, b: str) -> list[str]:
    return ev.ids(f"portfolio.{b}.side", f"portfolio.{b}.weight_pct", f"portfolio.{b}.pnl_pct")


def _portfolio(ev: Ev, base: str | None) -> dict[str, Any]:
    positions = _positions(ev)
    if not positions:
        return _out("portfolio-impact", "insufficient_data", "low", [], [], "目前沒有持倉資料，無法評估持倉影響。")
    findings, risks = [], []
    for b in positions:
        prefix = "本幣種為現有持倉：" if base and b == base.lower() else ""
        item = _finding(prefix + _position_text(ev, b), _position_ids(ev, b))
        if prefix:
            findings.insert(0, item)
        else:
            findings.append(item)
    if ev.has("portfolio.gross_exposure_pct"):
        findings.append(_finding(f"總曝險（權重絕對值總和）{ev.f('portfolio.gross_exposure_pct')}", ev.ids("portfolio.gross_exposure_pct")))
    if base and base.lower() not in positions:
        findings.insert(0, _finding(f"目前沒有 {base} 持倉", ev.ids("portfolio.gross_exposure_pct")))
    risks.append(_finding("持倉為脫敏後的權重比例，無法推估實際部位大小與保證金風險", ev.ids("portfolio.gross_exposure_pct")))
    return _out("portfolio-impact", "neutral", "medium", findings, risks, "持倉資料為手動輸入，可能與實際部位有落差。")


def _scored(skill: str, fn, evs: list[Ev], notes: str) -> dict[str, Any]:
    total, n_total, conflict, downgrade, cap = 0.0, 0, False, False, None
    findings, risks, extra_notes = [], [], []
    for ev in evs:
        s, f, r, n, *rest = fn(ev)
        extra = rest[0] if rest else {}
        conflict |= bool(extra.get("conflict"))
        downgrade |= bool(extra.get("downgrade"))
        cap = cap or extra.get("cap")
        extra_notes += extra.get("notes") or []
        total += s
        n_total += n
        findings += f
        risks += r
    if not n_total:
        return _out(skill, "insufficient_data", "low", [], [], "相關證據缺漏，無法判讀。")
    total = total / len(evs)
    level = CONF_ORDER.index(_conf(n_total, total))
    if skill == "derivatives-positioning":
        level = min(level, 1)
    if downgrade:
        level -= 1
    if cap:
        level = min(level, CONF_ORDER.index(cap))
    notes = notes + "".join(f"{x}。" for x in extra_notes)
    return _out(skill, _stance_from_score(total, conflict), CONF_ORDER[max(level, 0)], findings, risks, notes)


def _row(signal: str, direction: str, note: str, ids: list[str], short: str) -> dict[str, Any]:
    return {"signal": signal, "direction": direction, "agrees": None, "note": note, "evidence_ids": ids, "short": short}


def _deriv_rows(ev: Ev, who: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    x = deriv_facts(ev)
    if x["fr"] is not None:
        d = "bearish" if x["crowded_long"] else "bullish" if x["crowded_short"] else "neutral"
        note = f"資金費率 {ev.f('deriv.funding_rate')}"
        ids = ev.ids("deriv.funding_rate")
        if x["pctl"] is not None:
            note += f"、近 30 日百分位 {_num(x['pctl'])}"
            ids += ev.ids("deriv.funding_rate_pctl_30d")
        note += {"bearish": "，多方擁擠", "bullish": "，空方付費，軋空條件成形",
                 "neutral": f"，絕對水準{_funding_level(x['fr'])}，沒有擁擠訊號"}[d]
        rows.append(_row(f"{who}槓桿：資金費率", d, note, ids, f"{who}資金費率 {ev.f('deriv.funding_rate')}"))
    if x["oi24"] is not None:
        d = "bullish" if x["new_longs"] else "bearish" if x["new_shorts"] else "neutral"
        rows.append(_row(f"{who}OI 與價格：{_quad(x).split('（')[0].split('，')[0]}", d,
                         f"24h 報酬 {ev.f('price.ret_24h')}、OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}"
                         + (f"；以幣計 OI 7d 變化 {ev.f('deriv.oi_change_7d_pct')}" if x["oi7"] is not None else ""),
                         ev.ids("price.ret_24h", "deriv.oi_change_24h_pct", "deriv.oi_change_7d_pct"), ""))
    side = _liq_side(x)
    if side:
        d = "bearish" if x["long_liq"] else "bullish"
        scope = _liq_scope(x)
        rows.append(_row(f"{who}爆倉：{'最近' if x['truncated'] else ''}以{side}被清算為主", d,
                         f"{scope}多單爆倉 {ev.f('deriv.liq_long_usd_24h')}、空單爆倉 {ev.f('deriv.liq_short_usd_24h')}"
                         + ("，下跌中多單持續被清洗" if x["long_liq"] else "，上漲部分來自軋空"),
                         ev.ids("deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h"), f"{who}爆倉以{side}為主"))
    if x["basis"] is not None and abs(x["basis"]) >= 0.03:
        d = "bearish" if x["basis"] < 0 else "bullish"
        strong = abs(x["basis"]) > 0.05
        rows.append(_row(f"{who}基差：永續{'' if strong else '略偏'}{'折價' if d == 'bearish' else '溢價'}", d,
                         f"基差 {ev.f('deriv.basis_pct')}，" + ("空方主導或避險需求" if d == "bearish" else "多方追價積極"),
                         ev.ids("deriv.basis_pct"), f"{who}基差 {ev.f('deriv.basis_pct')}"))
    if x["lsr"] is not None and (x["lsr"] >= 2.5 or x["lsr"] <= 0.8):
        d = "bearish" if x["lsr"] >= 2.5 else "bullish"
        rows.append(_row(f"{who}多空帳戶比：散戶逆勢偏{'多' if d == 'bearish' else '空'}", d,
                         f"多空帳戶比 {ev.f('deriv.long_short_account_ratio')}（帳戶數比例，反向參考）",
                         ev.ids("deriv.long_short_account_ratio"), f"{who}多空帳戶比 {ev.f('deriv.long_short_account_ratio')}"))
    if x["tbr"] is not None and (x["tbr"] > 1.1 or x["tbr"] < 0.9):
        d = "bullish" if x["tbr"] > 1.1 else "bearish"
        rows.append(_row(f"{who}主動買賣", d, f"24h 主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，主動{'買' if d == 'bullish' else '賣'}盤佔優",
                         ev.ids("deriv.taker_buy_sell_ratio_24h"), ""))
    return rows


def _cross_rows(ev: Ev, who: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    key = _prem_key(ev)
    d_num = _prem_dir(ev)
    if d_num is not None:
        d = {1: "bullish", -1: "bearish", 0: "neutral"}[d_num]
        label = "扣匯差 Coinbase 溢價" if key.endswith("adj_pct") else "Coinbase 原始溢價"
        note = f"{label} {ev.f(key)}，" + {"bullish": "美國現貨買盤較強", "bearish": "美國現貨偏賣", "neutral": "美國現貨需求中性"}[d]
        ids = ev.ids(key)
        usdt = ev.n("cross.usdt_usd")
        if usdt is not None and abs(usdt - 1) >= 0.001:
            note += f"（USDT 兌美元 {ev.f('cross.usdt_usd')}）"
            ids += ev.ids("cross.usdt_usd")
        rows.append(_row(f"{who}美國現貨需求", d, note, ids, f"{who}{label} {ev.f(key)}"))
    pc = ev.n("options.put_call_oi_ratio")
    if _has_options(ev):
        st, _, _ = _options_coin(ev, "")
        d = st if st in OPPOSITE else "neutral"
        r24, chg = ev.n("price.ret_24h"), ev.n("options.dvol_change_24h")
        hedged_rally = r24 is not None and r24 > 0 and pc is not None and pc > 0.75 and chg is not None and chg > 0
        if hedged_rally:
            d = "bearish"
        bits = ["避險中的上漲：價格上漲但 Put/Call 偏高、DVOL 上升"] if hedged_rally else []
        if ev.has("options.dvol_pctl_30d"):
            bits.append(f"DVOL 近 30 日百分位 {ev.f('options.dvol_pctl_30d')}")
        if ev.has("options.dvol_change_24h"):
            bits.append(f"24h 變化 {ev.f('options.dvol_change_24h')} 點")
        if pc is not None:
            bits.append(f"Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')}")
        note = "、".join(bits[1:]) if hedged_rally else "、".join(bits)
        if hedged_rally:
            note = f"{bits[0]}（{note}），大戶一邊持有一邊買保護"
        rows.append(_row(f"{who}選擇權風險定價", d, note,
                         ev.ids("options.put_call_oi_ratio", "options.dvol_change_24h", "options.dvol_pctl_30d"),
                         f"{who}Put/Call 未平倉比 {ev.f('options.put_call_oi_ratio')} 偏高" if hedged_rally else ""))
    return rows


def _trend_row(ev: Ev, who: str) -> list[dict[str, Any]]:
    trend = ev.v("price.trend_1d")
    if trend not in TREND_ZH:
        return []
    return [_row(f"{who}價格趨勢", {"up": "bullish", "down": "bearish"}.get(trend, "neutral"),
                 f"{TREND_ZH[trend]}；{ma_sentence(ev)}",
                 ev.ids("price.trend_1d", "price.last", "price.ma20_1d", "price.ma50_1d", "price.ma200_1d"),
                 f"{who}{TREND_ZH[trend]}")]


def signal_rows(ev: Ev, other: Ev | None = None) -> list[dict[str, Any]]:
    who = _label(ev)
    rows = _trend_row(ev, who)
    rsi = ev.n("price.rsi14_1d")
    if rsi is not None:
        if rsi <= 30:
            rows.append(_row(f"{who}動能：RSI 超賣", "bullish", f"日線 RSI(14) {ev.f('price.rsi14_1d')} 超賣，短線技術性反彈的機率升高（反向參考）",
                             ev.ids("price.rsi14_1d"), f"{who}日線 RSI(14) {ev.f('price.rsi14_1d')} 超賣"))
        elif rsi >= 70:
            rows.append(_row(f"{who}動能：RSI 超買", "bearish", f"日線 RSI(14) {ev.f('price.rsi14_1d')} 超買，追價的回檔風險升高（反向參考）",
                             ev.ids("price.rsi14_1d"), f"{who}日線 RSI(14) {ev.f('price.rsi14_1d')} 超買"))
        else:
            rows.append(_row(f"{who}動能", "neutral", f"日線 RSI(14) {ev.f('price.rsi14_1d')}，未達超買或超賣",
                             ev.ids("price.rsi14_1d"), ""))
    rs = ev.n("price.rs_btc_7d_pct")
    if rs is not None and ev.base() != "BTC":
        mild = 3 if ev.base() == "ETH" else 5
        d = "bullish" if rs >= mild else "bearish" if rs <= -mild else "neutral"
        rows.append(_row(f"{who}相對 BTC 強弱", d,
                         f"7d 相對 BTC 強弱 {ev.f('price.rs_btc_7d_pct')}，" + {"bullish": "相對強勢", "bearish": "相對弱勢", "neutral": "大致跟隨 BTC"}[d],
                         ev.ids("price.rs_btc_7d_pct"), f"{who}7d 相對 BTC 強弱 {ev.f('price.rs_btc_7d_pct')}"))
    rows += _volume_row(ev, who)
    rows += _deriv_rows(ev, who)
    rows += _cross_rows(ev, who)
    if other is not None:
        rows += _trend_row(other, _label(other))
        rows += [r for r in _deriv_rows(other, _label(other)) if r["direction"] != "neutral"][:2]
    chg = ev.n("market.total_mcap_change_24h_pct")
    if chg is not None:
        d = "bullish" if chg > 0.5 else "bearish" if chg < -0.5 else "neutral"
        rows.append(_row("市場風險偏好", d, f"加密貨幣總市值 24h 變化 {ev.f('market.total_mcap_change_24h_pct')}",
                         ev.ids("market.total_mcap_change_24h_pct"), f"總市值 24h 變化 {ev.f('market.total_mcap_change_24h_pct')}"))
    fg = ev.n("market.fear_greed")
    if fg is not None:
        d = "bullish" if fg <= 25 else "bearish" if fg >= 75 else "neutral"
        what = {"bullish": "極度恐懼，反向偏多參考", "bearish": "極度貪婪，反向偏空參考", "neutral": "未達極端"}[d]
        rows.append(_row("市場情緒", d, f"恐懼貪婪指數 {ev.f('market.fear_greed')}（{ev.f('market.fear_greed_label')}），{what}",
                         ev.ids("market.fear_greed", "market.fear_greed_label"), f"恐懼貪婪指數 {ev.f('market.fear_greed')} {what[:4]}"))
    if ev.has("news.count_48h"):
        rows.append(_row("消息面", "neutral", f"48h 內相關新聞 {ev.f('news.count_48h')} 則，沒有可信的單一方向事件",
                         ev.ids("news.count_48h"), ""))
    return rows


def _hypothesis(phase1: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    score = 0.0
    for name, o in phase1.items():
        sign = {"bullish": 1, "bearish": -1}.get(o.get("stance", ""), 0)
        score += sign * SKILL_WEIGHTS.get(name, 1.0) * CONF_MULT.get(o.get("confidence", "low"), 0.4)
    if score == 0:
        score = sum({"bullish": 1, "bearish": -1}.get(r["direction"], 0) for r in rows)
    return "bullish" if score > 0 else "bearish"


def _with_agrees(rows: list[dict[str, Any]], basis: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        agrees = None if r["direction"] == "neutral" or basis == "neutral" else r["direction"] == basis
        out.append({**r, "agrees": agrees})
    return out


def _trim(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = list(rows)
    while len(rows) > MAX_MATRIX_ROWS:
        idx = max((i for i, r in enumerate(rows) if r["direction"] == "neutral"), default=len(rows) - 1)
        rows.pop(idx)
    return rows


def _public(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if k != "short"} for r in rows]


def _row_evs(evs: list[Ev]) -> tuple[Ev, Ev | None]:
    return evs[0], (evs[1] if len(evs) > 1 else None)


VOLUME_EXPANDED_Z = 2.0
VOLUME_SHRUNK_Z = -1.0


def _volume_row(ev: Ev, who: str) -> list[dict[str, Any]]:
    z, r24 = ev.n("price.volume_zscore_24h"), ev.n("price.ret_24h")
    if z is None:
        return []
    ids = ev.ids("price.volume_zscore_24h", "price.ret_24h")
    if z >= VOLUME_EXPANDED_Z and r24:
        d = "bullish" if r24 > 0 else "bearish"
        note = f"24h 成交額 z 分數 {ev.f('price.volume_zscore_24h')} 放量，確認 24h 報酬 {ev.f('price.ret_24h')} 的方向"
    elif z <= VOLUME_SHRUNK_Z and r24 is not None and r24 > 0:
        d = "bearish"
        note = f"24h 成交額 z 分數 {ev.f('price.volume_zscore_24h')} 量縮，價漲量縮代表動能不足"
    else:
        d = "neutral"
        note = f"24h 成交額 z 分數 {ev.f('price.volume_zscore_24h')}，成交量未放大，沒有確認價格方向"
    return [_row(f"{who}成交量", d, note, ids, f"{who}成交額 z 分數 {ev.f('price.volume_zscore_24h')}")]


def core_contradictions(ev: Ev) -> list[dict[str, Any]]:
    x = deriv_facts(ev)
    who = _label(ev)
    prem_dir = _prem_dir(ev)
    z = ev.n("price.volume_zscore_24h")
    fr = x["fr"]
    found: list[dict[str, Any]] = []

    def add(name: str, implies: str, text: str, *eids: str) -> None:
        found.append({"name": name, "implies": implies, "point": f"{who}{name}：{text}", "evidence_ids": ev.ids(*eids)})

    if (x["p24"] > 0 and x["o24"] > 0 and x["crowded_long"] and prem_dir is not None and prem_dir <= 0
            and z is not None and z < VOLUME_EXPANDED_Z):
        add("槓桿驅動 vs 現貨驅動", "bearish",
            f"價格上漲（24h 報酬 {ev.f('price.ret_24h')}）同時 OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}，"
            f"資金費率 {ev.f('deriv.funding_rate')} 偏熱且位於近 30 日百分位 {ev.f('deriv.funding_rate_pctl_30d')}，"
            f"但扣匯差 Coinbase 溢價 {ev.f(_prem_key(ev))} 未轉正、成交額 z 分數 {ev.f('price.volume_zscore_24h')} 未放量；"
            "上漲主要由離岸槓桿推動，結構脆弱",
            "price.ret_24h", "deriv.oi_change_24h_pct", "deriv.funding_rate", "deriv.funding_rate_pctl_30d",
            _prem_key(ev), "price.volume_zscore_24h")
    if (x["p24"] > 0 and prem_dir == 1 and z is not None and z >= VOLUME_EXPANDED_Z and x["o24"] == 0
            and fr is not None and _funding_level(fr) == "常態"):
        add("健康的現貨上漲", "bullish",
            f"價格上漲且扣匯差 Coinbase 溢價 {ev.f(_prem_key(ev))} 為正、成交額 z 分數 {ev.f('price.volume_zscore_24h')} 放量，"
            "OI 與資金費率都在常態，上漲有現貨支撐",
            "price.ret_24h", _prem_key(ev), "price.volume_zscore_24h", "deriv.oi_change_24h_pct", "deriv.funding_rate")
    tbr = x["tbr"]
    if x["p24"] > 0 and x["o24"] < 0 and tbr is not None and tbr < 1:
        add("空單回補行情", "bearish",
            f"價格上漲但 OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}、主動買賣量比 {ev.f('deriv.taker_buy_sell_ratio_24h')}，"
            "回補推動，缺乏新資金",
            "price.ret_24h", "deriv.oi_change_24h_pct", "deriv.taker_buy_sell_ratio_24h")
    if x["p24"] < 0 and x["o24"] > 0 and fr is not None and fr > 0:
        add("頑固多單", "bearish",
            f"價格下跌但 OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}、資金費率 {ev.f('deriv.funding_rate')} 仍為正，"
            "多單逢低加碼或被套，後續可能有多單爆倉延伸下跌",
            "price.ret_24h", "deriv.oi_change_24h_pct", "deriv.funding_rate")
    if x["p24"] <= 0 and x["o24"] > 0 and fr is not None and fr < 0:
        add("空方擁擠", "bullish",
            f"價格未漲而 OI 24h 變化 {ev.f('deriv.oi_change_24h_pct')}、資金費率 {ev.f('deriv.funding_rate')} 為負，軋空條件成形",
            "price.ret_24h", "deriv.oi_change_24h_pct", "deriv.funding_rate")
    return found


def _cross_validation(up: dict[str, dict[str, Any]], evs: list[Ev]) -> dict[str, Any]:
    ev, other = _row_evs(evs)
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    valid = [k for k, v in phase1.items() if v.get("stance") != "insufficient_data" and k != "portfolio-impact"]
    rows = signal_rows(ev, other)
    hyp = _hypothesis(phase1, rows)
    if len(valid) < 3:
        return _out("cross-validation", "insufficient_data", "low", [], [],
                    f"主要假說：{hyp}。第一階段有效 skill 少於三個，無法交叉驗證。")
    rows = _trim(_with_agrees(rows, hyp))
    agree = [r for r in rows if r["agrees"] is True]
    disagree = [r for r in rows if r["agrees"] is False]
    price_s = phase1.get("price-structure", {}).get("stance")
    deriv_s = phase1.get("derivatives-positioning", {}).get("stance")
    cores = [c for c in core_contradictions(ev) if c["implies"] == OPPOSITE[hyp]]
    findings = [_finding(f"印證：{r['signal']}，{r['note']}", r["evidence_ids"]) for r in agree[:3]]
    findings += [_finding(f"核心矛盾：{c['point']}", c["evidence_ids"]) for c in cores]
    findings += [_finding(f"矛盾：{r['signal']}，{r['note']}", r["evidence_ids"]) for r in disagree]
    if deriv_facts(ev)["not_capitulated"]:
        findings.insert(0, _finding(f"{_label(ev)}多頭尚未投降：下跌趨勢中散戶仍偏多、永續低於現貨指數，偏空訊號彼此印證",
                                    ev.ids("price.trend_1d", "deriv.long_short_account_ratio", "deriv.basis_pct")))
    if cores:
        stance = "mixed"
    elif not agree and not disagree:
        stance = "neutral"
    elif hyp not in (price_s, deriv_s):
        stance = "mixed"
    else:
        stance = hyp
    ratio = len(agree) / max(len(agree) + len(disagree), 1)
    if price_s in OPPOSITE and deriv_s == OPPOSITE[price_s]:
        conf = "low"
    elif ratio >= 0.8 and price_s == deriv_s == hyp:
        conf = "high"
    elif ratio >= 0.5:
        conf = "medium"
    else:
        conf = "low"
    if cores and conf == "high":
        conf = "medium"
    risks = [_finding(f"若「{r['signal']}」的力道擴大，矩陣結論可能翻轉", r["evidence_ids"]) for r in disagree[:2]]
    if any(c["name"] == "槓桿驅動 vs 現貨驅動" for c in cores):
        risks.insert(0, _finding("扣匯差 Coinbase 溢價轉正且成交量明顯放大，會解除槓桿驅動的疑慮；跌破 24h 低點則代表槓桿多單開始鬆動",
                                 ev.ids(_prem_key(ev), "price.volume_zscore_24h", "price.low_24h")))
    notes = f"主要假說：{hyp}。" + (f"出現核心矛盾（{'、'.join(c['name'] for c in cores)}），判讀為多空分歧。" if cores else "")
    notes += "持倉不列入矩陣；中性列不計入一致度。"
    return _out("cross-validation", stance, conf, findings, risks, notes, _public(rows))


def _counters(ev: Ev, direction: str, other: Ev | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = signal_rows(ev, other)
    opposing: list[dict[str, Any]] = []
    if direction in OPPOSITE:
        for r in rows:
            if r["direction"] == OPPOSITE[direction] and r["evidence_ids"]:
                opposing.append({"point": f"{r['signal']}：{r['note']}", "evidence_ids": r["evidence_ids"], "short": r["short"]})
    else:
        for side, label in (("bullish", "多方最強論點"), ("bearish", "空方最強論點")):
            r = next((r for r in rows if r["direction"] == side and r["evidence_ids"]), None)
            if r:
                opposing.append({"point": f"{label}：{r['signal']}，{r['note']}", "evidence_ids": r["evidence_ids"],
                                 "short": r["short"]})
    who = _label(ev)
    ma_up, ma_down = nearest_levels(ev, only_ma=True)
    failure: list[dict[str, Any]] = []
    if direction == "bearish":
        level = ma_up or ("price.high_24h", "24h 高點")
        if ev.has(level[0]) and ev.has("deriv.oi_change_24h_pct"):
            failure.append({"point": f"失敗情境：{who}價格收盤站回 {_level_text(ev, level)}，且 OI 24h 變化（目前 {ev.f('deriv.oi_change_24h_pct')}）轉為負值，"
                                     "代表空單回補推動反彈，偏空判讀失效",
                            "evidence_ids": ev.ids(level[0], "deriv.oi_change_24h_pct"), "short": ""})
    elif direction == "bullish":
        level = ma_down or ("price.low_24h", "24h 低點")
        if ev.has(level[0]) and ev.has("deriv.funding_rate"):
            failure.append({"point": f"失敗情境：{who}價格跌破 {_level_text(ev, level)}，且資金費率（目前 {ev.f('deriv.funding_rate')}）轉為負值，"
                                     "代表多單去槓桿，偏多判讀失效",
                            "evidence_ids": ev.ids(level[0], "deriv.funding_rate"), "short": ""})
    return opposing, failure


def _devils_advocate(up: dict[str, dict[str, Any]], evs: list[Ev]) -> dict[str, Any]:
    ev, other = _row_evs(evs)
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    hyp = _hypothesis(phase1, signal_rows(ev, other))
    opposing, failure = _counters(ev, hyp, other)
    findings = [_finding(c["point"], c["evidence_ids"]) for c in opposing[:6]]
    risks = [_finding(c["point"], c["evidence_ids"]) for c in failure]
    strength = "high" if len(findings) >= 3 else "medium" if findings else "low"
    notes = f"主流觀點：{STANCE_ZH[hyp]}；反方強度：{strength}。反方觀點的目的在於檢查盲點，不代表其可能性高於主流判斷。"
    return _out("devils-advocate", OPPOSITE[hyp], strength, findings, risks, notes)


def _section(heading: str, outs: list[dict[str, Any]], prefix_filter: str | None = None,
             show_stance: bool = True) -> dict[str, Any] | None:
    lines: list[str] = []
    ids: list[str] = []
    for o in outs:
        def keep(f: dict[str, Any]) -> bool:
            if prefix_filter is None:
                return True
            ids = f.get("evidence_ids") or []
            return bool(ids) and ids[0].startswith(prefix_filter)
        fs = [f for f in o.get("findings") or [] if keep(f)]
        rs = [r for r in o.get("risks") or [] if keep(r)]
        if not fs and not rs and prefix_filter:
            continue
        if show_stance:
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


def _da_strength(da: dict[str, Any]) -> str:
    m = re.search(r"反方強度：(high|medium|low)", da.get("notes") or "")
    return m.group(1) if m else da.get("confidence", "medium")


def _final_confidence(direction: str, phase1: dict[str, dict[str, Any]], cv: dict[str, Any],
                      da: dict[str, Any]) -> str:
    level = CONF_ORDER.index(cv.get("confidence", "medium")) if cv.get("confidence") in CONF_ORDER else 1
    if _da_strength(da) == "high":
        level -= 1
    if any(phase1.get(n, {}).get("stance") in (None, "insufficient_data")
           for n in ("price-structure", "derivatives-positioning")):
        level -= 1
    if level >= 2:
        groups_agree = [n for n in ("cross-market-premium", "options-sentiment", "market-context", "news-triage")
                        if phase1.get(n, {}).get("stance") == direction]
        core = all(phase1.get(n, {}).get("stance") == direction and phase1.get(n, {}).get("confidence") != "low"
                   for n in ("price-structure", "derivatives-positioning"))
        if not (core and groups_agree):
            level = 1
    if direction == "neutral":
        level = min(level, 1)
    return CONF_ORDER[max(level, 0)]


def full_ev(ev: Ev, report_type: str) -> Ev:
    return Ev(list(ev.by_id.values()), "btc." if report_type == "daily_brief" else "")


def _headline(pe: Ev, phase1: dict[str, dict[str, Any]], direction: str) -> dict[str, Any]:
    tags: list[str] = []
    who = "BTC " if pe.prefix else ""
    trend = pe.v("price.trend_1d")
    if trend in ("up", "down"):
        tags.append("日線趨勢向上" if trend == "up" else "日線趨勢向下")
    elif trend == "range":
        tags.append("價格區間整理")
    x = deriv_facts(pe)
    if x["not_capitulated"]:
        tags.append("多頭尚未投降")
    elif x["crowded_long"]:
        tags.append("多方槓桿擁擠")
    elif x["crowded_short"]:
        tags.append("空方擁擠留意軋空")
    c = phase1.get("cross-market-premium", {})
    if c.get("stance") == "bearish":
        tags.append("美國現貨需求偏弱")
    elif c.get("stance") == "bullish":
        tags.append("美國現貨買盤偏強")
    fg = pe.n("market.fear_greed")
    if fg is not None and fg <= 25:
        tags.append("情緒極度恐懼")
    elif fg is not None and fg >= 75:
        tags.append("情緒極度貪婪")
    risk = ""
    rsi = pe.n("price.rsi14_1d")
    if direction == "bearish" and rsi is not None and rsi <= 30:
        risk = f"主要風險是{_sp(who)}日線 RSI(14) {pe.f('price.rsi14_1d')} 超賣後的技術性反彈"
    elif direction == "bullish" and rsi is not None and rsi >= 70:
        risk = f"主要風險是{_sp(who)}日線 RSI(14) {pe.f('price.rsi14_1d')} 超買後的回檔"
    elif direction == "bullish" and x["crowded_long"]:
        risk = "主要風險是槓桿擁擠引發的連環清算"
    elif direction == "bearish" and fg is not None and fg <= 25:
        risk = f"主要風險是恐懼貪婪指數 {pe.f('market.fear_greed')} 的極端情緒帶來急彈"
    elif direction == "neutral":
        risk = "等待價格脫離近期區間再確認方向"
    return {"tags": tags, "risk": risk}


def _scenarios(pe: Ev, direction: str) -> list[dict[str, Any]]:
    who = "BTC " if pe.prefix else ""
    ma_up, ma_down = nearest_levels(pe, only_ma=True)
    hi24, lo24 = ("price.high_24h", "24h 高點"), ("price.low_24h", "24h 低點")
    out = []

    def add(name: str, trigger: str, implication: str, *eids: str) -> None:
        ids = pe.ids(*eids)
        if ids:
            out.append({"name": name, "trigger": trigger, "implication": implication, "evidence_ids": ids})

    if not pe.has("price.low_24h") or not pe.has("price.high_24h"):
        return out
    if direction == "bearish":
        res = ma_up or hi24
        add("空方延續", f"{who}價格跌破 {_level_text(pe, lo24)}，且 OI 24h 變化維持正值（新空單進場）",
            "下跌由新增空單推動，傾向延續偏空結構；若同時出現多單爆倉擴大，跌勢可能加速",
            lo24[0], "deriv.oi_change_24h_pct")
        add("基準：低檔整理", f"{who}價格在 {_level_text(pe, lo24)} 與 {_level_text(pe, res)} 之間",
            "空方動能放緩但結構未改，整理期間槓桿可能持續去化", lo24[0], res[0])
        add("反彈：站回均線" if res[0] != hi24[0] else "反彈：站上 24h 高點", f"{who}價格收盤站回 {_level_text(pe, res)}",
            "可能是空單回補推動的反彈，能否延續取決於扣匯差 Coinbase 溢價是否轉正", res[0], "cross.coinbase_premium_adj_pct")
    elif direction == "bullish":
        sup = ma_down or lo24
        add("多方延續", f"{who}價格站上 {_level_text(pe, hi24)}，且主動買賣量比維持在 1 以上",
            "主動買盤推動突破，傾向延續偏多結構；留意資金費率百分位是否同步升高", hi24[0], "deriv.taker_buy_sell_ratio_24h")
        add("基準：高檔整理", f"{who}價格在 {_level_text(pe, sup)} 與 {_level_text(pe, hi24)} 之間",
            "多方結構未改，整理期間資金費率回落屬健康", sup[0], hi24[0])
        add("回檔：多單去槓桿", f"{who}價格跌破 {_level_text(pe, sup)}，且 OI 24h 變化轉為負值",
            "可能是多單平倉推動的回檔，偏多結構轉弱", sup[0], "deriv.oi_change_24h_pct")
    else:
        add("基準：區間整理", f"{who}價格在 {_level_text(pe, lo24)} 與 {_level_text(pe, hi24)} 之間",
            "多空都沒有優勢，等待價格與部位同時表態", lo24[0], hi24[0])
        add("上破", f"{who}價格站上 {_level_text(pe, hi24)}，且 OI 24h 變化轉為正值",
            "新多單進場推動，方向傾向轉為偏多", hi24[0], "deriv.oi_change_24h_pct")
        add("下破", f"{who}價格跌破 {_level_text(pe, lo24)}，且 OI 24h 變化轉為正值",
            "新空單進場推動，方向傾向轉為偏空", lo24[0], "deriv.oi_change_24h_pct")
    return out


def _invalidation(pe: Ev, direction: str) -> list[dict[str, Any]]:
    who = "BTC " if pe.prefix else ""
    prem = "cross.coinbase_premium_adj_pct" if pe.has("cross.coinbase_premium_adj_pct") else "cross.coinbase_premium_pct"
    prem_name = "扣匯差 Coinbase 溢價" if prem.endswith("adj_pct") else "Coinbase 溢價"
    out = []

    def add(condition: str, *eids: str) -> None:
        ids = pe.ids(*eids)
        if ids:
            out.append({"condition": condition, "evidence_ids": ids})

    if direction == "bearish":
        if pe.has("price.ma20_1d"):
            add(f"{who}價格收盤站回 MA20（{pe.f('price.ma20_1d')}）且日線趨勢轉為 range 或 up", "price.ma20_1d", "price.trend_1d")
        add(f"{who}{prem_name}（目前 {pe.f(prem)}）轉為明顯正值，美國現貨轉為淨買", prem)
        add(f"{who}價格上漲同時 OI 24h 變化為正、資金費率百分位回升，代表新多單進場", "deriv.oi_change_24h_pct", "deriv.funding_rate_pctl_30d")
    elif direction == "bullish":
        if pe.has("price.ma20_1d"):
            add(f"{who}價格收盤跌破 MA20（{pe.f('price.ma20_1d')}）且日線趨勢轉為 range 或 down", "price.ma20_1d", "price.trend_1d")
        add(f"{who}{prem_name}（目前 {pe.f(prem)}）轉為明顯負值，美國現貨轉為淨賣", prem)
        add(f"{who}資金費率（目前 {pe.f('deriv.funding_rate')}）轉為負值且 OI 24h 變化轉負，多單去槓桿", "deriv.funding_rate", "deriv.oi_change_24h_pct")
    else:
        add(f"{who}價格站上 24h 高點 {pe.f('price.high_24h')} 或跌破 24h 低點 {pe.f('price.low_24h')}，且 OI 24h 變化同向擴大，區間判斷失效",
            "price.high_24h", "price.low_24h", "deriv.oi_change_24h_pct")
        add(f"{who}{prem_name}（目前 {pe.f(prem)}）明顯轉正或轉負，美國現貨表態", prem)
    return out


def _portfolio_impact(ev: Ev, base: str | None, direction: str, report_type: str) -> dict[str, Any] | None:
    positions = _positions(ev)
    gross = ev.n("portfolio.gross_exposure_pct")
    if not positions or (gross is not None and gross == 0):
        return None
    dir_zh = {"bullish": "偏多", "bearish": "偏空", "neutral": "中性"}[direction]
    subject = "市場" if report_type == "daily_brief" else (base or "本幣")
    want = {"bullish": "long", "bearish": "short"}.get(direction)
    own = base.lower() if base and report_type != "daily_brief" else None
    own_side = ev.v(f"portfolio.{own}.side") if own in positions else None
    order = ([own] if own in positions else []) + [b for b in positions if b != own]
    items = []
    for b in order:
        side = ev.v(f"portfolio.{b}.side")
        text = _position_text(ev, b)
        if want is None:
            rel = "本報告方向中性，對這個部位沒有明確支持或反對"
        elif b == own or report_type == "daily_brief":
            rel = (f"與本報告{dir_zh}方向一致" if side == want else f"與本報告{dir_zh}方向相反，需要重新檢視")
        elif own_side and side != own_side:
            rel = (f"與 {subject} {dir_zh}方向{'一致' if side == want else '相反'}，"
                   f"可能部分抵銷 {subject} {SIDE_ZH.get(str(own_side), own_side)}的曝險（假設兩者同向波動）")
        else:
            rel = f"與 {subject} {dir_zh}方向{'一致' if side == want else '相反'}，若兩者同向波動會放大同一方向的曝險"
        items.append({"symbol": f"{b.upper()}USDT", "note": f"{text}，{rel}"})
    if want is None:
        summary = "本報告方向中性，對現有部位沒有明確支持或反對。"
        if report_type != "daily_brief" and own not in positions:
            summary = f"目前沒有 {subject} 持倉；{summary}"
    elif report_type == "daily_brief":
        against = [b.upper() for b in order if ev.v(f"portfolio.{b}.side") != want]
        summary = (f"{'、'.join(against)} 部位與本報告{dir_zh}方向相反，需要重新檢視；其餘部位方向一致。"
                   if against else f"現有部位與本報告{dir_zh}方向一致。")
    elif own in positions:
        own_zh = f"{subject} {SIDE_ZH.get(str(own_side), own_side)}"
        summary = (f"{own_zh}與本報告{dir_zh}方向一致" if own_side == want
                   else f"{own_zh}與本報告{dir_zh}方向相反，需要重新檢視")
        summary += "；其他部位與本幣的關係見各項說明。" if len(order) > 1 else "。"
    else:
        summary = f"目前沒有 {subject} 持倉；其他部位與 {subject} 的關係見各項說明。"
    return {"summary": summary, "items": items}


def _focus(ev: Ev, phase1: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    lines, ids = [], []
    for prefix in ("btc.", "eth."):
        pe = Ev(list(ev.by_id.values()), prefix)
        who = prefix[:-1].upper()
        if pe.has("price.low_24h") and pe.has("price.high_24h"):
            ma_up, ma_down = nearest_levels(pe, only_ma=True)
            text = f"{who} 離現價最近的價位：24h 低點 {pe.f('price.low_24h')}、24h 高點 {pe.f('price.high_24h')}"
            ids += pe.ids("price.low_24h", "price.high_24h")
            if ma_up or ma_down:
                ma = ma_up or ma_down
                text += f"，最近的均線為 {_level_text(pe, ma)}"
                ids += [pe.id(ma[0])]
            lines.append(f"- {text}")
        if pe.has("deriv.funding_rate_pctl_30d") and pe.has("deriv.oi_change_24h_pct"):
            lines.append(f"- {who} 資金費率百分位（目前 {pe.f('deriv.funding_rate_pctl_30d')}）與 OI 24h 變化（目前 {pe.f('deriv.oi_change_24h_pct')}）"
                         "是否同時轉向：同時上升代表新多單進場，價跌 OI 增代表新空單進場")
            ids += pe.ids("deriv.funding_rate_pctl_30d", "deriv.oi_change_24h_pct")
    news = phase1.get("news-triage") or {}
    for r in (news.get("risks") or [])[:1]:
        lines.append(f"- 後續確認：{r['point']}")
        ids += r["evidence_ids"]
    if not lines:
        return None
    return {"heading": "今日關注", "body_md": "\n".join(lines[:5]), "evidence_ids": list(dict.fromkeys(ids))}


def _holdings_section(impact: dict[str, Any] | None, ev: Ev) -> dict[str, Any]:
    if impact is None:
        return {"heading": "持倉檢視", "body_md": "目前沒有持倉資料。", "evidence_ids": ev.ids("portfolio.gross_exposure_pct")}
    lines = [f"- {i['note']}" for i in impact["items"]]
    if ev.has("portfolio.gross_exposure_pct"):
        lines.append(f"- 總曝險（權重絕對值總和）{ev.f('portfolio.gross_exposure_pct')}")
    ids = [i for b in _positions(ev) for i in _position_ids(ev, b)] + ev.ids("portfolio.gross_exposure_pct")
    return {"heading": "持倉檢視", "body_md": "\n".join(lines), "evidence_ids": list(dict.fromkeys(ids))}


COIN_SECTIONS = [
    ("價格結構", ["price-structure"]),
    ("衍生品與槓桿", ["derivatives-positioning"]),
    ("跨市場與資金流", ["cross-market-premium"]),
    ("消息面", ["news-triage"]),
    ("選擇權", ["options-sentiment"]),
    ("市場情緒與總經", ["market-context"]),
]


def _report_writer(ctx: dict[str, Any], ev: Ev) -> dict[str, Any]:
    up: dict[str, dict[str, Any]] = ctx.get("upstream") or {}
    phase1 = {k: v for k, v in up.items() if k not in PHASE2}
    report_type = ctx.get("report_type", "coin_deep_dive")
    pe = full_ev(ev, report_type)
    other = Ev(list(ev.by_id.values()), "eth.") if report_type == "daily_brief" else None
    row_evs = [pe, other] if other else [pe]
    cv = up.get("cross-validation") or _cross_validation(phase1, row_evs)
    da = up.get("devils-advocate") or _devils_advocate(phase1, row_evs)
    direction = _weighted_direction(phase1, cv)
    conf = _final_confidence(direction, phase1, cv, da)
    base = ctx.get("base")
    name = base or "市場"
    dir_zh = {"bullish": "偏多", "bearish": "偏空", "neutral": "中性"}[direction]
    headline = _headline(pe, phase1, direction)
    phrase = "、".join(headline["tags"][:2]) if headline["tags"] else "訊號分歧，等待方向"
    title = f"每日晨報：市場{dir_zh}，{phrase}" if report_type == "daily_brief" else f"{name} 深度報告：{dir_zh}，{phrase}"
    summary = f"{name if not base else name + ' '}判讀{dir_zh}：{'、'.join(headline['tags'][:2]) or '各面向訊號分歧'}"
    summary += f"；{headline['risk']}。" if headline["risk"] else "。"

    rows = signal_rows(pe, other)
    basis = direction if direction != "neutral" else _hypothesis(phase1, rows)
    rows = _trim(_with_agrees(rows, basis))
    supporting = [r for r in rows if direction != "neutral" and r["direction"] == direction]
    opposing = [r for r in rows if direction != "neutral" and r["direction"] == OPPOSITE.get(direction)]
    key_evidence = [{"claim": f"{r['signal']}：{r['note']}", "evidence_ids": r["evidence_ids"]} for r in supporting]
    if direction == "neutral":
        key_evidence = [{"claim": f"{r['signal']}：{r['note']}", "evidence_ids": r["evidence_ids"]}
                        for r in rows if r["direction"] == "neutral"][:4]
    deriv_out = phase1.get("derivatives-positioning") or {}
    if (direction != "neutral" and deriv_out.get("stance") == direction
            and not any("deriv." in i for k in key_evidence for i in k["evidence_ids"])):
        extra = [f for f in deriv_out.get("findings") or [] if not f["point"].startswith(_label(pe) + "價格與 OI")]
        if extra:
            key_evidence.insert(1, {"claim": extra[0]["point"], "evidence_ids": extra[0]["evidence_ids"]})
    opposing_c, failure_c = _counters(pe, direction, other)
    counters = opposing_c[:3] + failure_c

    supporters = [SKILL_ZH.get(n, n) for n, o in phase1.items() if o.get("stance") == direction and n != "portfolio-impact"]
    gaps = [SKILL_ZH.get(n, n) for n, o in phase1.items()
            if o.get("stance") == "insufficient_data" and n != "portfolio-impact"
            and not (n == "options-sentiment" and base not in ("BTC", "ETH"))]
    if direction != "neutral":
        reason = f"{'、'.join(supporters) or '多數訊號'}支持{dir_zh}"
        shorts = [r["short"] for r in opposing if r["short"]][:2]
        if shorts:
            reason += f"；主要矛盾是{_sp('、'.join(shorts))}，指向{STANCE_ZH[OPPOSITE[direction]]}"
    else:
        bull = [r["short"] for r in rows if r["direction"] == "bullish" and r["short"]][:1]
        bear = [r["short"] for r in rows if r["direction"] == "bearish" and r["short"]][:1]
        reason = "多空訊號互相抵銷"
        if bull and bear:
            reason += f"：偏多的{_sp(bull[0])}對上偏空的{_sp(bear[0])}"
    reason += f"，因此信心度為 {conf}。"
    if gaps:
        reason += f"{'、'.join(gaps)}資料不足。"
    if phase1.get("news-triage", {}).get("stance") not in (None, "insufficient_data"):
        reason += "新聞只有 RSS 標題與摘要，未作為方向依據。"

    scenarios = _scenarios(pe, direction)
    invalidation = _invalidation(pe, direction)
    portfolio_impact = _portfolio_impact(Ev(list(ev.by_id.values())), base, direction, report_type)

    sections = []
    if report_type == "daily_brief":
        plan = [("市場總覽", ["market-context"], None),
                ("BTC", ["price-structure", "derivatives-positioning", "cross-market-premium", "options-sentiment"], "btc."),
                ("ETH", ["price-structure", "derivatives-positioning", "cross-market-premium", "options-sentiment"], "eth."),
                ("消息面", ["news-triage"], None)]
        for heading, names, pf in plan:
            sec = _section(heading, [phase1[n] for n in names if n in phase1], pf)
            if sec:
                sections.append(sec)
        focus = _focus(ev, phase1)
        if focus:
            sections.append(focus)
        sections.append(_holdings_section(portfolio_impact, Ev(list(ev.by_id.values()))))
    else:
        has_options = any(eid.startswith("options.") for eid in ev.by_id)
        for heading, names in COIN_SECTIONS:
            if heading == "選擇權" and not has_options:
                continue
            outs = [phase1[n] for n in names if n in phase1]
            sec = _section(heading, outs) if outs else None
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
        "cross_validation": _public(rows),
        "counter_arguments": [{"point": c["point"], "evidence_ids": c["evidence_ids"]} for c in counters[:4]],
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

    def __init__(self, delay_s: float | None = None) -> None:
        self.delay_s = delay_from_env() if delay_s is None else max(0.0, min(delay_s, MAX_DELAY_S))

    async def generate(self, req: LlmRequest) -> LlmResult:
        if self.delay_s > 0:
            await asyncio.sleep(self.delay_s)
        ctx = req.context
        skill = ctx.get("skill", req.step)
        evidence = ctx.get("evidence") or []
        all_evidence = ctx.get("all_evidence") or evidence
        base = ctx.get("base")
        market = ctx.get("scope") == "market"
        evs = [Ev(evidence, p) for p in (["btc.", "eth."] if market else [""])]
        full = Ev(all_evidence)
        up = ctx.get("upstream") or {}
        if req.schema_name == "ReportOutput":
            data = ReportOutput.model_validate(_report_writer(ctx, full)).model_dump()
        else:
            if skill == "price-structure":
                out = _scored(skill, price_structure, evs, "技術指標由程式計算；均線與 RSI(14) 使用已收盤的日 K。")
            elif skill == "derivatives-positioning":
                out = _scored(skill, derivatives, evs, "衍生品資料僅來自 OKX USDT 永續合約；爆倉金額沒有歷史基準，只比較多空兩邊。")
            elif skill == "cross-market-premium":
                out = _cross(evs)
            elif skill == "options-sentiment":
                out = _options(evs)
            elif skill == "news-triage":
                out = _news(Ev(evidence), base)
            elif skill == "market-context":
                out = _market(Ev(evidence))
            elif skill == "portfolio-impact":
                out = _portfolio(Ev(evidence), base)
            elif skill == "cross-validation":
                out = _cross_validation(up, evs)
            elif skill == "devils-advocate":
                out = _devils_advocate(up, evs)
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
