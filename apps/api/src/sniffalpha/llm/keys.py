from __future__ import annotations

from typing import Any, Literal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..errors import ApiError
from ..models import LlmCredential, User
from ..security import decrypt_secret, encrypt_secret
from ..timeutil import iso, utcnow
from .providers.base import Provider, ProviderError
from .providers.registry import PROVIDER_LABELS, PROVIDERS, REAL_PROVIDERS, build_provider

KeySource = Literal["user", "org", "env"]

__all__ = [
    "PROVIDERS",
    "REAL_PROVIDERS",
    "credential_out",
    "delete_credential",
    "key_source",
    "list_credentials",
    "llm_status",
    "resolve_key",
    "resolve_provider",
    "save_credential",
]


def _user_credential(db: Session, user_id: int, provider: str) -> LlmCredential | None:
    return db.scalar(
        select(LlmCredential)
        .where(LlmCredential.scope == "user", LlmCredential.user_id == user_id, LlmCredential.provider == provider)
        .order_by(LlmCredential.id.desc())
    )


def _org_credential(db: Session, provider: str) -> LlmCredential | None:
    return db.scalar(
        select(LlmCredential)
        .where(LlmCredential.scope == "org", LlmCredential.provider == provider)
        .order_by(LlmCredential.id.desc())
    )


def _stored_credential(db: Session, user_id: int | None, provider: str) -> LlmCredential | None:
    if user_id is not None:
        own = _user_credential(db, user_id, provider)
        if own is not None:
            return own
    return _org_credential(db, provider)


def resolve_key(db: Session, user_id: int | None, provider: str) -> tuple[str | None, KeySource | None]:
    if provider not in REAL_PROVIDERS:
        return None, None
    cred = _stored_credential(db, user_id, provider)
    if cred is not None:
        return decrypt_secret(cred.encrypted_key), cred.scope  # type: ignore[return-value]
    env = get_settings().env_key(provider)
    if env:
        return env, "env"
    return None, None


def key_source(db: Session, user_id: int | None, provider: str) -> KeySource | None:
    if provider not in REAL_PROVIDERS:
        return None
    cred = _stored_credential(db, user_id, provider)
    if cred is not None:
        return cred.scope  # type: ignore[return-value]
    return "env" if get_settings().env_key(provider) else None


def resolve_provider(db: Session, user: User, provider: str | None = None) -> Provider:
    settings = get_settings()
    name = provider or settings.llm_provider
    if name == "mock":
        return build_provider("mock", api_key=None, model=None)
    if name not in REAL_PROVIDERS:
        raise ProviderError(f"不支援的 LLM 供應商：{name}")
    api_key, _ = resolve_key(db, user.id, name)
    if not api_key:
        raise ProviderError(
            f"尚未設定 {PROVIDER_LABELS[name]} 的 API key。請到「設定」頁面新增個人 key，或請管理員設定公司 key。"
        )
    return build_provider(name, api_key=api_key, model=settings.model_for(name))


def llm_status(db: Session, user: User) -> dict[str, Any]:
    settings = get_settings()
    providers = []
    for name in PROVIDERS:
        source = key_source(db, user.id, name)
        providers.append(
            {
                "provider": name,
                "available": name == "mock" or source is not None,
                "key_source": source,
                "model": settings.model_for(name),
            }
        )
    return {"default_provider": settings.llm_provider, "providers": providers}


def credential_out(c: LlmCredential) -> dict[str, Any]:
    return {
        "id": c.id,
        "scope": c.scope,
        "provider": c.provider,
        "key_last4": c.key_last4,
        "created_at": iso(c.created_at),
        "created_by": c.created_by.username if c.created_by else None,
    }


def list_credentials(db: Session, user: User) -> list[LlmCredential]:
    return list(
        db.scalars(
            select(LlmCredential)
            .where(
                or_(
                    LlmCredential.scope == "org",
                    (LlmCredential.scope == "user") & (LlmCredential.user_id == user.id),
                )
            )
            .order_by(LlmCredential.scope, LlmCredential.provider, LlmCredential.id)
        )
    )


def save_credential(db: Session, user: User, scope: str, provider: str, api_key: str) -> LlmCredential:
    if scope not in ("user", "org"):
        raise ApiError(422, "validation_error", "scope 必須是 user 或 org")
    if provider not in REAL_PROVIDERS:
        raise ApiError(422, "validation_error", f"不支援的供應商：{provider}")
    if scope == "org" and user.role != "admin":
        raise ApiError(403, "forbidden", "只有管理員可以設定公司 key")
    key = api_key.strip()
    if len(key) < 8 or any(ch.isspace() for ch in key):
        raise ApiError(422, "validation_error", "API key 格式不正確")
    existing = _user_credential(db, user.id, provider) if scope == "user" else _org_credential(db, provider)
    cred = existing or LlmCredential(scope=scope, provider=provider, user_id=user.id if scope == "user" else None)
    cred.encrypted_key = encrypt_secret(key)
    cred.key_last4 = key[-4:]
    cred.created_by_id = user.id
    cred.created_at = utcnow()
    if existing is None:
        db.add(cred)
    db.commit()
    db.refresh(cred)
    return cred


def delete_credential(db: Session, user: User, credential_id: int) -> None:
    cred = db.get(LlmCredential, credential_id)
    if cred is None:
        raise ApiError(404, "not_found", "找不到這把 key")
    is_owner = cred.scope == "user" and cred.user_id == user.id
    if not (is_owner or user.role == "admin"):
        raise ApiError(403, "forbidden", "權限不足")
    db.delete(cred)
    db.commit()
