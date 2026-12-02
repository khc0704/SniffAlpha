"""Password hashing, session tokens and key encryption."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet

from .config import get_settings

log = logging.getLogger("sniffalpha.security")

SESSION_COOKIE = "sa_session"
SESSION_TTL = timedelta(days=7)
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "sniffalpha"

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@lru_cache
def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.master_key
    if not key:
        if settings.is_prod:
            raise RuntimeError("SNIFFALPHA_MASTER_KEY must be set in prod")
        path = settings.data_path / "master.key"
        if path.exists():
            key = path.read_text().strip()
        else:
            key = Fernet.generate_key().decode()
            path.write_text(key)
            try:
                path.chmod(0o600)
            except OSError:  # pragma: no cover
                pass
            log.info("generated dev master key at %s", path)
    return Fernet(key.encode() if isinstance(key, str) else key)


def reset_fernet() -> None:
    _fernet.cache_clear()


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
