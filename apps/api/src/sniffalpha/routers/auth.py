from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import AuthSession, User
from ..schemas import LoginIn, PasswordChangeIn, UserOut
from ..security import SESSION_TTL, hash_password, hash_token, new_session_token, verify_password
from ..services.users import user_out
from ..timeutil import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Dummy hash so unknown usernames take as long as wrong passwords.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(func.lower(User.username) == body.username.strip().lower()))
    ok = verify_password(user.password_hash if user else _DUMMY_HASH, body.password)
    if user is None or not ok:
        raise ApiError(401, "invalid_credentials", "帳號或密碼錯誤")
    if not user.is_active:
        raise ApiError(403, "user_inactive", "帳號已停用")
    token = new_session_token()
    now = utcnow()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + SESSION_TTL,
            user_agent=(request.headers.get("user-agent") or "")[:255],
        )
    )
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    db.commit()
    request.state.refresh_session_token = token
    return user_out(user)


@router.post("/logout", status_code=204)
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    sid = getattr(request.state, "session_id", None)
    if sid is not None:
        db.execute(delete(AuthSession).where(AuthSession.id == sid))
        db.commit()
    request.state.refresh_session_token = None
    request.state.clear_session_cookie = True
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> dict:
    return user_out(user)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChangeIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    if not verify_password(user.password_hash, body.current_password):
        raise ApiError(400, "invalid_password", "目前密碼錯誤")
    user.password_hash = hash_password(body.new_password)
    # Invalidate the user's other sessions.
    sid = getattr(request.state, "session_id", None)
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != sid))
    db.commit()
    return Response(status_code=204)
