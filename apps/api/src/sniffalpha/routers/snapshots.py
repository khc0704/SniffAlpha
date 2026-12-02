from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import Snapshot, User
from ..schemas import SnapshotIn, SnapshotOut
from ..services.instruments import resolve_symbol
from ..services.snapshot import create_snapshot, snapshot_out

router = APIRouter(prefix="/api/snapshots", tags=["snapshots"])


@router.post("", response_model=SnapshotOut)
async def create(body: SnapshotIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    symbol = base = None
    if body.scope == "coin":
        if not body.symbol:
            raise ApiError(422, "validation_error", "coin 快照需要 symbol")
        symbol, base = resolve_symbol(db, body.symbol)
    row = await create_snapshot(db, body.scope, symbol, base, user.id)
    return snapshot_out(row)


@router.get("/{snapshot_id}", response_model=SnapshotOut, dependencies=[Depends(get_current_user)])
def get(snapshot_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(Snapshot, snapshot_id)
    if row is None:
        raise ApiError(404, "not_found", "找不到快照")
    return snapshot_out(row)
