from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import __version__
from ..adapters.http import health_list
from ..deps import get_current_user

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@router.get("/system/sources", dependencies=[Depends(get_current_user)])
def sources() -> list[dict]:
    return health_list()
