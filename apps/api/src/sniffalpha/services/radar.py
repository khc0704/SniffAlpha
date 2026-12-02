from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from ..adapters import rss
from ..timeutil import iso, utcnow
from .snapshot import (
    OPTIONS_BASES,
    EvidenceSet,
    cross_evidence,
    deriv_evidence,
    news_evidence,
    options_evidence,
    price_evidence,
    usdt_evidence,
)

log = logging.getLogger("sniffalpha.radar")

MAX_SYMBOLS = 20
CACHE_SECONDS = 60.0

MAJORS = ("BTC", "ETH")

THRESHOLDS: dict[str, Any] = {
    "usdt_discount_below": 0.995,
    "usdt_premium_above": 1.005,
    "hack_keywords": r"\b(?:hack|hacked|hacker|hackers|exploit|exploited|drain|drains|drained|security breach"
                     r"|data breach)\b|駭|漏洞",
    "hack_high_sources": 2,
    "hack_high_within_hours": 24,
    "funding_pctl_high": 98,
    "funding_pctl_high_min_annualized": 20,
    "funding_pctl_low": 2,
    "funding_max_tie_ratio": 0.3,
    "funding_min_coverage_days": 20,
    "funding_annualized_abs": {"major": 50, "other": 100},
    "oi_build_pct": {"major": 8, "other": 15},
    "oi_build_max_move_atr": 0.5,
    "oi_build_other_min_quote_volume": 20_000_000,
    "range_break_volume_z": 2,
    "range_break_atr_buffer": 0.25,
    "coinbase_premium_abs_pct": {"major": 0.1, "other": 0.3},
    "dvol_pctl": 95,
    "dvol_min_change": {"BTC": 3, "ETH": 4},
    "exchange_spread_abs_pct": {"major": 0.5, "other": 1.0},
}


def _tier(name: str, base: str) -> Any:
    return THRESHOLDS[name]["major" if base.upper() in MAJORS else "other"]


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

_cache: dict[frozenset[str], tuple[float, dict[str, Any]]] = {}


def clear_cache() -> None:
    _cache.clear()


def fmt(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    f = float(value)
    if f.is_integer():
        return str(int(f))
    return f"{f:.10f}".rstrip("0").rstrip(".")


class _Ev:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self.by_id = {e["id"]: e for e in items}

    def v(self, eid: str) -> Any:
        e = self.by_id.get(eid)
        return None if e is None else e.get("value")

    def meta(self, eid: str) -> dict[str, Any]:
        e = self.by_id.get(eid)
        return (e or {}).get("meta") or {}

    def f(self, eid: str) -> str:
        e = self.by_id[eid]
        unit = e.get("unit")
        s = fmt(e["value"])
        return f"{s}%" if unit == "%" else f"{s} {unit}" if unit in ("USD", "USDT") else s

    def refs(self, *eids: str) -> list[dict[str, Any]]:
        out = []
        for eid in eids:
            e = self.by_id.get(eid)
            if e is not None:
                out.append({"id": e["id"], "label": e["label"], "value": e["value"], "unit": e["unit"]})
        return out

    def observed_at(self, *eids: str) -> str | None:
        times = [self.by_id[e]["observed_at"] for e in eids if e in self.by_id]
        return max(times) if times else None


def _event(signal: str, title: str, symbol: str | None, severity: str, direction: str | None, detail: str,
           ev: _Ev, *eids: str) -> dict[str, Any]:
    return {
        "id": f"{signal}:{symbol or 'market'}",
        "signal": signal,
        "title": title,
        "symbol": symbol,
        "severity": severity,
        "direction_hint": direction,
        "detail": detail,
        "evidence": ev.refs(*eids),
        "observed_at": ev.observed_at(*eids) or iso(utcnow()),
    }


def stablecoin_depeg(ev: _Ev) -> dict[str, Any] | None:
    usdt = ev.v("cross.usdt_usd")
    if usdt is None:
        return None
    if usdt < THRESHOLDS["usdt_discount_below"]:
        severity, side = "high", "折價"
    elif usdt > THRESHOLDS["usdt_premium_above"]:
        severity, side = "medium", "溢價"
    else:
        return None
    return _event("stablecoin_depeg", f"USDT 脫鉤（{side}）", None, severity, None,
                  f"USDT 兌美元 {ev.f('cross.usdt_usd')}，明顯{side}，留意穩定幣系統性風險", ev, "cross.usdt_usd")


HACK_RETROSPECTIVE = (
    r"\b(?:anniversary|(?:a|one|two|\d+)?\s?(?:years?|months?|weeks?) after|look(?:s|ing)? back|lessons?|recap"
    r"|retrospective|post-?mortem"
    r"|sentenced|convicted|pleads? guilty|extradit\w*|arrest\w*|indict\w*|charged|charges|lawsuit|sues|sued|trial"
    r"|court|seiz\w*"
    r"|return(?:s|ed)?|recover\w*|refund\w*|reimburs\w*|compensat\w*|bount(?:y|ies)|white ?hat|negotiat\w*"
    r"|launder\w*|mixer|tornado cash|traced|tracing"
    r"|ethical hack\w*|patch(?:es|ed)?|audit\w* (?:finds|found|reveals|flags)"
    r"|responsibly disclosed|disclosure program|bug disclosure"
    r"|(?:bug|vulnerability|flaw|issue) (?:was |has been )?fixed|fixed (?:the|a) (?:bug|vulnerability|flaw)"
    r"|reopen\w*|restor\w*|resum\w*|relaunch\w*|back online)\b"
    r"|\b(?:linked|tied|connected|related) to\b[^.;:|]{0,40}\b(?:hack|exploit)"
    r"|\b(?:hacks|exploits)\b[^.;:|]{0,60}\b(?:in (?:19|20)\d\d|Q[1-4]|H[12]|first half|this year|report|data"
    r"|totaled|totalled|fell|rose|declined|surged)\b"
    r"|週年|周年|回顧|事件後|追回|歸還|返還|退還|賠償|補償|判刑|起訴|逮捕|洗錢|白帽|賞金|已修復|已修補"
)
HACK_AFTER = r"\b(?:after|following|since|amid|in the wake of)\b|\bpost-"
HACK_AFTER_MAX_WORDS = 8
HACK_LIVE_REACTION = (r"\b(?:halt\w*|paus\w*|suspend\w*|freez\w* (?:withdrawals|deposits|trading)|disabl\w*"
                      r"|under attack|ongoing|confirm\w*|investigat\w*|warn\w*|urg\w* users|lost|loses|losses)\b")
HACK_CHAIN_WORDS = r"(?:network|chain|mainnet|consensus|client|validators?|nodes?|core|layer[- ]?2|l2|bridge|foundation)"
HACK_ECOSYSTEM_WORDS = (r"(?:network|chain|mainnet|consensus|client|validators?|nodes?|core|layer[- ]?2|l2|bridge"
                        r"|foundation|based|protocol|defi|dex|wallet|ecosystem|token|treasury|multisig|staking|contract)")
HACK_DUMP = r"\b(?:dump\w*|sell\w*|sold|offload\w*)\b"
HACK_CLAUSE_SPLIT = r"[,;:!?|，。；：！？｜]|\s[-–—]\s"
_WORD = r"[\w$€.,%'’]+"
_GAP = r"(?:[\s/\"“”()]|(?<=\w)[-–](?=\w))+"


def classify_hack_headline(title: str, base: str) -> str | None:
    i = re.IGNORECASE
    kw = THRESHOLDS["hack_keywords"]
    hits = list(re.finditer(kw, title, i))
    if not hits or not rss.matches_coin({"title": title}, base) or re.search(HACK_RETROSPECTIVE, title, i):
        return None

    def in_after_clause(m: re.Match[str]) -> bool:
        for a in re.finditer(HACK_AFTER, title[:m.start()], i):
            gap = title[a.end():m.start()]
            if not re.search(r"[.;:|—]", gap) and len(gap.split()) <= HACK_AFTER_MAX_WORDS:
                return True
        return False

    if all(in_after_clause(m) for m in hits) and not re.search(HACK_LIVE_REACTION, title, i):
        return None
    major = base.upper() in MAJORS
    names = "|".join(re.escape(n) for n in rss.COIN_NAMES.get(base.upper(), []))
    coin = rf"(?:(?-i:{re.escape(base.upper())})" + (f"|{names})" if names else ")")
    words = HACK_CHAIN_WORDS if major else HACK_ECOSYSTEM_WORDS
    chain_after = rf"(?:'s|’s)?(?:{_GAP}{_WORD}){{0,2}}?{_GAP}{HACK_CHAIN_WORDS}\b"
    asset = [rf"\b(?:in|of|worth(?: of)?|stolen|into|to|for){_GAP}(?:[$€]?[\d.,]+\s?(?:[KMB]|million|billion)?{_GAP})?"
             rf"(?P<c>{coin})\b(?!{chain_after})",
             rf"\b(?P<c>{coin}){_GAP}(?:stolen|taken)\b"]
    victim = [rf"\b(?P<c>{coin})(?:'s|’s)?(?:{_GAP}{_WORD}){{0,2}}?{_GAP}{words}\b",
              rf"(?:{kw})(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:on|of|from|hits?|targets?|against|at){_GAP}(?:{_WORD}{_GAP})?"
              rf"(?P<c>{coin})" + (chain_after if major else r"\b")]
    if not major:
        victim += [rf"\b(?P<c>{coin})(?:'s|’s)?(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:{kw})",
                   rf"(?P<c>{coin})[^，。；：！？|,;:]{{0,12}}?(?:駭|漏洞)"]
    asset_at = {m.start("c") for p in asset for m in re.finditer(p, title, i)}
    if any(m.start("c") not in asset_at for p in victim for m in re.finditer(p, title, i)):
        return "victim"
    if asset_at:
        return "stolen_dump" if not major and re.search(HACK_DUMP, title, i) else None
    if major:
        return None
    same_clause = any(re.search(kw, c, i) and rss.matches_coin({"title": c}, base)
                      for c in re.split(HACK_CLAUSE_SPLIT, title))
    return "incidental" if same_clause else None


def hack_news(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    kinds = {eid: classify_hack_headline(e["value"], base) for eid, e in ev.by_id.items()
             if eid.startswith("news.item_") and isinstance(e.get("value"), str)}
    hits = sorted((eid for eid, kind in kinds.items() if kind), key=lambda eid: int(eid.rsplit("_", 1)[1]))
    if not hits:
        return None
    sources = list(dict.fromkeys(ev.meta(eid).get("source") or "?" for eid in hits))
    cutoff = datetime.now(UTC) - timedelta(hours=THRESHOLDS["hack_high_within_hours"])

    def fresh(eid: str) -> bool:
        t = _parse_time(ev.meta(eid).get("published_at"))
        return t is not None and t >= cutoff

    victim_hits = [eid for eid in hits if kinds[eid] == "victim"]
    fresh_sources = {ev.meta(eid).get("source") or "?" for eid in victim_hits}
    fresh_sources = [src for src in fresh_sources
                     if all(fresh(eid) for eid in victim_hits if (ev.meta(eid).get("source") or "?") == src)]
    quote = f"「{ev.v(hits[0])}」（{ev.meta(hits[0]).get('source') or '?'}）"
    high = len(fresh_sources) >= THRESHOLDS["hack_high_sources"] and base.upper() not in MAJORS
    if high:
        return _event("hack_news", "疑似駭客或安全事件", symbol, "high", "bearish",
                      f"{'、'.join(sources)} 皆報導 {base} 相關安全事件，例如 {quote}", ev, *hits)
    who = f"{'、'.join(sources)} 報導" if len(sources) > 1 else f"僅 {sources[0]} 一家媒體報導"
    return _event("hack_news", "疑似駭客或安全事件（待確認）", symbol, "medium", "bearish",
                  f"{who} {base} 相關安全事件，例如 {quote}，待確認是否為新事件", ev, *hits)


def funding_extreme(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    pctl = ev.v("deriv.funding_rate_pctl_30d")
    ann = ev.v("deriv.funding_annualized")
    meta = ev.meta("deriv.funding_rate_pctl_30d")
    samples, ties, coverage = meta.get("samples"), meta.get("ties"), meta.get("coverage_days")
    reliable = (bool(samples) and ties is not None and ties / samples < THRESHOLDS["funding_max_tie_ratio"]
                and coverage is not None and coverage >= THRESHOLDS["funding_min_coverage_days"])
    rate = ev.v("deriv.funding_rate")
    pctl_hit = None
    if pctl is not None and reliable:
        if pctl >= THRESHOLDS["funding_pctl_high"] and ann is not None and ann >= THRESHOLDS[
                "funding_pctl_high_min_annualized"]:
            pctl_hit = "high"
        elif pctl <= THRESHOLDS["funding_pctl_low"] and rate is not None and rate < 0:
            pctl_hit = "low"
    ann_hit = None
    if ann is not None and abs(ann) >= _tier("funding_annualized_abs", base):
        ann_hit = "high" if ann > 0 else "low"
    if not pctl_hit and not ann_hit:
        return None
    sides = {s for s in (pctl_hit, ann_hit) if s}
    direction = "neutral" if len(sides) > 1 else ("bearish" if "high" in sides else "bullish")
    severity = "high" if pctl_hit and ann_hit else "medium"
    side = "偏高" if direction == "bearish" else "偏低" if direction == "bullish" else "訊號分歧"
    parts = []
    if rate is not None:
        parts.append(f"資金費率 {ev.f('deriv.funding_rate')}")
    if pctl is not None:
        parts.append(f"位於近 30 日百分位 {ev.f('deriv.funding_rate_pctl_30d')}")
    if ann is not None:
        parts.append(f"年化 {ev.f('deriv.funding_annualized')}")
    crowd = "，多方擁擠" if direction == "bearish" else "，空方擁擠" if direction == "bullish" else ""
    title = "資金費率處於 30 日極端" if pctl_hit else "年化資金費率極端"
    return _event("funding_extreme", title, symbol, severity, direction, "、".join(parts) + f"，{side}{crowd}", ev,
                  "deriv.funding_rate", "deriv.funding_rate_pctl_30d", "deriv.funding_annualized")


def oi_build_no_move(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    oi, ret, atr = ev.v("deriv.oi_change_24h_pct"), ev.v("price.ret_24h"), ev.v("price.atr14_1d_pct")
    if oi is None or ret is None or atr is None:
        return None
    if oi < _tier("oi_build_pct", base) or abs(ret) >= THRESHOLDS["oi_build_max_move_atr"] * atr:
        return None
    eids = ["deriv.oi_change_24h_pct", "price.ret_24h", "price.atr14_1d_pct", "deriv.funding_rate"]
    funding = f"資金費率 {ev.f('deriv.funding_rate')}，" if ev.v("deriv.funding_rate") is not None else ""
    if base.upper() not in MAJORS:
        qv = ev.v("price.quote_volume_24h")
        if qv is None or qv < THRESHOLDS["oi_build_other_min_quote_volume"]:
            return None
        eids.append("price.quote_volume_24h")
    return _event("oi_build_no_move", "未平倉量堆積但價格未動", symbol, "medium", "neutral",
                  f"以幣計未平倉量 24 小時變化 {ev.f('deriv.oi_change_24h_pct')}，24 小時報酬 {ev.f('price.ret_24h')}，"
                  f"相對日線 ATR(14) {ev.f('price.atr14_1d_pct')} 波動很小，{funding}槓桿堆積、方向未明", ev, *eids)


def range_break(symbol: str, ev: _Ev) -> dict[str, Any] | None:
    last, hi, lo, vz, atr = (ev.v("price.last"), ev.v("price.high_30d"), ev.v("price.low_30d"),
                             ev.v("price.volume_zscore_24h"), ev.v("price.atr14_1d_pct"))
    if last is None or vz is None or atr is None or vz < THRESHOLDS["range_break_volume_z"]:
        return None
    buffer = THRESHOLDS["range_break_atr_buffer"] * atr / 100
    if hi is not None and last > hi * (1 + buffer):
        return _event("range_break", "盤中放量突破 30 日區間", symbol, "medium", "bullish",
                      f"最新價 {ev.f('price.last')} 突破 30 日最高價 {ev.f('price.high_30d')}，"
                      f"成交額 z 分數 {ev.f('price.volume_zscore_24h')}，尚未經日線收盤確認", ev,
                      "price.last", "price.high_30d", "price.volume_zscore_24h", "price.atr14_1d_pct")
    if lo is not None and last < lo * (1 - buffer):
        return _event("range_break", "盤中放量跌破 30 日區間", symbol, "medium", "bearish",
                      f"最新價 {ev.f('price.last')} 跌破 30 日最低價 {ev.f('price.low_30d')}，"
                      f"成交額 z 分數 {ev.f('price.volume_zscore_24h')}，尚未經日線收盤確認", ev,
                      "price.last", "price.low_30d", "price.volume_zscore_24h", "price.atr14_1d_pct")
    return None


def coinbase_premium_extreme(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    prem = ev.v("cross.coinbase_premium_adj_pct")
    if prem is None or abs(prem) < _tier("coinbase_premium_abs_pct", base):
        return None
    bullish = prem > 0
    return _event("coinbase_premium_extreme", "Coinbase 溢價明顯偏離", symbol, "low",
                  "bullish" if bullish else "bearish",
                  f"扣除 USDT/USD 匯差後的 Coinbase 溢價 {ev.f('cross.coinbase_premium_adj_pct')}，"
                  f"美國現貨買盤{'偏強' if bullish else '偏弱'}", ev, "cross.coinbase_premium_adj_pct")


def dvol_spike(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    pctl, chg = ev.v("options.dvol_pctl_30d"), ev.v("options.dvol_change_24h")
    need = THRESHOLDS["dvol_min_change"].get(base.upper())
    if pctl is None or chg is None or need is None or pctl < THRESHOLDS["dvol_pctl"] or chg < need:
        return None
    return _event("dvol_spike", "DVOL 升至 30 日高檔", symbol, "medium", "neutral",
                  f"DVOL {ev.f('options.dvol')} 位於近 30 日百分位 {ev.f('options.dvol_pctl_30d')}，"
                  f"24 小時變化 {ev.f('options.dvol_change_24h')} 點，市場正在為大波動付費；"
                  "也可能是在為已排定的事件（例如 FOMC、CPI、到期日）定價", ev,
                  "options.dvol", "options.dvol_pctl_30d", "options.dvol_change_24h")


def exchange_spread(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    sp = ev.v("cross.okx_binance_spread_pct")
    if sp is None or abs(sp) <= _tier("exchange_spread_abs_pct", base):
        return None
    return _event("exchange_spread", "交易所價差異常", symbol, "medium", None,
                  f"OKX 相對 Binance 現貨價差 {ev.f('cross.okx_binance_spread_pct')}，先確認資料品質，"
                  "再考慮流動性、充提或上下架事件", ev, "cross.okx_binance_spread_pct")


def coin_events(symbol: str, base: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ev = _Ev(items)
    rules: list[Callable[[], dict[str, Any] | None]] = [
        lambda: hack_news(symbol, base, ev),
        lambda: funding_extreme(symbol, base, ev),
        lambda: oi_build_no_move(symbol, base, ev),
        lambda: range_break(symbol, ev),
        lambda: coinbase_premium_extreme(symbol, base, ev),
        lambda: dvol_spike(symbol, base, ev),
        lambda: exchange_spread(symbol, base, ev),
    ]
    return [e for e in (rule() for rule in rules) if e is not None]


async def coin_evidence(symbol: str, base: str) -> list[dict[str, Any]]:
    out = EvidenceSet()
    (price_ev, last), (deriv_ev, _), news_ev, opt_ev = await asyncio.gather(
        price_evidence(symbol, base),
        deriv_evidence(base, light=True),
        news_evidence(base),
        options_evidence(base) if base in OPTIONS_BASES else _no_options(),
    )
    cross_ev = await cross_evidence(base, last)
    for e in (price_ev, deriv_ev, cross_ev, opt_ev, news_ev):
        out.extend(e)
    if all(i["value"] is None for i in out.items if not i["id"].startswith("news.")):
        reasons = "; ".join(f"{e['source']}: {e['message']}" for e in out.errors[:3]) or "no data"
        raise RuntimeError(reasons)
    return out.items


async def _no_options() -> EvidenceSet:
    return EvidenceSet()


async def _scan_coin(symbol: str, base: str) -> tuple[list[dict[str, Any]], dict[str, str] | None]:
    try:
        return coin_events(symbol, base, await coin_evidence(symbol, base)), None
    except Exception as exc:
        log.warning("radar scan failed for %s: %s", symbol, exc)
        return [], {"symbol": symbol, "message": str(exc)[:300] or type(exc).__name__}


async def _market_events() -> list[dict[str, Any]]:
    try:
        event = stablecoin_depeg(_Ev((await usdt_evidence()).items))
    except Exception:
        log.exception("radar market scan failed")
        return []
    return [event] if event else []


def _sort_key(e: dict[str, Any]) -> tuple[int, str, str]:
    return SEVERITY_ORDER[e["severity"]], e["symbol"] or "", e["signal"]


async def scan(targets: list[tuple[str, str]], errors: list[dict[str, str]] | None = None) -> dict[str, Any]:
    key = frozenset(s for s, _ in targets) | frozenset(f"!{e['symbol']}" for e in errors or [])
    hit = _cache.get(key)
    if hit is not None and hit[0] > time.monotonic():
        return hit[1]
    market, *coins = await asyncio.gather(_market_events(), *(_scan_coin(s, b) for s, b in targets))
    events = list(market)
    errs = list(errors or [])
    for coin_ev, err in coins:
        events.extend(coin_ev)
        if err:
            errs.append(err)
    result = {
        "as_of": iso(utcnow()),
        "scanned": [s for s, _ in targets],
        "errors": errs,
        "events": sorted(events, key=_sort_key),
    }
    _cache[key] = (time.monotonic() + CACHE_SECONDS, result)
    return result
