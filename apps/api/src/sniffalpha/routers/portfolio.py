from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user, require_writer
from ..errors import ApiError
from ..models import Position, User
from ..schemas import PositionIn, PositionOut, PositionPatchIn
from ..services.instruments import resolve_symbol
from ..timeutil import iso, utcnow

router = APIRouter(prefix="/api/portfolio/positions", tags=["portfolio"])


def position_out(p: Position) -> dict:
    return {
        "id": p.id,
        "symbol": p.symbol,
        "side": p.side,
        "weight_pct": p.weight_pct,
        "entry_price": p.entry_price,
        "leverage": p.leverage,
        "note": p.note,
        "updated_at": iso(p.updated_at),
    }


def _validate(weight: float | None, entry: float | None, lev: float | None) -> None:
    if weight is not None and not (0 <= weight <= 1000):
        raise ApiError(422, "validation_error", "weight_pct 必須介於 0 與 1000 之間")
    if entry is not None and entry <= 0:
        raise ApiError(422, "validation_error", "entry_price 必須大於 0")
    if lev is not None and not (0 < lev <= 200):
        raise ApiError(422, "validation_error", "leverage 必須介於 0 與 200 之間")


@router.get("", response_model=list[PositionOut], dependencies=[Depends(get_current_user)])
def list_positions(db: Session = Depends(get_db)) -> list[dict]:
    return [position_out(p) for p in db.scalars(select(Position).order_by(Position.weight_pct.desc(), Position.id))]


@router.post("", response_model=PositionOut)
def create_position(body: PositionIn, user: User = Depends(require_writer), db: Session = Depends(get_db)) -> dict:
    _validate(body.weight_pct, body.entry_price, body.leverage)
    symbol, _ = resolve_symbol(db, body.symbol)
    p = Position(
        symbol=symbol,
        side=body.side,
        weight_pct=body.weight_pct,
        entry_price=body.entry_price,
        leverage=body.leverage,
        note=body.note,
        created_by_id=user.id,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return position_out(p)


@router.patch("/{position_id}", response_model=PositionOut)
def patch_position(
    position_id: int, body: PositionPatchIn, _: User = Depends(require_writer), db: Session = Depends(get_db)
) -> dict:
    p = db.get(Position, position_id)
    if p is None:
        raise ApiError(404, "not_found", "找不到持倉")
    data = body.model_dump(exclude_unset=True)
    _validate(data.get("weight_pct"), data.get("entry_price"), data.get("leverage"))
    if "symbol" in data and data["symbol"]:
        data["symbol"], _ = resolve_symbol(db, data["symbol"])
    for k, v in data.items():
        if k in ("symbol", "side", "weight_pct") and v is None:
            continue
        setattr(p, k, v)
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    return position_out(p)


@router.delete("/{position_id}", status_code=204)
def delete_position(position_id: int, _: User = Depends(require_writer), db: Session = Depends(get_db)) -> Response:
    p = db.get(Position, position_id)
    if p is None:
        raise ApiError(404, "not_found", "找不到持倉")
    db.delete(p)
    db.commit()
    return Response(status_code=204)
