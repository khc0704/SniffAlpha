from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import User, WatchlistItem
from ..schemas import WatchlistIn, WatchlistItemOut
from ..services.instruments import resolve_symbol
from ..timeutil import iso

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


def item_out(w: WatchlistItem) -> dict:
    return {"id": w.id, "symbol": w.symbol, "base": w.base, "note": w.note, "added_at": iso(w.added_at)}


def user_watchlist(db: Session, user: User) -> list[WatchlistItem]:
    return list(
        db.scalars(select(WatchlistItem).where(WatchlistItem.user_id == user.id).order_by(WatchlistItem.id))
    )


@router.get("", response_model=list[WatchlistItemOut])
def list_items(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [item_out(w) for w in user_watchlist(db, user)]


@router.post("", response_model=WatchlistItemOut)
def add_item(body: WatchlistIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    symbol, base = resolve_symbol(db, body.symbol)
    existing = db.scalar(
        select(WatchlistItem).where(WatchlistItem.user_id == user.id, WatchlistItem.symbol == symbol)
    )
    if existing is not None:
        raise ApiError(409, "already_in_watchlist", f"{symbol} 已在觀察清單中")
    w = WatchlistItem(user_id=user.id, symbol=symbol, base=base, note=body.note)
    db.add(w)
    db.commit()
    db.refresh(w)
    return item_out(w)


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    w = db.get(WatchlistItem, item_id)
    if w is None or w.user_id != user.id:
        raise ApiError(404, "not_found", "找不到觀察清單項目")
    db.delete(w)
    db.commit()
    return Response(status_code=204)
