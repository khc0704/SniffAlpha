"""Coinbase Exchange public ticker (USD pairs) for the Coinbase premium."""

from __future__ import annotations

from typing import Any

from .http import RateLimiter, fetch

SOURCE = "coinbase"
BASE = "https://api.exchange.coinbase.com"
LIMITER = RateLimiter(10, 1.0)


def _check(value: Any) -> None:
    if not isinstance(value, dict) or "price" not in value:
        raise ValueError(str(value.get("message") if isinstance(value, dict) else "bad payload"))


async def ticker(base: str) -> dict[str, Any]:
    return await fetch(SOURCE, f"{BASE}/products/{base.upper()}-USD/ticker", ttl=15, check=_check, limiter=LIMITER)
