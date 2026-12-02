"""LLM API key storage (Fernet-encrypted) and resolution: user -> org -> env."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import LlmCredential
from ..security import decrypt_secret
from ..timeutil import iso

PROVIDERS = ["mock", "gemini", "anthropic", "openai"]
REAL_PROVIDERS = ["gemini", "anthropic", "openai"]


def credential_out(c: LlmCredential) -> dict:
    return {
        "id": c.id,
        "scope": c.scope,
        "provider": c.provider,
        "key_last4": c.key_last4,
        "created_at": iso(c.created_at),
        "created_by": c.created_by.username if c.created_by else None,
    }


def resolve_key(db: Session, user_id: int | None, provider: str) -> tuple[str | None, str | None]:
    """Return (api_key, source) where source is user | org | env | None."""
    if provider == "mock":
        return None, None
    if user_id is not None:
        c = db.scalar(
            select(LlmCredential)
            .where(LlmCredential.scope == "user", LlmCredential.user_id == user_id, LlmCredential.provider == provider)
            .order_by(LlmCredential.id.desc())
        )
        if c is not None:
            return decrypt_secret(c.encrypted_key), "user"
    c = db.scalar(
        select(LlmCredential)
        .where(LlmCredential.scope == "org", LlmCredential.provider == provider)
        .order_by(LlmCredential.id.desc())
    )
    if c is not None:
        return decrypt_secret(c.encrypted_key), "org"
    env = get_settings().env_key(provider)
    if env:
        return env, "env"
    return None, None


def key_source(db: Session, user_id: int | None, provider: str) -> str | None:
    if provider == "mock":
        return None
    if user_id is not None and db.scalar(
        select(LlmCredential.id).where(
            LlmCredential.scope == "user", LlmCredential.user_id == user_id, LlmCredential.provider == provider
        )
    ):
        return "user"
    if db.scalar(select(LlmCredential.id).where(LlmCredential.scope == "org", LlmCredential.provider == provider)):
        return "org"
    if get_settings().env_key(provider):
        return "env"
    return None


def effective_default(db: Session, user_id: int | None) -> str:
    configured = get_settings().llm_provider
    if configured == "mock" or key_source(db, user_id, configured):
        return configured
    return "mock"
