"""DefiLlama stablecoin total market cap history."""

from __future__ import annotations

from typing import Any

from .http import fetch, to_float

SOURCE = "defillama"
URL = "https://stablecoins.llama.fi/stablecoincharts/all"


def _check(value: Any) -> None:
    if not isinstance(value, list) or not value:
        raise ValueError("bad defillama payload")


async def stablecoin_history() -> list[dict[str, Any]]:
    raw = await fetch(SOURCE, URL, ttl=1800, check=_check)
    out = []
    for row in raw[-60:]:
        vals = [to_float(v) for v in (row.get("totalCirculatingUSD") or {}).values()]
        mcap = sum(v for v in vals if v is not None) if vals else None
        if mcap is not None:
            out.append({"date": int(row["date"]), "mcap": mcap})
    return out
