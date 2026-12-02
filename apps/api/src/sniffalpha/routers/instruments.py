from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..adapters.http import SourceError
from ..db import get_db
from ..deps import get_current_user, require_admin
from ..errors import ApiError
from ..schemas import InstrumentOut
from ..services.instruments import instrument_out, search, sync_instruments

router = APIRouter(prefix="/api/instruments", tags=["instruments"])


@router.get("", response_model=list[InstrumentOut], dependencies=[Depends(get_current_user)])
def list_instruments(
    q: str = Query("", max_length=32), limit: int = Query(20, ge=1, le=200), db: Session = Depends(get_db)
) -> list[dict]:
    return [instrument_out(i) for i in search(db, q, limit)]


@router.post("/sync", dependencies=[Depends(require_admin)])
async def sync() -> dict:
    try:
        count = await sync_instruments()
    except SourceError as exc:
        raise ApiError(502, "source_unavailable", f"Binance 同步失敗：{exc.message}") from exc
    return {"count": count}
