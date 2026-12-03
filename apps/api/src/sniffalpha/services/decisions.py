from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..errors import ApiError
from ..models import Decision, Instrument, Report, User
from ..timeutil import iso, utcnow
from . import scoreboard

log = logging.getLogger("sniffalpha.decisions")

Action = Literal["open_long", "open_short", "add", "reduce", "close", "hold", "stand_aside"]
Status = Literal["open", "closed", "invalidated"]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]
Thesis = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]

PriceFetcher = Callable[[list[str]], Awaitable[dict[str, float]]]
OUTCOME_KEYS = ("direction", "hit", "ret_since_pct", "frozen", "matured")


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    action: Action
    report_id: int | None = None
    thesis: Thesis
    invalidation: Note | None = None
    review_at: date | None = None
    tags: list[Tag] = Field(default_factory=list, max_length=8)

    @field_validator("tags")
    @classmethod
    def _unique_tags(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(tags))


class DecisionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status | None = None
    outcome_note: Note | None = None
    review_at: date | None = None
    invalidation: Note | None = None


async def fetch_prices(symbols: list[str]) -> dict[str, float]:
    try:
        return await scoreboard.current_prices(symbols)
    except Exception:
        log.exception("price fetch failed for %s", symbols)
        return {}


def normalize_symbol(symbol: str) -> str:
    s = symbol.strip().upper().replace("-", "").replace("/", "")
    return s if s.endswith("USDT") else s + "USDT"


def _blank_to_none(value: str | None) -> str | None:
    return value or None


def decision_out(
    d: Decision, price_now: float | None, report_outcome: dict[str, Any] | None = None
) -> dict[str, Any]:
    report = d.report
    return {
        "id": d.id,
        "symbol": d.symbol,
        "action": d.action,
        "report_id": d.report_id,
        "report_title": report.title if report else None,
        "report_direction": report.direction if report else None,
        "report_outcome": report_outcome,
        "thesis": d.thesis,
        "invalidation": d.invalidation,
        "review_at": d.review_at,
        "tags": list(d.tags or []),
        "price_at_decision": d.price_at_decision,
        "price_now": price_now,
        "ret_since_pct": scoreboard.return_pct(d.price_at_decision, price_now),
        "status": d.status,
        "outcome_note": d.outcome_note,
        "created_by": {"id": d.created_by.id, "username": d.created_by.username},
        "created_at": iso(d.created_at),
        "updated_at": iso(d.updated_at),
    }


def outcome_for(report: Report | None, price_now: float | None, now: datetime) -> dict[str, Any] | None:
    if report is None or report.type != scoreboard.REPORT_TYPE:
        return None
    try:
        value = scoreboard.outcome_of(report, price_now, now)
    except Exception:
        log.exception("report outcome failed for report %s", report.id)
        return None
    return {k: value.get(k) for k in OUTCOME_KEYS} if value else None


async def present(
    decisions: list[Decision],
    fetch: PriceFetcher | None = None,
    known: dict[str, float] | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    now = now or utcnow()
    reports = {d.report_id: d.report for d in decisions if d.report_id is not None}
    wanted = {d.symbol for d in decisions} | {
        r.symbol for r in reports.values()
        if r is not None and r.symbol and r.type == scoreboard.REPORT_TYPE and r.maturity_price is None
    }
    prices = dict(known or {})
    missing = sorted(wanted - prices.keys())
    if missing:
        prices |= await (fetch or fetch_prices)(missing)
    outcomes = {rid: outcome_for(r, prices.get(r.symbol or "") if r else None, now) for rid, r in reports.items()}
    return [decision_out(d, prices.get(d.symbol), outcomes.get(d.report_id or 0)) for d in decisions]


def _query():
    return select(Decision).options(
        selectinload(Decision.report).selectinload(Report.snapshot), selectinload(Decision.created_by)
    )


def get_decision(db: Session, decision_id: int) -> Decision:
    d = db.scalar(_query().where(Decision.id == decision_id))
    if d is None:
        raise ApiError(404, "not_found", "找不到這筆決策")
    return d


def list_decisions(
    db: Session,
    user: User,
    *,
    symbol: str | None,
    status: str | None,
    mine: bool,
    limit: int,
    report_id: int | None = None,
) -> list[Decision]:
    q = _query().order_by(Decision.created_at.desc(), Decision.id.desc()).limit(limit)
    if symbol and symbol.strip():
        q = q.where(Decision.symbol == normalize_symbol(symbol))
    if status:
        q = q.where(Decision.status == status)
    if mine:
        q = q.where(Decision.created_by_id == user.id)
    if report_id is not None:
        q = q.where(Decision.report_id == report_id)
    return list(db.scalars(q))


async def create_decision(
    db: Session, user: User, body: DecisionIn, fetch: PriceFetcher | None = None
) -> tuple[Decision, float | None]:
    symbol = normalize_symbol(body.symbol)
    if db.scalar(select(Instrument.id).where(Instrument.symbol == symbol).limit(1)) is None:
        raise ApiError(422, "unknown_symbol", f"找不到交易對 {symbol}")
    if body.report_id is not None and db.get(Report, body.report_id) is None:
        raise ApiError(422, "unknown_report", f"找不到報告 #{body.report_id}")
    price = (await (fetch or fetch_prices)([symbol])).get(symbol)
    d = Decision(
        symbol=symbol,
        action=body.action,
        report_id=body.report_id,
        thesis=body.thesis,
        invalidation=_blank_to_none(body.invalidation),
        review_at=body.review_at.isoformat() if body.review_at else None,
        tags=body.tags,
        price_at_decision=price,
        status="open",
        created_by_id=user.id,
    )
    db.add(d)
    db.commit()
    return get_decision(db, d.id), price


def update_decision(db: Session, user: User, decision_id: int, body: DecisionPatch) -> Decision:
    d = get_decision(db, decision_id)
    if user.role != "admin" and d.created_by_id != user.id:
        raise ApiError(403, "forbidden", "只有建立者或 admin 可以修改這筆決策")
    changes = body.model_dump(exclude_unset=True)
    if "status" in changes:
        if changes["status"] is None:
            raise ApiError(422, "validation_error", "status 不可為 null")
        d.status = changes["status"]
    if "outcome_note" in changes:
        d.outcome_note = _blank_to_none(changes["outcome_note"])
    if "invalidation" in changes:
        d.invalidation = _blank_to_none(changes["invalidation"])
    if "review_at" in changes:
        d.review_at = changes["review_at"].isoformat() if changes["review_at"] else None
    d.updated_at = utcnow()
    db.commit()
    return get_decision(db, d.id)
