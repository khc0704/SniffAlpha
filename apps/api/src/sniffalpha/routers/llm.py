from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..llm import keys
from ..models import User
from ..schemas import CredentialIn, CredentialOut

router = APIRouter(prefix="/api/llm", tags=["llm"])


@router.get("/status")
def status(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return keys.llm_status(db, user)


@router.get("/credentials", response_model=list[CredentialOut])
def list_credentials(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [keys.credential_out(c) for c in keys.list_credentials(db, user)]


@router.put("/credentials", response_model=CredentialOut)
@router.post("/credentials", response_model=CredentialOut)
def save_credential(
    body: CredentialIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    cred = keys.save_credential(db, user, body.scope, body.provider, body.api_key)
    return keys.credential_out(cred)


@router.delete("/credentials/{credential_id}", status_code=204)
def delete_credential(
    credential_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    keys.delete_credential(db, user, credential_id)
    return Response(status_code=204)
