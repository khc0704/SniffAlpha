"""FastAPI dependencies: current user, roles."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .errors import ApiError
from .models import AuthSession, User
from .security import SESSION_COOKIE, SESSION_TTL, hash_token
from .timeutil import utcnow

_REFRESH_AFTER = timedelta(minutes=1)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise ApiError(401, "unauthorized", "請先登入")
    sess = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    now = utcnow()
    if sess is None or sess.expires_at <= now:
        if sess is not None:
            db.delete(sess)
            db.commit()
        request.state.clear_session_cookie = True
        raise ApiError(401, "session_expired", "登入已過期，請重新登入")
    user = sess.user
    if not user.is_active:
        raise ApiError(401, "user_inactive", "帳號已停用")
    # sliding expiry
    if now - sess.last_seen_at > _REFRESH_AFTER:
        sess.last_seen_at = now
        sess.expires_at = now + SESSION_TTL
        db.commit()
    request.state.refresh_session_token = token
    request.state.session_id = sess.id
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, "forbidden", "權限不足")
        return user

    return _dep


require_admin = require_roles("admin")
require_writer = require_roles("admin", "trader")
