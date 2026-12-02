"""User creation, bootstrap admin, serialization."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import User, WatchlistItem
from ..security import hash_password
from ..timeutil import iso

log = logging.getLogger("sniffalpha.users")

DEFAULT_WATCHLIST = ["BTC", "ETH", "SOL", "BNB", "XRP"]


def user_out(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": iso(user.created_at),
    }


def create_user(db: Session, *, username: str, password: str, role: str, display_name: str | None = None) -> User:
    username = username.strip()
    if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        raise ApiError(409, "username_taken", "使用者名稱已存在")
    user = User(
        username=username,
        display_name=(display_name or username).strip(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    for base in DEFAULT_WATCHLIST:
        db.add(WatchlistItem(user_id=user.id, symbol=f"{base}USDT", base=base))
    db.commit()
    db.refresh(user)
    return user


def bootstrap_admin(db: Session, password: str | None) -> User | None:
    if not password:
        return None
    if db.scalar(select(func.count(User.id))):
        return None
    user = create_user(db, username="admin", password=password, role="admin", display_name="Administrator")
    log.info("bootstrap admin user created")
    return user
