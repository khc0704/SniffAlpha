"""Binance spot market data via data-api.binance.vision (public market-data mirror)."""

from __future__ import annotations

import json
import time
from typing import Any

from .http import SourceError, fetch, fetched_at, to_float

SOURCE = "binance_spot"
BASE = "https://data-api.binance.vision"

INTERVAL_TTL = {"1m": 10, "5m": 15, "15m": 20, "1h": 30, "4h": 60, "1d": 120}


def _check(value: Any) -> None:
    if isinstance(value, dict) and "code" in value and "msg" in value:
        raise ValueError(f"binance error {value.get('code')}: {value.get('msg')}")


async def exchange_info() -> dict[str, Any]:
    return await fetch(SOURCE, f"{BASE}/api/v3/exchangeInfo", params={"permissions": "SPOT"}, ttl=3600, check=_check)


async def usdt_pairs() -> list[dict[str, Any]]:
    info = await exchange_info()
    out = []
    for s in info.get("symbols", []):
        if s.get("quoteAsset") != "USDT":
            continue
        tick = None
        for f in s.get("filters", []):
            if f.get("filterType") == "PRICE_FILTER":
                tick = f.get("tickSize")
        out.append(
            {
                "symbol": s["symbol"],
                "base": s["baseAsset"],
                "quote": s["quoteAsset"],
                "status": s.get("status", "TRADING"),
                "tick_size": tick,
            }
        )
    return out


async def tickers_24h(symbols: list[str]) -> dict[str, dict[str, Any]]:
    if not symbols:
        return {}
    syms = sorted(set(symbols))
    try:
        data = await fetch(
            SOURCE,
            f"{BASE}/api/v3/ticker/24hr",
            params={"symbols": json.dumps(syms, separators=(",", ":"))},
            ttl=10,
            check=_check,
        )
        return {d["symbol"]: d for d in data}
    except SourceError:
        if len(syms) == 1:
            raise
    out: dict[str, dict[str, Any]] = {}
    for s in syms:
        try:
            d = await ticker_24h(s)
            out[s] = d
        except SourceError:
            continue
    return out


async def ticker_24h(symbol: str) -> dict[str, Any]:
    return await fetch(SOURCE, f"{BASE}/api/v3/ticker/24hr", params={"symbol": symbol}, ttl=10, check=_check)


async def book_ticker(symbol: str) -> dict[str, Any]:
    url, params = f"{BASE}/api/v3/ticker/bookTicker", {"symbol": symbol}
    row = await fetch(SOURCE, url, params=params, ttl=10, check=_check)
    return {**row, "fetched_at": fetched_at(url, params)}


async def klines(symbol: str, interval: str, limit: int = 300) -> list[dict[str, Any]]:
    raw = await fetch(
        SOURCE,
        f"{BASE}/api/v3/klines",
        params={"symbol": symbol, "interval": interval, "limit": limit},
        ttl=INTERVAL_TTL.get(interval, 30),
        check=_check,
    )
    now_ms = int(time.time() * 1000)
    out = []
    for k in raw:
        out.append(
            {
                "t": int(k[0]),
                "o": to_float(k[1]),
                "h": to_float(k[2]),
                "l": to_float(k[3]),
                "c": to_float(k[4]),
                "v": to_float(k[5]),
                "qv": to_float(k[7]),
                "close_time": min(int(k[6]), now_ms),
            }
        )
    return out
