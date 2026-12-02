from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import User
from ..services import radar
from ..services.instruments import resolve_symbol
from .watchlist import user_watchlist

router = APIRouter(prefix="/api/radar", tags=["radar"])


@router.get("")
async def get_radar(
    symbols: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    targets: list[tuple[str, str]] = []
    errors: list[dict[str, str]] = []
    if symbols is None:
        targets = [(w.symbol, w.base) for w in user_watchlist(db, user)][: radar.MAX_SYMBOLS]
    else:
        raw = list(dict.fromkeys(s.strip() for s in symbols.split(",") if s.strip()))
        if len(raw) > radar.MAX_SYMBOLS:
            raise ApiError(400, "too_many_symbols", f"一次最多掃描 {radar.MAX_SYMBOLS} 檔")
        for s in raw:
            try:
                target = resolve_symbol(db, s)
            except ApiError as exc:
                errors.append({"symbol": s.upper(), "message": exc.detail})
                continue
            if target not in targets:
                targets.append(target)
    return await radar.scan(targets, errors)
