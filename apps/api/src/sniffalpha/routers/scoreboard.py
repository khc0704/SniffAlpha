from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..services.scoreboard import build_scoreboard

router = APIRouter(prefix="/api/scoreboard", tags=["scoreboard"], dependencies=[Depends(get_current_user)])


@router.get("")
async def scoreboard(
    days: int = Query(30, ge=1, le=365),
    symbol: str | None = Query(None, max_length=32),
    provider: str | None = Query(None, max_length=16),
    include_mock: bool = True,
    db: Session = Depends(get_db),
) -> dict:
    return await build_scoreboard(db, days=days, symbol=symbol, provider=provider, include_mock=include_mock)
