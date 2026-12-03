from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..adapters import (
    alternative_me,
    binance_spot,
    coinbase,
    coingecko,
    defillama,
    deribit,
    okx,
    rss,
)
from ..adapters.http import SourceError, to_float
from ..models import Position
from ..models import Snapshot as SnapshotRow
from ..timeutil import iso, iso_ms, utcnow
from .indicators import atr, pct_change, percentile_rank, realized_vol, rnd, rsi, sig, sma, trend, zscore

log = logging.getLogger("sniffalpha.snapshot")

OPTIONS_BASES = {"BTC", "ETH"}


class EvidenceSet:
    def __init__(self, prefix: str = "") -> None:
        self.prefix = prefix
        self.items: list[dict[str, Any]] = []
        self.errors: list[dict[str, str]] = []
        self.observed_at = iso(utcnow())

    def add(
        self,
        eid: str,
        group: str,
        label: str,
        value: Any,
        unit: str,
        source: str,
        as_of: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        self.items.append(
            {
                "id": f"{self.prefix}{eid}",
                "group": group,
                "label": label,
                "value": value,
                "unit": unit,
                "source": source,
                "as_of": as_of or self.observed_at,
                "observed_at": self.observed_at,
                "meta": meta or {},
            }
        )

    def error(self, source: str, message: str) -> None:
        err = {"source": source, "message": message[:300]}
        if err not in self.errors:
            self.errors.append(err)

    def extend(self, other: EvidenceSet) -> None:
        self.items.extend(other.items)
        for e in other.errors:
            self.error(e["source"], e["message"])


async def _safe(ev: EvidenceSet, source: str, aw: Awaitable[Any], what: str = "") -> Any:
    try:
        return await aw
    except SourceError as exc:
        ev.error(exc.source, f"{what}: {exc.message}" if what else exc.message)
    except Exception as exc:
        log.exception("unexpected error from %s %s", source, what)
        ev.error(source, f"{what}: {type(exc).__name__}" if what else type(exc).__name__)
    return None


DAY_MS = 86_400_000


def closed_daily(d1: list[dict[str, Any]] | None, now_ms: int | None = None) -> list[dict[str, Any]]:
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    return [k for k in d1 or [] if k["t"] + DAY_MS <= now_ms]


def _ret_hours(last: float | None, h1: list[dict[str, Any]] | None, hours: int) -> float | None:
    if last is None or not h1 or len(h1) <= hours:
        return None
    return pct_change(last, h1[-1 - hours]["c"])


async def price_evidence(symbol: str, base: str, prefix: str = "") -> tuple[EvidenceSet, float | None]:
    ev = EvidenceSet(prefix)
    lp = f"{base} " if prefix else ""
    is_btc = base.upper() == "BTC"
    ticker, d1, h1, btc_ticker, btc_h1 = await asyncio.gather(
        _safe(ev, "binance_spot", binance_spot.ticker_24h(symbol), "ticker"),
        _safe(ev, "binance_spot", binance_spot.klines(symbol, "1d", 260), "klines 1d"),
        _safe(ev, "binance_spot", binance_spot.klines(symbol, "1h", 721), "klines 1h"),
        _empty_value() if is_btc else _safe(ev, "binance_spot", binance_spot.ticker_24h("BTCUSDT"), "BTC ticker"),
        _empty_value() if is_btc else _safe(ev, "binance_spot", binance_spot.klines("BTCUSDT", "1h", 721),
                                            "BTC klines 1h"),
    )
    src = "binance_spot"
    last = to_float(ticker.get("lastPrice")) if ticker else None
    if last is None and h1:
        last = h1[-1]["c"]
    t_as_of = iso_ms(ticker.get("closeTime")) if ticker else None
    meta_base = {"symbol": symbol, "base": base}

    def add(eid: str, label: str, value: Any, unit: str, source: str = src, as_of: str | None = None, **meta: Any):
        ev.add(f"price.{eid}", "price", lp + label, value, unit, source, as_of or t_as_of, {**meta_base, **meta})

    add("last", "最新價", sig(last), "USDT")

    h1_closes = [k["c"] for k in h1] if h1 else []
    h1_as_of = iso_ms(h1[-1]["close_time"]) if h1 else None

    add("ret_1h", "1 小時報酬率", rnd(_ret_hours(last, h1, 1), 2), "%", as_of=h1_as_of)
    ret24 = to_float(ticker.get("priceChangePercent")) if ticker else _ret_hours(last, h1, 24)
    add("ret_24h", "24 小時報酬率", rnd(ret24, 2), "%")
    ret7 = rnd(_ret_hours(last, h1, 168), 2)
    add("ret_7d", "7 日報酬率", ret7, "%", as_of=h1_as_of)
    add("ret_30d", "30 日報酬率", rnd(_ret_hours(last, h1, 720), 2), "%", as_of=h1_as_of)
    add("high_24h", "24 小時最高價", sig(to_float(ticker.get("highPrice")) if ticker else None), "USDT")
    add("low_24h", "24 小時最低價", sig(to_float(ticker.get("lowPrice")) if ticker else None), "USDT")
    qv24 = to_float(ticker.get("quoteVolume")) if ticker else None
    add("quote_volume_24h", "24 小時成交額", rnd(qv24, 0), "USDT")

    daily = closed_daily(d1)
    closes = [k["c"] for k in daily]
    d_last = closes[-1] if closes else None
    d_as_of = iso_ms(daily[-1]["close_time"]) if daily else None
    d_meta = {"candles": "closed"}
    vz = None
    if qv24 is not None and len(daily) >= 30:
        vz = zscore(qv24, [k["qv"] for k in daily[-30:] if k["qv"] is not None])
    add("volume_zscore_24h", "24 小時成交額 z 分數（相對前 30 日）", rnd(vz, 2), "z", as_of=d_as_of, window_days=30)
    ma20, ma50, ma200 = sma(closes, 20), sma(closes, 50), sma(closes, 200)
    add("ma20_1d", "20 日均線", sig(ma20), "USDT", as_of=d_as_of, **d_meta)
    add("ma50_1d", "50 日均線", sig(ma50), "USDT", as_of=d_as_of, **d_meta)
    add("ma200_1d", "200 日均線", sig(ma200), "USDT", as_of=d_as_of, **d_meta)
    dist = pct_change(last, ma200) if ma200 else None
    add("dist_ma200_pct", "與 200 日均線距離", rnd(dist, 2), "%", source="computed", as_of=d_as_of)
    add("rsi14_1d", "日線 RSI(14)", rnd(rsi(closes, 14), 1), "index", source="computed", as_of=d_as_of, **d_meta)
    add("rsi14_1h", "1 小時 RSI(14)", rnd(rsi(h1_closes, 14), 1), "index", source="computed", as_of=h1_as_of)
    a = atr([k["h"] for k in daily], [k["l"] for k in daily], closes, 14) if daily else None
    add("atr14_1d_pct", "日線 ATR(14) 佔價格比", rnd(a / d_last * 100, 2) if a and d_last else None, "%",
        source="computed", as_of=d_as_of, **d_meta)
    add("realized_vol_30d", "30 日年化實現波動率", rnd(realized_vol(closes, 30), 2), "%", source="computed",
        as_of=d_as_of, **d_meta)
    hi30 = max(k["h"] for k in daily[-30:]) if daily else None
    lo30 = min(k["l"] for k in daily[-30:]) if daily else None
    add("high_30d", "30 日最高價", sig(hi30), "USDT", source="computed", as_of=d_as_of, **d_meta)
    add("low_30d", "30 日最低價", sig(lo30), "USDT", source="computed", as_of=d_as_of, **d_meta)
    pos = None
    if hi30 is not None and lo30 is not None and last is not None and hi30 > lo30:
        pos = min(max((last - lo30) / (hi30 - lo30), 0.0), 1.0)
    width = rnd((hi30 - lo30) / lo30 * 100, 2) if hi30 is not None and lo30 else None
    add("pos_in_30d_range", "30 日區間位置（0=低點、1=高點）", rnd(pos, 2), "ratio", source="computed", as_of=d_as_of,
        range_width_pct=width)
    tr, tmeta = trend(closes, d_last) if closes and d_last else (None, {})
    add("trend_1d", "日線趨勢", tr, "text", source="computed", as_of=d_as_of, **tmeta, **d_meta)

    rs = btc7 = None
    if not is_btc:
        btc_last = to_float(btc_ticker.get("lastPrice")) if btc_ticker else None
        btc7 = rnd(_ret_hours(btc_last, btc_h1, 168), 2)
        if ret7 is not None and btc7 is not None:
            rs = rnd(ret7 - btc7, 2)
    add("rs_btc_7d_pct", "相對 BTC 7 日強弱（百分點）", rs, "%", source="computed", as_of=h1_as_of,
        btc_ret_7d_pct=btc7, ret_7d_pct=ret7)
    return ev, last


def _funding_rates_since(frh: list[dict[str, Any]] | None, days: int) -> list[float]:
    cutoff = time.time() * 1000 - days * DAY_MS
    rates = [to_float(r.get("realizedRate") or r.get("fundingRate")) for r in frh or []
             if (to_float(r.get("fundingTime")) or 0) >= cutoff]
    return [r for r in rates if r is not None]


async def deriv_evidence(base: str, prefix: str = "", light: bool = False) -> tuple[EvidenceSet, dict[str, Any]]:
    ev = EvidenceSet(prefix)
    lp = f"{base} " if prefix else ""
    src = "okx"
    inst_id = okx.swap_id(base)

    def full(aw: Awaitable[Any], what: str) -> Awaitable[Any]:
        if light:
            aw.close()
            return _empty_value()
        return _safe(ev, src, aw, what)

    liq_cutoff = time.time() * 1000 - 86_400_000
    fr, frh, oi, oih, oih4, lsr, taker, liq_pages, inst, mark, idx = await asyncio.gather(
        _safe(ev, src, okx.funding_rate(base), "funding-rate"),
        _safe(ev, src, okx.funding_history(base), "funding-rate-history"),
        full(okx.open_interest(base), "open-interest"),
        _safe(ev, src, okx.open_interest_history(base), "open-interest-history"),
        full(okx.open_interest_history(base, period="4H", limit=43), "open-interest-history 4H"),
        full(okx.long_short_account_ratio(base), "long-short-ratio"),
        full(okx.taker_volume(base), "taker-volume"),
        full(okx.liquidations(base, liq_cutoff), "liquidation-orders"),
        full(okx.instrument(base), "instruments"),
        full(okx.mark_price(base), "mark-price"),
        full(okx.index_ticker(base), "index-tickers"),
    )
    meta_base = {"inst_id": inst_id, "base": base}

    def add(eid: str, label: str, value: Any, unit: str, as_of: str | None = None, source: str = src, **meta: Any):
        ev.add(f"deriv.{eid}", "deriv", lp + label, value, unit, source, as_of, {**meta_base, **meta})

    interval_h = okx.funding_interval_hours(fr) if fr else 8.0
    ih = int(interval_h) if float(interval_h).is_integer() else interval_h
    rate = to_float(fr.get("fundingRate")) if fr else None
    add("funding_rate", f"永續資金費率（每 {ih} 小時）", rnd(rate * 100, 4) if rate is not None else None, "%",
        iso_ms(fr.get("ts")) if fr else None, interval_hours=interval_h)
    rates7 = _funding_rates_since(frh, 7)
    avg7 = sum(rates7) / len(rates7) * 100 if rates7 else None
    frh_as_of = iso_ms(frh[0].get("fundingTime")) if frh else None
    add("funding_rate_avg_7d", "7 日平均資金費率（每期）", rnd(avg7, 4), "%", frh_as_of, periods=len(rates7))
    rates30 = _funding_rates_since(frh, 30)
    pctl = percentile_rank(rate, rates30) if len(rates30) >= 10 else None
    oldest = min((to_float(r.get("fundingTime")) or 0 for r in frh or []), default=0)
    coverage = rnd(min((time.time() * 1000 - oldest) / DAY_MS, 30), 1) if oldest else None
    add("funding_rate_pctl_30d", "當期資金費率在近 30 日的百分位", rnd(pctl, 0), "index",
        iso_ms(fr.get("ts")) if fr else None, samples=len(rates30),
        ties=sum(1 for r in rates30 if r == rate) if rate is not None else None, coverage_days=coverage,
        method="midrank")
    ann = rate * 100 * (24 / interval_h) * 365 if rate is not None else None
    add("funding_annualized", "年化資金費率", rnd(ann, 2), "%", iso_ms(fr.get("ts")) if fr else None,
        source="computed", interval_hours=interval_h)
    oi_usd = to_float(oi.get("oiUsd")) if oi else None
    add("oi_usd", "未平倉量", rnd(oi_usd, 0), "USD", iso_ms(oi.get("ts")) if oi else None)
    oi_chg = None
    if oih and len(oih) >= 25:
        oi_chg = pct_change(to_float(oih[0][2]), to_float(oih[24][2]))
    add("oi_change_24h_pct", "未平倉量 24 小時變化（以幣計）", rnd(oi_chg, 2), "%",
        iso_ms(oih[0][0]) if oih else None, basis="coin")
    oi7 = None
    if oih4 and len(oih4) >= 43:
        oi7 = pct_change(to_float(oih4[0][2]), to_float(oih4[42][2]))
    add("oi_change_7d_pct", "未平倉量 7 日變化（以幣計）", rnd(oi7, 2), "%",
        iso_ms(oih4[0][0]) if oih4 else None, basis="coin", period="4H",
        compared_to=iso_ms(oih4[42][0]) if oih4 and len(oih4) >= 43 else None)
    lsr_v = to_float(lsr[0][1]) if lsr else None
    add("long_short_account_ratio", "多空帳戶比", rnd(lsr_v, 2), "ratio", iso_ms(lsr[0][0]) if lsr else None)
    tbr = None
    if taker:
        buy = sum(to_float(r[2]) or 0 for r in taker[:24])
        sell = sum(to_float(r[1]) or 0 for r in taker[:24])
        tbr = buy / sell if sell else None
    add("taker_buy_sell_ratio_24h", "24 小時主動買賣量比", rnd(tbr, 3), "ratio",
        iso_ms(taker[0][0]) if taker else None)
    liq_long = liq_short = None
    liq_meta: dict[str, Any] = {}
    if liq_pages is not None and inst is not None:
        liq, liq_incomplete = liq_pages
        ct_val = to_float(inst.get("ctVal")) or 0.0
        liq_long = liq_short = 0.0
        recent = [d for d in liq if (to_float(d.get("ts")) or 0) >= liq_cutoff]
        for d in recent:
            usd = (to_float(d.get("sz")) or 0) * ct_val * (to_float(d.get("bkPx")) or 0)
            if d.get("posSide") == "long" or (d.get("posSide") in (None, "", "net") and d.get("side") == "sell"):
                liq_long += usd
            else:
                liq_short += usd
        oldest = min((to_float(d.get("ts")) or 0 for d in liq), default=None)
        liq_meta = {
            "records": len(recent),
            "coverage_from": iso_ms(oldest) if oldest else None,
            "truncated": liq_incomplete and (oldest or 0) >= liq_cutoff,
            "note": "OKX 公開爆倉單 API 每頁最多 100 筆，最多往回翻 3 頁；truncated 為 true 時 24 小時內資料不完整，金額為下限",
        }
    add("liq_long_usd_24h", "24 小時多單爆倉金額（OKX 可取得範圍）", rnd(liq_long, 0), "USD", None, **liq_meta)
    add("liq_short_usd_24h", "24 小時空單爆倉金額（OKX 可取得範圍）", rnd(liq_short, 0), "USD", None, **liq_meta)
    mpx = to_float(mark.get("markPx")) if mark else None
    ipx = to_float(idx.get("idxPx")) if idx else None
    add("basis_pct", "永續標記價相對現貨指數基差", rnd(pct_change(mpx, ipx), 4), "%",
        iso_ms(mark.get("ts")) if mark else None, mark_price=mpx, index_price=ipx)
    return ev, {"mark": mpx, "index": ipx}


def _mid_or_last(row: dict[str, Any] | None, bid: str, ask: str, last: float | None) -> tuple[float | None, str]:
    b, a = (to_float(row.get(bid)), to_float(row.get(ask))) if row else (None, None)
    if b and a and a >= b:
        return round((b + a) / 2, 8), "mid"
    return last, "last"


def _pair_meta(basis_a: str, basis_b: str, t_a: float | None, t_b: float | None) -> dict[str, Any]:
    return {"price_basis": "mid" if basis_a == basis_b == "mid" else "last",
            "as_of_gap_s": round(abs(t_a - t_b), 1) if t_a is not None and t_b is not None else None}


async def cross_evidence(base: str, binance_last: float | None, prefix: str = "") -> EvidenceSet:
    ev = EvidenceSet(prefix)
    lp = f"{base} " if prefix else ""
    cb, usdt, okt, book = await asyncio.gather(
        _safe(ev, "coinbase", coinbase.ticker(base), f"{base}-USD ticker"),
        _safe(ev, "coinbase", coinbase.ticker("USDT"), "USDT-USD ticker"),
        _safe(ev, "okx", okx.spot_ticker(base), f"{base}-USDT ticker"),
        _safe(ev, "binance_spot", binance_spot.book_ticker(f"{base.upper()}USDT"), "bookTicker"),
    )
    cb_px, cb_basis = _mid_or_last(cb, "bid", "ask", to_float(cb.get("price")) if cb else None)
    ok_px, ok_basis = _mid_or_last(okt, "bidPx", "askPx", to_float(okt.get("last")) if okt else None)
    bn_px, bn_basis = _mid_or_last(book, "bidPrice", "askPrice", binance_last)
    cb_t, ok_t = (cb or {}).get("fetched_at"), (okt or {}).get("fetched_at")
    bn_t = book.get("fetched_at") if book and bn_basis == "mid" else None
    usdt_px = _add_usdt(ev, usdt)
    cb_as_of = _coinbase_time(cb)
    cb_meta = _pair_meta(cb_basis, bn_basis, cb_t, bn_t)
    ev.add("cross.coinbase_premium_pct", "cross", lp + "Coinbase 溢價（USD 對 Binance USDT）",
           rnd(pct_change(cb_px, bn_px), 4), "%", "coinbase+binance_spot", cb_as_of,
           {"coinbase_price": cb_px, "binance_price": bn_px, **cb_meta})
    adj = None
    if cb_px is not None and bn_px and usdt_px:
        adj = pct_change(cb_px, bn_px * usdt_px)
    ev.add("cross.coinbase_premium_adj_pct", "cross", lp + "Coinbase 溢價（扣除 USDT/USD 匯差）", rnd(adj, 4), "%",
           "coinbase+binance_spot", cb_as_of,
           {"coinbase_price": cb_px, "binance_price": bn_px, "usdt_usd": usdt_px,
            "formula": "coinbase_usd / (binance_usdt × usdt_usd) − 1", **cb_meta})
    ev.add("cross.okx_binance_spread_pct", "cross", lp + "OKX 相對 Binance 現貨價差", rnd(pct_change(ok_px, bn_px), 4),
           "%", "okx+binance_spot", iso_ms(okt.get("ts")) if okt else None,
           {"okx_price": ok_px, "binance_price": bn_px, **_pair_meta(ok_basis, bn_basis, ok_t, bn_t)})
    return _tag_base(ev, base)


def _add_usdt(ev: EvidenceSet, usdt: dict[str, Any] | None) -> float | None:
    px = to_float(usdt.get("price")) if usdt else None
    ev.add("cross.usdt_usd", "cross", "USDT 兌美元（Coinbase USDT-USD）", sig(px), "USD", "coinbase", _coinbase_time(usdt))
    return px


async def usdt_evidence() -> EvidenceSet:
    ev = EvidenceSet()
    _add_usdt(ev, await _safe(ev, "coinbase", coinbase.ticker("USDT"), "USDT-USD ticker"))
    return ev


def _coinbase_time(row: dict[str, Any] | None) -> str | None:
    t = row.get("time") if row else None
    return t[:19] + "Z" if t else None


async def options_evidence(base: str, prefix: str = "") -> EvidenceSet:
    ev = EvidenceSet(prefix)
    dv, book = await asyncio.gather(
        _safe(ev, "deribit", deribit.dvol(base), "DVOL"),
        _safe(ev, "deribit", deribit.option_book_summary(base), "book summary"),
    )
    dv_last = dv[-1] if dv else None
    dv_as_of = iso_ms(dv_last[0]) if dv_last else None
    ev.add("options.dvol", "options", f"{base} DVOL 隱含波動率指數", rnd(dv_last[4], 2) if dv_last else None, "index",
           "deribit", dv_as_of)
    change = pctl = None
    window: list[float] = []
    if dv_last:
        by_ts = {int(r[0]): r[4] for r in dv}
        prev = by_ts.get(int(dv_last[0]) - DAY_MS)
        if prev is not None:
            change = rnd(rnd(dv_last[4], 2) - rnd(prev, 2), 2)
        cutoff = dv_last[0] - 30 * DAY_MS
        window = [r[4] for r in dv if r[0] > cutoff]
        if len(window) >= 24 * 20:
            pctl = percentile_rank(dv_last[4], window)
    ev.add("options.dvol_change_24h", "options", f"{base} DVOL 24 小時變化", change, "index", "deribit", dv_as_of,
           {"unit_note": "指數點"})
    ev.add("options.dvol_pctl_30d", "options", f"{base} DVOL 在近 30 日的百分位", rnd(pctl, 0), "index", "deribit",
           dv_as_of, {"points": len(window), "resolution": "1h", "method": "midrank"})
    ratio = None
    meta: dict[str, Any] = {}
    if book:
        puts = sum(b.get("open_interest") or 0 for b in book if str(b.get("instrument_name", "")).endswith("-P"))
        calls = sum(b.get("open_interest") or 0 for b in book if str(b.get("instrument_name", "")).endswith("-C"))
        ratio = puts / calls if calls else None
        meta = {"put_oi": rnd(puts, 1), "call_oi": rnd(calls, 1), "instruments": len(book)}
    ev.add("options.put_call_oi_ratio", "options", f"{base} 選擇權 Put/Call 未平倉比", rnd(ratio, 3), "ratio",
           "deribit", None, meta)
    return _tag_base(ev, base)


def _tag_base(ev: EvidenceSet, base: str) -> EvidenceSet:
    for item in ev.items:
        item["meta"].setdefault("base", base)
    return ev


async def market_evidence() -> EvidenceSet:
    ev = EvidenceSet()
    fng, glob, stable = await asyncio.gather(
        _safe(ev, "alternative_me", alternative_me.fear_greed(), "fear & greed"),
        _safe(ev, "coingecko", coingecko.global_data(), "global"),
        _safe(ev, "defillama", defillama.stablecoin_history(), "stablecoincharts"),
    )
    f_as_of = iso_ms(int(fng["timestamp"]) * 1000) if fng and fng.get("timestamp") else None
    fv = to_float(fng.get("value")) if fng else None
    ev.add("market.fear_greed", "market", "恐懼貪婪指數", int(fv) if fv is not None else None, "index",
           "alternative_me", f_as_of)
    ev.add("market.fear_greed_label", "market", "恐懼貪婪分類", fng.get("value_classification") if fng else None,
           "text", "alternative_me", f_as_of)
    g_as_of = iso_ms(int(glob["updated_at"]) * 1000) if glob and glob.get("updated_at") else None
    dom = to_float((glob.get("market_cap_percentage") or {}).get("btc")) if glob else None
    total = to_float((glob.get("total_market_cap") or {}).get("usd")) if glob else None
    chg = to_float(glob.get("market_cap_change_percentage_24h_usd")) if glob else None
    ev.add("market.btc_dominance_pct", "market", "BTC 市占率", rnd(dom, 2), "%", "coingecko", g_as_of)
    ev.add("market.total_mcap_usd", "market", "加密貨幣總市值", rnd(total, 0), "USD", "coingecko", g_as_of)
    ev.add("market.total_mcap_change_24h_pct", "market", "總市值 24 小時變化", rnd(chg, 2), "%", "coingecko", g_as_of)
    s_last = stable[-1] if stable else None
    s_prev = stable[-8] if stable and len(stable) >= 8 else None
    s_as_of = iso_ms(s_last["date"] * 1000) if s_last else None
    ev.add("market.stablecoin_mcap_usd", "market", "穩定幣總市值", rnd(s_last["mcap"], 0) if s_last else None, "USD",
           "defillama", s_as_of)
    ev.add("market.stablecoin_mcap_change_7d_pct", "market", "穩定幣市值 7 日變化",
           rnd(pct_change(s_last["mcap"], s_prev["mcap"]), 2) if s_last and s_prev else None, "%", "defillama", s_as_of)
    return ev


async def news_evidence(base: str | None) -> EvidenceSet:
    ev = EvidenceSet()
    try:
        items, errors = await rss.all_news()
    except Exception as exc:  # pragma: no cover
        ev.error("rss", str(exc))
        items, errors = [], []
    for e in errors:
        ev.error(e["source"], e["message"])
    if base:
        items = [i for i in items if rss.matches_coin(i, base)]
    cutoff = utcnow() - timedelta(hours=48)
    recent = [i for i in items if i["published_at"] is None or i["published_at"] >= cutoff]
    feeds_ok = len(rss.FEEDS) - len(errors)
    ev.add("news.count_48h", "news", f"48 小時內{'相關' if base else ''}新聞數", len(recent) if feeds_ok else None,
           "count", "rss", None, {"filter": base, "feeds_ok": feeds_ok, "feeds_total": len(rss.FEEDS)})
    for n, item in enumerate(recent[:10], start=1):
        ev.add(f"news.item_{n}", "news", f"新聞 {n}（{item['source']}）", item["title"], "text", "rss",
               iso(item["published_at"]),
               {"url": item["url"], "source": item["source"], "published_at": iso(item["published_at"]),
                "summary": item["summary"]})
    return ev


async def portfolio_evidence(db: Session) -> EvidenceSet:
    ev = EvidenceSet()
    positions = list(db.scalars(select(Position).order_by(Position.id)))
    if not positions:
        ev.add("portfolio.gross_exposure_pct", "portfolio", "總曝險（權重絕對值總和）", 0.0, "%", "computed", None,
               {"positions": 0})
        return ev
    symbols = sorted({p.symbol for p in positions})
    tickers = await _safe(ev, "binance_spot", binance_spot.tickers_24h(symbols), "portfolio tickers") or {}
    agg: dict[str, dict[str, Any]] = {}
    for p in positions:
        base = p.symbol[:-4] if p.symbol.endswith("USDT") else p.symbol
        a = agg.setdefault(base, {"signed": 0.0, "pnl_num": 0.0, "pnl_w": 0.0, "symbol": p.symbol})
        sign = 1 if p.side == "long" else -1
        a["signed"] += sign * p.weight_pct
        last = to_float((tickers.get(p.symbol) or {}).get("lastPrice"))
        if p.entry_price and last:
            pnl = sign * (last / p.entry_price - 1) * 100
            a["pnl_num"] += pnl * p.weight_pct
            a["pnl_w"] += p.weight_pct
    gross = sum(abs(p.weight_pct) for p in positions)
    for base, a in agg.items():
        b = base.lower()
        side = "long" if a["signed"] > 0 else "short" if a["signed"] < 0 else "flat"
        ev.add(f"portfolio.{b}.side", "portfolio", f"{base} 持倉方向", side, "text", "manual", None,
               {"symbol": a["symbol"]})
        ev.add(f"portfolio.{b}.weight_pct", "portfolio", f"{base} 持倉權重", rnd(abs(a["signed"]), 2), "%", "manual",
               None, {"symbol": a["symbol"]})
        if a["pnl_w"]:
            ev.add(f"portfolio.{b}.pnl_pct", "portfolio", f"{base} 未實現損益（未含槓桿）",
                   rnd(a["pnl_num"] / a["pnl_w"], 2), "%", "computed", None, {"symbol": a["symbol"]})
    ev.add("portfolio.gross_exposure_pct", "portfolio", "總曝險（權重絕對值總和）", rnd(gross, 2), "%", "computed", None,
           {"positions": len(positions)})
    return ev


async def build_coin_evidence(db: Session, symbol: str, base: str) -> EvidenceSet:
    out = EvidenceSet()
    (price_ev, last), (deriv_ev, _), market_ev, news_ev, port_ev, opt_ev = await asyncio.gather(
        price_evidence(symbol, base),
        deriv_evidence(base),
        market_evidence(),
        news_evidence(base),
        portfolio_evidence(db),
        options_evidence(base) if base in OPTIONS_BASES else _empty(),
    )
    cross_ev = await cross_evidence(base, last)
    for e in (price_ev, deriv_ev, cross_ev, opt_ev, market_ev, news_ev, port_ev):
        out.extend(e)
    return out


async def build_market_evidence(db: Session) -> EvidenceSet:
    out = EvidenceSet()
    (market_ev, (btc_price, btc_last), (btc_deriv, _), (eth_price, eth_last), (eth_deriv, _), btc_opt, eth_opt,
     news_ev, port_ev) = await asyncio.gather(
        market_evidence(),
        price_evidence("BTCUSDT", "BTC", "btc."),
        deriv_evidence("BTC", "btc."),
        price_evidence("ETHUSDT", "ETH", "eth."),
        deriv_evidence("ETH", "eth."),
        options_evidence("BTC", "btc."),
        options_evidence("ETH", "eth."),
        news_evidence(None),
        portfolio_evidence(db),
    )
    btc_cross, eth_cross = await asyncio.gather(
        cross_evidence("BTC", btc_last, "btc."),
        cross_evidence("ETH", eth_last, "eth."),
    )
    for e in (market_ev, btc_price, btc_deriv, btc_cross, btc_opt, eth_price, eth_deriv, eth_cross, eth_opt,
              news_ev, port_ev):
        out.extend(e)
    return out


async def _empty() -> EvidenceSet:
    return EvidenceSet()


async def _empty_value() -> None:
    return None


async def create_snapshot(
    db: Session, scope: str, symbol: str | None, base: str | None, user_id: int | None
) -> SnapshotRow:
    if scope == "coin":
        assert symbol and base
        ev = await build_coin_evidence(db, symbol, base)
    else:
        ev = await build_market_evidence(db)
    row = SnapshotRow(
        scope=scope,
        symbol=symbol if scope == "coin" else None,
        evidence=ev.items,
        errors=ev.errors,
        created_by_id=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def snapshot_out(row: SnapshotRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "scope": row.scope,
        "symbol": row.symbol,
        "created_at": iso(row.created_at),
        "evidence": row.evidence or [],
        "errors": row.errors or [],
    }
