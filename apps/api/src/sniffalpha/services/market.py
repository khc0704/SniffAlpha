"""Board and market overview."""

from __future__ import annotations

import asyncio
from typing import Any

from ..adapters import alternative_me, binance_spot, coingecko, defillama, okx
from ..adapters.http import SourceError, to_float
from ..timeutil import iso_ms, now_iso
from .indicators import pct_change, rnd


async def _try(aw) -> Any:
    try:
        return await aw
    except SourceError:
        return None


async def board(items: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """items: [(symbol, base)] in watchlist order."""
    if not items:
        return []
    tickers, funding, oi = await asyncio.gather(
        _try(binance_spot.tickers_24h([s for s, _ in items])),
        _try(okx.funding_rates_all()),
        _try(okx.open_interest_all()),
    )
    tickers = tickers or {}
    rows = []
    now = now_iso()
    for symbol, base in items:
        t = tickers.get(symbol)
        d = okx.board_derivs(base, funding or {}, oi or {})
        sources = []
        if t:
            sources.append("binance_spot")
        if d["funding_rate_pct"] is not None or d["open_interest_usd"] is not None:
            sources.append("okx")
        rows.append(
            {
                "symbol": symbol,
                "base": base,
                "last_price": to_float(t.get("lastPrice")) if t else None,
                "change_24h_pct": rnd(to_float(t.get("priceChangePercent")), 2) if t else None,
                "high_24h": to_float(t.get("highPrice")) if t else None,
                "low_24h": to_float(t.get("lowPrice")) if t else None,
                "quote_volume_24h": rnd(to_float(t.get("quoteVolume")), 0) if t else None,
                "funding_rate_pct": rnd(d["funding_rate_pct"], 4),
                "open_interest_usd": rnd(d["open_interest_usd"], 0),
                "updated_at": (iso_ms(t.get("closeTime")) if t else None) or now,
                "sources": sources,
            }
        )
    return rows


async def overview() -> dict[str, Any]:
    fng, glob, stable = await asyncio.gather(
        _try(alternative_me.fear_greed()), _try(coingecko.global_data()), _try(defillama.stablecoin_history())
    )
    fear_greed = None
    if fng:
        v = to_float(fng.get("value"))
        fear_greed = {
            "value": int(v) if v is not None else None,
            "label": fng.get("value_classification"),
            "as_of": iso_ms(int(fng["timestamp"]) * 1000) if fng.get("timestamp") else None,
        }
    out: dict[str, Any] = {
        "fear_greed": fear_greed,
        "btc_dominance_pct": None,
        "total_mcap_usd": None,
        "total_mcap_change_24h_pct": None,
        "stablecoin_mcap_usd": None,
        "as_of": now_iso(),
    }
    if glob:
        out["btc_dominance_pct"] = rnd(to_float((glob.get("market_cap_percentage") or {}).get("btc")), 2)
        out["total_mcap_usd"] = rnd(to_float((glob.get("total_market_cap") or {}).get("usd")), 0)
        out["total_mcap_change_24h_pct"] = rnd(to_float(glob.get("market_cap_change_percentage_24h_usd")), 2)
    if stable:
        out["stablecoin_mcap_usd"] = rnd(stable[-1]["mcap"], 0)
        if len(stable) >= 8:
            out["stablecoin_mcap_change_7d_pct"] = rnd(pct_change(stable[-1]["mcap"], stable[-8]["mcap"]), 2)
    return out
