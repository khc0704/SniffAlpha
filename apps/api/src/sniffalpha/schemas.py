"""API request/response models (shapes per docs/CONTRACTS.md section 3)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Role = Literal["admin", "trader", "researcher"]


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: Role
    is_active: bool
    created_at: str


class LoginIn(BaseModel):
    username: str
    password: str


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class UserCreateIn(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_.\-]+$")
    display_name: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=8)
    role: Role = "researcher"


class UserPatchIn(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=128)
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=8)


class InstrumentOut(BaseModel):
    symbol: str
    base: str
    quote: str
    venue: str
    market: str
    asset_class: str
    status: str


class WatchlistIn(BaseModel):
    symbol: str
    note: str | None = None


class WatchlistItemOut(BaseModel):
    id: int
    symbol: str
    base: str
    note: str | None
    added_at: str


class PositionIn(BaseModel):
    symbol: str
    side: Literal["long", "short"]
    weight_pct: float
    entry_price: float | None = None
    leverage: float | None = None
    note: str | None = None


class PositionPatchIn(BaseModel):
    symbol: str | None = None
    side: Literal["long", "short"] | None = None
    weight_pct: float | None = None
    entry_price: float | None = None
    leverage: float | None = None
    note: str | None = None


class PositionOut(BaseModel):
    id: int
    symbol: str
    side: str
    weight_pct: float
    entry_price: float | None
    leverage: float | None
    note: str | None
    updated_at: str


class SnapshotIn(BaseModel):
    scope: Literal["coin", "market"]
    symbol: str | None = None


class SnapshotOut(BaseModel):
    id: int
    scope: str
    symbol: str | None
    created_at: str
    evidence: list[dict[str, Any]]
    errors: list[dict[str, Any]]


class CredentialIn(BaseModel):
    scope: Literal["user", "org"]
    provider: Literal["gemini", "anthropic", "openai"]
    api_key: str = Field(min_length=8, max_length=512)


class CredentialOut(BaseModel):
    id: int
    scope: str
    provider: str
    key_last4: str
    created_at: str
    created_by: str | None


class ReportCreateIn(BaseModel):
    type: Literal["coin_deep_dive", "daily_brief"]
    symbol: str | None = None
    provider: Literal["mock", "gemini", "anthropic", "openai"] | None = None


class FeedbackIn(BaseModel):
    rating: Literal["useful", "not_useful", "adopted"]
    comment: str | None = None
