"""Deribit public API: DVOL and option put/call open interest (BTC / ETH only)."""

from __future__ import annotations

import time
from typing import Any

from .http import fetch

SOURCE = "deribit"
BASE = "https://www.deribit.com/api/v2"
SUPPORTED = {"BTC", "ETH"}


def _check(value: Any) -> None:
    if not isinstance(value, dict) or "result" not in value:
        err = value.get("error") if isinstance(value, dict) else "bad payload"
        raise ValueError(f"deribit error: {err}")


async def dvol(currency: str) -> list[list[float]]:
    # Round the window to the hour so the cache key is stable.
    end = int(time.time() // 3600 * 3600 * 1000) + 3_600_000
    start = end - 2 * 86_400_000
    data = await fetch(
        SOURCE,
        f"{BASE}/public/get_volatility_index_data",
        params={"currency": currency.upper(), "start_timestamp": start, "end_timestamp": end, "resolution": 3600},
        ttl=300,
        check=_check,
    )
    return data["result"].get("data") or []


async def option_book_summary(currency: str) -> list[dict[str, Any]]:
    data = await fetch(
        SOURCE,
        f"{BASE}/public/get_book_summary_by_currency",
        params={"currency": currency.upper(), "kind": "option"},
        ttl=300,
        check=_check,
    )
    return data["result"] or []
