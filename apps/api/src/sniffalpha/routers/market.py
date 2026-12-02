from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..adapters import binance_spot
from ..adapters.http import SourceError
from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import User
from ..services import market
from ..services.instruments import resolve_symbol
from .watchlist import user_watchlist

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/board")
async def board(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    items = [(w.symbol, w.base) for w in user_watchlist(db, user)]
    db.close()
    return await market.board(items)


@router.get("/klines", dependencies=[Depends(get_current_user)])
async def klines(
    symbol: str = Query(..., max_length=32),
    interval: Literal["15m", "1h", "4h", "1d"] = "1h",
    limit: int = Query(300, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[dict]:
    sym, _ = resolve_symbol(db, symbol)
    db.close()
    try:
        rows = await binance_spot.klines(sym, interval, limit)
    except SourceError as exc:
        raise ApiError(502, "source_unavailable", f"K 線資料暫時無法取得：{exc.message}") from exc
    return [{"t": r["t"], "o": r["o"], "h": r["h"], "l": r["l"], "c": r["c"], "v": r["v"]} for r in rows]


@router.get("/overview", dependencies=[Depends(get_current_user)])
async def overview() -> dict:
    return await market.overview()
