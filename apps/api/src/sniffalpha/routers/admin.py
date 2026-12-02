from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_admin
from ..errors import ApiError
from ..models import AuthSession, User
from ..schemas import UserCreateIn, UserOut, UserPatchIn
from ..security import hash_password
from ..services.users import create_user, user_out

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    return [user_out(u) for u in db.scalars(select(User).order_by(User.id))]


@router.post("/users", response_model=UserOut)
def add_user(body: UserCreateIn, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    user = create_user(
        db, username=body.username, password=body.password, role=body.role, display_name=body.display_name
    )
    return user_out(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def patch_user(
    user_id: int, body: UserPatchIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> dict:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "找不到使用者")
    if user.id == admin.id and (body.is_active is False or (body.role is not None and body.role != "admin")):
        raise ApiError(400, "cannot_demote_self", "不能停用自己或移除自己的管理員權限")
    if body.display_name is not None:
        user.display_name = body.display_name.strip()
    if body.role is not None:
        user.role = body.role
    revoke = False
    if body.is_active is not None:
        user.is_active = body.is_active
        revoke = revoke or not body.is_active
    if body.password is not None:
        user.password_hash = hash_password(body.password)
        revoke = True
    if revoke:
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    db.commit()
    db.refresh(user)
    return user_out(user)
