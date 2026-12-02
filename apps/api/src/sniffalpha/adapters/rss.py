"""Crypto news RSS feeds (titles, summaries and links only)."""

from __future__ import annotations

import asyncio
import calendar
import html
import re
import time
from datetime import UTC, datetime
from typing import Any

import feedparser

from .http import SourceError, fetch, record_error, record_ok

SOURCE = "rss"

FEEDS = {
    "coindesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "cointelegraph": "https://cointelegraph.com/rss",
    "decrypt": "https://decrypt.co/feed",
    "theblock": "https://www.theblock.co/rss.xml",
    "bitcoinmagazine": "https://bitcoinmagazine.com/feed",
}

# base ticker -> names used in headlines
COIN_NAMES: dict[str, list[str]] = {
    "BTC": ["Bitcoin"],
    "ETH": ["Ethereum", "Ether"],
    "SOL": ["Solana"],
    "BNB": ["BNB Chain", "Binance Coin"],
    "XRP": ["XRP", "Ripple"],
    "DOGE": ["Dogecoin"],
    "ADA": ["Cardano"],
    "AVAX": ["Avalanche"],
    "DOT": ["Polkadot"],
    "LINK": ["Chainlink"],
    "TRX": ["Tron"],
    "TON": ["Toncoin", "Telegram Open Network"],
    "LTC": ["Litecoin"],
    "BCH": ["Bitcoin Cash"],
    "SUI": ["Sui"],
    "APT": ["Aptos"],
    "ARB": ["Arbitrum"],
    "OP": ["Optimism"],
    "NEAR": ["NEAR Protocol"],
    "UNI": ["Uniswap"],
    "AAVE": ["Aave"],
    "PEPE": ["Pepe"],
    "SHIB": ["Shiba Inu"],
    "HYPE": ["Hyperliquid"],
    "ENA": ["Ethena"],
    "TAO": ["Bittensor"],
    "XLM": ["Stellar"],
    "HBAR": ["Hedera"],
    "FIL": ["Filecoin"],
    "ATOM": ["Cosmos"],
    "ETC": ["Ethereum Classic"],
    "POL": ["Polygon"],
    "INJ": ["Injective"],
    "SEI": ["Sei"],
    "WLD": ["Worldcoin"],
}

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _clean(text: str | None, limit: int = 400) -> str:
    if not text:
        return ""
    t = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", text))).strip()
    return t[:limit] + ("…" if len(t) > limit else "")


def _published(entry: Any) -> datetime | None:
    st = entry.get("published_parsed") or entry.get("updated_parsed")
    if not st:
        return None
    return datetime.fromtimestamp(calendar.timegm(st), UTC).replace(tzinfo=None)


async def _feed(name: str, url: str) -> list[dict[str, Any]]:
    raw = await fetch(SOURCE, url, ttl=300, parse="bytes")
    parsed = feedparser.parse(raw)
    if parsed.bozo and not parsed.entries:
        raise SourceError(SOURCE, f"{name}: unparsable feed")
    items = []
    for e in parsed.entries:
        title = _clean(e.get("title"), 300)
        if not title:
            continue
        items.append(
            {
                "title": title,
                "url": e.get("link"),
                "source": name,
                "published_at": _published(e),
                "summary": _clean(e.get("summary") or e.get("description")),
            }
        )
    return items


async def all_news() -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Return (items sorted newest first, per-feed errors)."""
    started = time.perf_counter()
    results = await asyncio.gather(*(_feed(n, u) for n, u in FEEDS.items()), return_exceptions=True)
    if any(not isinstance(r, BaseException) for r in results):
        record_ok(SOURCE, int((time.perf_counter() - started) * 1000))
    items: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for (name, _), res in zip(FEEDS.items(), results, strict=True):
        if isinstance(res, BaseException):
            msg = res.message if isinstance(res, SourceError) else str(res)
            errors.append({"source": "rss", "message": f"{name}: {msg}"[:200]})
            if not isinstance(res, SourceError):
                record_error(SOURCE, f"{name}: {msg}")
            continue
        items.extend(res)
    seen: set[str] = set()
    unique = []
    for it in sorted(items, key=lambda x: x["published_at"] or datetime.min, reverse=True):
        key = it["title"].lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(it)
    return unique, errors


def matches_coin(item: dict[str, Any], base: str) -> bool:
    base = base.upper()
    text = f"{item['title']} {item.get('summary') or ''}"
    names = COIN_NAMES.get(base, [])
    patterns = [rf"\b{re.escape(base)}\b"] + [rf"\b{re.escape(n)}\b" for n in names]
    flags = 0
    for pat in patterns:
        # tickers are case-sensitive (avoid "op", "sui" false positives); names are not
        if re.search(pat, text, flags):
            return True
        flags = re.IGNORECASE
    return False
