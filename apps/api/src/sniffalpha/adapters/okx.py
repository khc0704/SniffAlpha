"""OKX public API: perpetual swap derivatives data ({BASE}-USDT-SWAP) and spot ticker."""

from __future__ import annotations

from typing import Any

from .http import RateLimiter, fetch, fetched_at, to_float

SOURCE = "okx"
BASE = "https://www.okx.com"
LIQUIDATION_LIMIT = 100
LIQUIDATION_MAX_PAGES = 3
RUBIK_LIMITER = RateLimiter(5, 2.0)
FUNDING_HISTORY_LIMITER = RateLimiter(10, 2.0)
PUBLIC_LIMITER = RateLimiter(20, 2.0)


def _check(value: Any) -> None:
    if not isinstance(value, dict) or str(value.get("code")) != "0":
        msg = value.get("msg") if isinstance(value, dict) else "bad payload"
        raise ValueError(f"okx error {value.get('code') if isinstance(value, dict) else ''}: {msg}")


def _limiter(path: str) -> RateLimiter:
    if path.startswith("/api/v5/rubik/"):
        return RUBIK_LIMITER
    if path.endswith("/funding-rate-history"):
        return FUNDING_HISTORY_LIMITER
    return PUBLIC_LIMITER


async def _get(path: str, params: dict[str, Any], ttl: float) -> list[Any]:
    data = await fetch(SOURCE, f"{BASE}{path}", params=params, ttl=ttl, check=_check, limiter=_limiter(path))
    return data.get("data") or []


def swap_id(base: str) -> str:
    return f"{base.upper()}-USDT-SWAP"


async def funding_rate(base: str) -> dict[str, Any] | None:
    rows = await _get("/api/v5/public/funding-rate", {"instId": swap_id(base)}, 60)
    return rows[0] if rows else None


async def funding_rates_all() -> dict[str, dict[str, Any]]:
    rows = await _get("/api/v5/public/funding-rate", {"instId": "ANY"}, 60)
    return {r["instId"]: r for r in rows if r.get("instId")}


async def funding_history(base: str, limit: int = 100) -> list[dict[str, Any]]:
    return await _get("/api/v5/public/funding-rate-history", {"instId": swap_id(base), "limit": limit}, 600)


async def open_interest(base: str) -> dict[str, Any] | None:
    rows = await _get("/api/v5/public/open-interest", {"instType": "SWAP", "instId": swap_id(base)}, 60)
    return rows[0] if rows else None


async def open_interest_all() -> dict[str, dict[str, Any]]:
    rows = await _get("/api/v5/public/open-interest", {"instType": "SWAP"}, 60)
    return {r["instId"]: r for r in rows if r.get("instId")}


async def open_interest_history(base: str, period: str = "1H", limit: int = 25) -> list[list[str]]:
    return await _get(
        "/api/v5/rubik/stat/contracts/open-interest-history",
        {"instId": swap_id(base), "period": period, "limit": limit},
        300,
    )


async def long_short_account_ratio(base: str) -> list[list[str]]:
    return await _get(
        "/api/v5/rubik/stat/contracts/long-short-account-ratio-contract",
        {"instId": swap_id(base), "period": "1H", "limit": 2},
        300,
    )


async def taker_volume(base: str, limit: int = 24) -> list[list[str]]:
    return await _get(
        "/api/v5/rubik/stat/taker-volume-contract",
        {"instId": swap_id(base), "period": "1H", "limit": limit},
        300,
    )


async def liquidations(base: str, since_ms: float) -> tuple[list[dict[str, Any]], bool]:
    params: dict[str, Any] = {"instType": "SWAP", "uly": f"{base.upper()}-USDT", "state": "filled",
                              "limit": LIQUIDATION_LIMIT}
    details: list[dict[str, Any]] = []
    for _ in range(LIQUIDATION_MAX_PAGES):
        try:
            rows = await _get("/api/v5/public/liquidation-orders", params, 120)
        except Exception:
            if not details:
                raise
            return details, True
        page = [d for r in rows for d in (r.get("details") or [])]
        details.extend(page)
        stamps = [ts for d in page if (ts := to_float(d.get("ts"))) is not None]
        if len(page) < LIQUIDATION_LIMIT or not stamps or min(stamps) < since_ms:
            return details, False
        params = {**params, "after": str(int(min(stamps)))}
    return details, True


async def instrument(base: str) -> dict[str, Any] | None:
    rows = await _get("/api/v5/public/instruments", {"instType": "SWAP", "instId": swap_id(base)}, 3600)
    return rows[0] if rows else None


async def mark_price(base: str) -> dict[str, Any] | None:
    rows = await _get("/api/v5/public/mark-price", {"instType": "SWAP", "instId": swap_id(base)}, 30)
    return rows[0] if rows else None


async def index_ticker(base: str) -> dict[str, Any] | None:
    rows = await _get("/api/v5/market/index-tickers", {"instId": f"{base.upper()}-USDT"}, 30)
    return rows[0] if rows else None


async def spot_ticker(base: str) -> dict[str, Any] | None:
    params = {"instId": f"{base.upper()}-USDT"}
    rows = await _get("/api/v5/market/ticker", params, 15)
    return {**rows[0], "fetched_at": fetched_at(f"{BASE}/api/v5/market/ticker", params)} if rows else None


def funding_interval_hours(row: dict[str, Any]) -> float:
    ft = to_float(row.get("fundingTime"))
    nft = to_float(row.get("nextFundingTime"))
    if ft and nft and nft > ft:
        return round((nft - ft) / 3_600_000, 2)
    pft = to_float(row.get("prevFundingTime"))
    if ft and pft and ft > pft:
        return round((ft - pft) / 3_600_000, 2)
    return 8.0


def board_derivs(base: str, funding: dict[str, dict[str, Any]], oi: dict[str, dict[str, Any]]) -> dict[str, Any]:
    inst = swap_id(base)
    fr = to_float((funding.get(inst) or {}).get("fundingRate"))
    oi_usd = to_float((oi.get(inst) or {}).get("oiUsd"))
    return {
        "funding_rate_pct": fr * 100 if fr is not None else None,
        "open_interest_usd": oi_usd,
    }

