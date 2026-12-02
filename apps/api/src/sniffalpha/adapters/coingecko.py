"""CoinGecko keyless /global (rate limited ~5/min: cache aggressively)."""

from __future__ import annotations

from typing import Any

from .http import fetch

SOURCE = "coingecko"
URL = "https://api.coingecko.com/api/v3/global"


def _check(value: Any) -> None:
    if not isinstance(value, dict) or "data" not in value:
        raise ValueError("bad coingecko payload")


async def global_data() -> dict[str, Any]:
    data = await fetch(SOURCE, URL, ttl=600, check=_check)
    return data["data"]
