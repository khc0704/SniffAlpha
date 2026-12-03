from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user, require_writer
from ..models import User
from ..services import decisions as svc

router = APIRouter(prefix="/api/decisions", tags=["decisions"])


@router.get("")
async def list_decisions(
    symbol: str | None = Query(None, max_length=32),
    status: svc.Status | None = None,
    mine: bool = False,
    report_id: int | None = Query(None, ge=1),
    limit: int = Query(100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = svc.list_decisions(db, user, symbol=symbol, status=status, mine=mine, limit=limit, report_id=report_id)
    return await svc.present(rows)


@router.post("", status_code=201)
async def create_decision(
    body: svc.DecisionIn, user: User = Depends(require_writer), db: Session = Depends(get_db)
) -> dict[str, Any]:
    d, price = await svc.create_decision(db, user, body)
    return (await svc.present([d], known={d.symbol: price} if price is not None else None))[0]


@router.get("/{decision_id}")
async def get_decision(
    decision_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return (await svc.present([svc.get_decision(db, decision_id)]))[0]


@router.patch("/{decision_id}")
async def patch_decision(
    decision_id: int,
    body: svc.DecisionPatch,
    user: User = Depends(require_writer),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    d = svc.update_decision(db, user, decision_id, body)
    return (await svc.present([d]))[0]
