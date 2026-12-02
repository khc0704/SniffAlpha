"""alternative.me Fear & Greed index."""

from __future__ import annotations

from typing import Any

from .http import fetch

SOURCE = "alternative_me"
URL = "https://api.alternative.me/fng/"


def _check(value: Any) -> None:
    if not isinstance(value, dict) or not value.get("data"):
        raise ValueError("empty fear & greed payload")


async def fear_greed() -> dict[str, Any]:
    data = await fetch(SOURCE, URL, params={"limit": 1}, ttl=1800, check=_check)
    return data["data"][0]
