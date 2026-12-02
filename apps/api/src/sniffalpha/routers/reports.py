from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..llm.loader import LlmConfigError
from ..llm.providers import ProviderError
from ..models import Report, ReportFeedback, User
from ..schemas import FeedbackIn, ReportCreateIn
from ..services.instruments import resolve_symbol
from ..services.reports import (
    AGENT_FOR_TYPE,
    initial_steps,
    library,
    report_out,
    report_summary,
    resolve_report_provider,
    start_report,
)
from ..timeutil import utcnow

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.post("", status_code=202)
async def create_report(body: ReportCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    symbol = None
    if body.type == "coin_deep_dive":
        if not body.symbol:
            raise ApiError(422, "validation_error", "coin_deep_dive 需要 symbol")
        symbol, _ = resolve_symbol(db, body.symbol)
    try:
        provider = resolve_report_provider(db, user, body.provider)
    except ProviderError as exc:
        raise ApiError(400, "provider_unavailable", str(exc)) from exc
    agent_name = AGENT_FOR_TYPE[body.type]
    lib = library()
    try:
        agent = lib.agent(agent_name)
    except LlmConfigError:
        agent = None
    report = Report(
        type=body.type,
        symbol=symbol,
        status="queued",
        provider=provider.name,
        model=provider.model,
        is_mock=bool(getattr(provider, "is_mock", False)),
        created_by_id=user.id,
        created_at=utcnow(),
        agent=agent_name,
        agent_version=agent.version if agent else None,
        skill_versions={},
        steps=initial_steps(agent),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    start_report(report.id, provider, lib)
    return report_out(db, report, user.id)


@router.get("")
def list_reports(
    type: Literal["coin_deep_dive", "daily_brief"] | None = None,
    symbol: str | None = Query(None, max_length=32),
    limit: int = Query(50, ge=1, le=200),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Report).order_by(Report.created_at.desc(), Report.id.desc()).limit(limit)
    if type:
        stmt = stmt.where(Report.type == type)
    if symbol:
        s = symbol.strip().upper()
        stmt = stmt.where(Report.symbol.in_([s, s + "USDT"]))
    return [report_summary(r) for r in db.scalars(stmt)]


@router.get("/{report_id}")
def get_report(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    r = db.get(Report, report_id)
    if r is None:
        raise ApiError(404, "not_found", "找不到報告")
    return report_out(db, r, user.id)


@router.post("/{report_id}/feedback", status_code=204)
def feedback(
    report_id: int, body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    if db.get(Report, report_id) is None:
        raise ApiError(404, "not_found", "找不到報告")
    fb = db.scalar(select(ReportFeedback).where(ReportFeedback.report_id == report_id, ReportFeedback.user_id == user.id))
    if fb is None:
        db.add(ReportFeedback(report_id=report_id, user_id=user.id, rating=body.rating, comment=body.comment))
    else:
        fb.rating = body.rating
        fb.comment = body.comment
        fb.updated_at = utcnow()
    db.commit()
    return Response(status_code=204)
