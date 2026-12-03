from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..adapters import binance_spot
from ..adapters.http import SourceError, fetch, to_float
from ..models import Decision, Report
from ..timeutil import iso, utcnow
from .indicators import rnd

HORIZON_HOURS = {"intraday": 24, "swing": 168, "position": 720}
CONFIDENCE_LEVELS = ("high", "medium", "low")
DIRECTIONAL = ("bullish", "bearish")
REPORT_TYPE = "coin_deep_dive"
OUTCOME_FIELDS = ("direction", "hit", "ret_since_pct", "frozen", "matured")
FREEZE_BATCH = 20
FREEZE_CONCURRENCY = 5
FREEZE_MAX_FAILURES = 3
FREEZE_COOLDOWN = timedelta(hours=1)
HOUR = timedelta(hours=1)

PriceFetcher = Callable[[list[str]], Awaitable[dict[str, float]]]
CloseFetcher = Callable[[str, datetime, datetime], Awaitable[float | None]]


async def current_prices(symbols: list[str]) -> dict[str, float]:
    if not symbols:
        return {}
    try:
        tickers = await binance_spot.tickers_24h(symbols)
    except SourceError:
        return {}
    prices = {}
    for symbol, ticker in tickers.items():
        price = to_float(ticker.get("lastPrice"))
        if price is not None:
            prices[symbol] = price
    return prices


def _ms(dt: datetime) -> int:
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


def hour_open(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


async def maturity_close(symbol: str, maturity_at: datetime, now: datetime) -> float | None:
    start = hour_open(maturity_at)
    if now < start + HOUR:
        return None
    try:
        raw = await fetch(
            binance_spot.SOURCE,
            f"{binance_spot.BASE}/api/v3/klines",
            params={"symbol": symbol, "interval": "1h", "startTime": _ms(start), "limit": 1},
            ttl=60,
        )
        candle = raw[0]
        open_ms, close_ms, close = int(candle[0]), int(candle[6]), to_float(candle[4])
    except (SourceError, IndexError, KeyError, TypeError, ValueError):
        return None
    if open_ms != _ms(start) or close_ms >= _ms(now) or close is None or close <= 0:
        return None
    return close


class FreezeFailures:
    def __init__(self, max_failures: int = FREEZE_MAX_FAILURES, cooldown: timedelta = FREEZE_COOLDOWN) -> None:
        self.max_failures = max_failures
        self.cooldown = cooldown
        self.counts: dict[int, int] = {}
        self.until: dict[int, datetime] = {}

    def cooling(self, report_id: int, now: datetime) -> bool:
        until = self.until.get(report_id)
        return until is not None and now < until

    def record(self, report_id: int, ok: bool, now: datetime) -> None:
        if ok:
            self.counts.pop(report_id, None)
            self.until.pop(report_id, None)
            return
        count = self.counts.get(report_id, 0) + 1
        self.counts[report_id] = count
        if count >= self.max_failures:
            self.until[report_id] = now + self.cooldown

    def clear(self) -> None:
        self.counts.clear()
        self.until.clear()


freeze_failures = FreezeFailures()


def horizon_hours_of(report: Report) -> int | None:
    horizon = (report.output or {}).get("horizon")
    return HORIZON_HOURS.get(horizon) if horizon else None


def maturity_at(report: Report) -> datetime | None:
    hours = horizon_hours_of(report)
    return report.created_at + timedelta(hours=hours) if hours is not None else None


def candle_closed(report: Report, now: datetime) -> bool:
    due = maturity_at(report)
    return due is not None and hour_open(due) + HOUR <= now


def pending_freeze(reports: Iterable[Report], now: datetime, failures: FreezeFailures) -> list[Report]:
    due = [
        r for r in reports
        if r.maturity_price is None and r.symbol and candle_closed(r, now) and not failures.cooling(r.id, now)
    ]
    return sorted(due, key=lambda r: (r.created_at, r.id))[:FREEZE_BATCH]


async def freeze_matured(
    db: Session,
    reports: list[Report],
    now: datetime,
    fetch_close: CloseFetcher,
    failures: FreezeFailures | None = None,
) -> int:
    failures = freeze_failures if failures is None else failures
    pending = pending_freeze(reports, now, failures)
    if not pending:
        return 0
    gate = asyncio.Semaphore(FREEZE_CONCURRENCY)

    async def one(report: Report) -> float | None:
        async with gate:
            try:
                return await fetch_close(report.symbol or "", maturity_at(report), now)
            except Exception:
                return None

    closes = await asyncio.gather(*(one(r) for r in pending))
    frozen = 0
    for report, close in zip(pending, closes, strict=True):
        failures.record(report.id, close is not None, now)
        if close is not None:
            report.maturity_price = close
            frozen += 1
    if frozen:
        db.commit()
    return frozen


def snapshot_price(report: Report) -> float | None:
    evidence = report.snapshot.evidence if report.snapshot else None
    for item in evidence or []:
        if item.get("id") == "price.last":
            return to_float(item.get("value"))
    return None


def return_pct(price_at_report: float | None, price_now: float | None) -> float | None:
    if price_at_report is None or price_now is None or price_at_report <= 0:
        return None
    return rnd((price_now / price_at_report - 1) * 100, 2)


def judge(direction: str | None, ret_since_pct: float | None) -> bool | None:
    if direction not in DIRECTIONAL or ret_since_pct is None:
        return None
    return ret_since_pct > 0 if direction == "bullish" else ret_since_pct < 0


def rate(hits: int, total: int) -> float | None:
    return round(hits / total, 4) if total else None


@dataclass
class _Tally:
    directional: int = 0
    matured: int = 0
    hits: int = 0
    scored: int = 0
    provisional_hits: int = 0

    def add(self, item: dict[str, Any]) -> None:
        if item["direction"] not in DIRECTIONAL:
            return
        self.directional += 1
        if item["hit"] is None:
            return
        self.scored += 1
        self.provisional_hits += item["hit"]
        if item["matured"]:
            self.matured += 1
            self.hits += item["hit"]

    def bucket(self) -> dict[str, Any]:
        return {
            "directional": self.directional,
            "matured": self.matured,
            "hits": self.hits,
            "hit_rate": rate(self.hits, self.matured),
        }


def _tally(items: Iterable[dict[str, Any]]) -> _Tally:
    t = _Tally()
    for item in items:
        t.add(item)
    return t


def score_item(report: Report, price_now: float | None, now: datetime) -> dict[str, Any]:
    output = report.output or {}
    direction = report.direction or output.get("direction")
    horizon = output.get("horizon")
    horizon_hours = horizon_hours_of(report)
    due_at = maturity_at(report)
    price_at_report = snapshot_price(report)
    frozen = report.maturity_price is not None
    ret = return_pct(price_at_report, report.maturity_price if frozen else price_now)
    matured = due_at is not None and now >= due_at
    return {
        "report_id": report.id,
        "symbol": report.symbol,
        "created_at": iso(report.created_at),
        "provider": report.provider,
        "model": report.model,
        "is_mock": report.is_mock,
        "direction": direction,
        "confidence": report.confidence or output.get("confidence"),
        "horizon": horizon,
        "horizon_hours": horizon_hours,
        "price_at_report": price_at_report,
        "price_now": price_now,
        "ret_since_pct": ret,
        "matured": matured,
        "hit": judge(direction, ret),
        "maturity_at": iso(due_at),
        "price_at_maturity": report.maturity_price,
        "frozen": frozen,
    }


def outcome_of(report: Report | None, price_now: float | None, now: datetime) -> dict[str, Any] | None:
    if report is None or report.type != REPORT_TYPE:
        return None
    item = score_item(report, price_now, now)
    return {key: item[key] for key in OUTCOME_FIELDS}


async def report_outcomes(
    db: Session,
    reports: Iterable[Report],
    *,
    now: datetime | None = None,
    fetch_prices: PriceFetcher | None = None,
) -> dict[int, dict[str, Any] | None]:
    now = now or utcnow()
    reports = list(reports)
    symbols = sorted(
        {r.symbol for r in reports if r.type == REPORT_TYPE and r.maturity_price is None and r.symbol}
    )
    prices = await (fetch_prices or current_prices)(symbols) if symbols else {}
    return {r.id: outcome_of(r, prices.get(r.symbol or ""), now) for r in reports}


async def report_outcome(
    db: Session,
    report: Report | None,
    *,
    now: datetime | None = None,
    fetch_prices: PriceFetcher | None = None,
) -> dict[str, Any] | None:
    if report is None:
        return None
    return (await report_outcomes(db, [report], now=now, fetch_prices=fetch_prices))[report.id]


def decision_counts(db: Session, report_ids: list[int]) -> dict[int, int]:
    if not report_ids:
        return {}
    q = (
        select(Decision.report_id, func.count(Decision.id))
        .where(Decision.report_id.in_(report_ids))
        .group_by(Decision.report_id)
    )
    return {rid: count for rid, count in db.execute(q)}


def _reports(
    db: Session, since: datetime, symbol: str | None, provider: str | None, include_mock: bool
) -> list[Report]:
    q = (
        select(Report)
        .options(selectinload(Report.snapshot))
        .where(Report.type == REPORT_TYPE, Report.status == "completed", Report.created_at >= since)
        .order_by(Report.created_at.desc(), Report.id.desc())
    )
    if symbol:
        q = q.where(Report.symbol == symbol)
    if provider:
        q = q.where(Report.provider == provider)
    if not include_mock:
        q = q.where(Report.is_mock.is_(False))
    return list(db.scalars(q))


async def build_scoreboard(
    db: Session,
    *,
    days: int = 30,
    symbol: str | None = None,
    provider: str | None = None,
    include_mock: bool = True,
    now: datetime | None = None,
    fetch_prices: PriceFetcher | None = None,
    fetch_close: CloseFetcher | None = None,
) -> dict[str, Any]:
    now = now or utcnow()
    symbol = symbol.strip().upper() if symbol and symbol.strip() else None
    provider = provider.strip().lower() if provider and provider.strip() else None
    reports = _reports(db, now - timedelta(days=days), symbol, provider, include_mock)
    await freeze_matured(db, reports, now, fetch_close or maturity_close)
    symbols = sorted({r.symbol for r in reports if r.symbol})
    prices = await (fetch_prices or current_prices)(symbols)
    counts = decision_counts(db, [r.id for r in reports])
    items = [
        score_item(r, prices.get(r.symbol or ""), now) | {"decision_count": counts.get(r.id, 0)} for r in reports
    ]

    total = _tally(items)
    by_provider: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        by_provider.setdefault(item["provider"], []).append(item)
    return {
        "as_of": iso(now),
        "summary": {
            "total": len(items),
            "directional": total.directional,
            "matured": total.matured,
            "hits": total.hits,
            "hit_rate": rate(total.hits, total.matured),
            "provisional_hits": total.provisional_hits,
            "provisional_hit_rate": rate(total.provisional_hits, total.scored),
            "by_confidence": {
                level: _tally(i for i in items if i["confidence"] == level).bucket()
                for level in CONFIDENCE_LEVELS
            },
            "by_provider": {name: _tally(group).bucket() for name, group in sorted(by_provider.items())},
        },
        "items": items,
    }
