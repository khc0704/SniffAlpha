from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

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
    "usdt_depeg_pct": 0.5,
    "usdt_max_age_minutes": 5,
    "hack_keywords": r"\bhack(?:s|ed)?\b|\bexploit(?:s|ed)?\b|\bdrained\b|\b(?:security|data) breach(?:es)?\b|駭|漏洞",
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
    "exchange_spread_max_skew_seconds": 30,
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

    def as_of(self, eid: str) -> datetime | None:
        return _parse_time((self.by_id.get(eid) or {}).get("as_of"))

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
    if usdt is None or abs(usdt - 1) * 100 <= THRESHOLDS["usdt_depeg_pct"]:
        return None
    as_of = ev.as_of("cross.usdt_usd")
    if as_of is None or datetime.now(UTC) - as_of > timedelta(minutes=THRESHOLDS["usdt_max_age_minutes"]):
        return None
    side = "折價" if usdt < 1 else "溢價"
    return _event("stablecoin_depeg", "USDT 脫鉤", None, "high", None,
                  f"USDT 兌美元 {ev.f('cross.usdt_usd')}，明顯{side}，視為穩定幣系統性風險", ev, "cross.usdt_usd")


def hack_news(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    pattern = re.compile(THRESHOLDS["hack_keywords"], re.IGNORECASE)
    hits = [eid for eid, e in ev.by_id.items()
            if eid.startswith("news.item_") and isinstance(e.get("value"), str) and pattern.search(e["value"])]
    if not hits:
        return None
    hits.sort(key=lambda eid: int(eid.rsplit("_", 1)[1]))
    sources = list(dict.fromkeys(ev.meta(eid).get("source") or "?" for eid in hits))
    cutoff = datetime.now(UTC) - timedelta(hours=THRESHOLDS["hack_high_within_hours"])
    fresh_sources = {ev.meta(eid).get("source") for eid in hits
                     if (t := _parse_time(ev.meta(eid).get("published_at"))) is not None and t >= cutoff}
    quote = f"「{ev.v(hits[0])}」（{ev.meta(hits[0]).get('source') or '?'}）"
    if len(fresh_sources) >= THRESHOLDS["hack_high_sources"]:
        return _event("hack_news", "疑似駭客或安全事件", symbol, "high", "bearish",
                      f"{'、'.join(sources)} 皆報導 {base} 相關安全事件，例如 {quote}", ev, *hits)
    if len(sources) >= THRESHOLDS["hack_high_sources"]:
        return _event("hack_news", "疑似駭客或安全事件（後續報導）", symbol, "medium", "bearish",
                      f"{'、'.join(sources)} 報導 {base} 相關安全事件，但並非都是近 24 小時的新報導，例如 {quote}",
                      ev, *hits)
    return _event("hack_news", "疑似駭客或安全事件（待確認）", symbol, "medium", "bearish",
                  f"僅 {sources[0]} 一家媒體報導 {base} 相關安全事件 {quote}，待其他來源確認", ev, *hits)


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
    eids = ["deriv.oi_change_24h_pct", "price.ret_24h", "price.atr14_1d_pct"]
    if base.upper() not in MAJORS:
        qv = ev.v("price.quote_volume_24h")
        if qv is None or qv < THRESHOLDS["oi_build_other_min_quote_volume"]:
            return None
        eids.append("price.quote_volume_24h")
    return _event("oi_build_no_move", "未平倉量堆積但價格未動", symbol, "medium", "neutral",
                  f"以幣計未平倉量 24 小時變化 {ev.f('deriv.oi_change_24h_pct')}，24 小時報酬 {ev.f('price.ret_24h')}，"
                  f"相對日線 ATR(14) {ev.f('price.atr14_1d_pct')} 波動很小，槓桿堆積、方向未明", ev, *eids)


def range_break(symbol: str, ev: _Ev) -> dict[str, Any] | None:
    last, hi, lo, vz, atr = (ev.v("price.last"), ev.v("price.high_30d"), ev.v("price.low_30d"),
                             ev.v("price.volume_zscore_24h"), ev.v("price.atr14_1d_pct"))
    if last is None or vz is None or atr is None or vz < THRESHOLDS["range_break_volume_z"]:
        return None
    buffer = THRESHOLDS["range_break_atr_buffer"] * atr / 100
    if hi is not None and last > hi * (1 + buffer):
        return _event("range_break", "放量突破 30 日區間", symbol, "medium", "bullish",
                      f"最新價 {ev.f('price.last')} 突破 30 日最高價 {ev.f('price.high_30d')}，"
                      f"成交額 z 分數 {ev.f('price.volume_zscore_24h')}", ev,
                      "price.last", "price.high_30d", "price.volume_zscore_24h", "price.atr14_1d_pct")
    if lo is not None and last < lo * (1 - buffer):
        return _event("range_break", "放量跌破 30 日區間", symbol, "medium", "bearish",
                      f"最新價 {ev.f('price.last')} 跌破 30 日最低價 {ev.f('price.low_30d')}，"
                      f"成交額 z 分數 {ev.f('price.volume_zscore_24h')}", ev,
                      "price.last", "price.low_30d", "price.volume_zscore_24h", "price.atr14_1d_pct")
    return None


def coinbase_premium_extreme(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    prem = ev.v("cross.coinbase_premium_adj_pct")
    if prem is None or abs(prem) < _tier("coinbase_premium_abs_pct", base):
        return None
    bullish = prem > 0
    return _event("coinbase_premium_extreme", "Coinbase 溢價偏離", symbol, "low", "bullish" if bullish else "bearish",
                  f"扣除 USDT/USD 匯差後的 Coinbase 溢價 {ev.f('cross.coinbase_premium_adj_pct')}，"
                  f"{'美國現貨買盤明顯較強' if bullish else '美國現貨賣壓明顯'}", ev, "cross.coinbase_premium_adj_pct")


def dvol_spike(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    pctl, chg = ev.v("options.dvol_pctl_30d"), ev.v("options.dvol_change_24h")
    need = THRESHOLDS["dvol_min_change"].get(base.upper())
    if pctl is None or chg is None or need is None or pctl < THRESHOLDS["dvol_pctl"] or chg < need:
        return None
    return _event("dvol_spike", "DVOL 升至 30 日高檔", symbol, "medium", "neutral",
                  f"DVOL {ev.f('options.dvol')} 位於近 30 日百分位 {ev.f('options.dvol_pctl_30d')}，"
                  f"24 小時變化 {ev.f('options.dvol_change_24h')} 點，市場正在為大波動付費", ev,
                  "options.dvol", "options.dvol_pctl_30d", "options.dvol_change_24h")


def exchange_spread(symbol: str, base: str, ev: _Ev) -> dict[str, Any] | None:
    sp = ev.v("cross.okx_binance_spread_pct")
    if sp is None or abs(sp) <= _tier("exchange_spread_abs_pct", base):
        return None
    okx_t, bn_t = ev.as_of("cross.okx_binance_spread_pct"), ev.as_of("price.last")
    if okx_t is None or bn_t is None or abs((okx_t - bn_t).total_seconds()) > THRESHOLDS[
            "exchange_spread_max_skew_seconds"]:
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
