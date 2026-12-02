"""Application settings (env vars per docs/CONTRACTS.md section 1)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]  # apps/api


def _resolve(path: str) -> Path:
    p = Path(path).expanduser()
    return p if p.is_absolute() else (API_ROOT / p).resolve()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(API_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    env: Literal["dev", "prod"] = Field("dev", validation_alias="SNIFFALPHA_ENV")
    database_url: str = Field("sqlite:///../../data/sniffalpha.db", validation_alias="SNIFFALPHA_DATABASE_URL")
    master_key: str | None = Field(None, validation_alias="SNIFFALPHA_MASTER_KEY")
    llm_dir: str = Field("../../llm", validation_alias="SNIFFALPHA_LLM_DIR")
    llm_provider: Literal["mock", "gemini", "anthropic", "openai"] = Field(
        "mock", validation_alias="SNIFFALPHA_LLM_PROVIDER"
    )
    bootstrap_admin_password: str | None = Field(None, validation_alias="SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD")
    data_dir: str = Field("../../data", validation_alias="SNIFFALPHA_DATA_DIR")
    http_timeout: float = Field(10.0, validation_alias="SNIFFALPHA_HTTP_TIMEOUT")
    auto_sync_instruments: bool = Field(True, validation_alias="SNIFFALPHA_AUTO_SYNC_INSTRUMENTS")

    gemini_api_key: str | None = Field(None, validation_alias=AliasChoices("GEMINI_API_KEY"))
    anthropic_api_key: str | None = Field(None, validation_alias=AliasChoices("ANTHROPIC_API_KEY"))
    openai_api_key: str | None = Field(None, validation_alias=AliasChoices("OPENAI_API_KEY"))
    gemini_model: str = Field("gemini-flash-latest", validation_alias="GEMINI_MODEL")
    anthropic_model: str = Field("claude-opus-5-5", validation_alias="ANTHROPIC_MODEL")
    openai_model: str = Field("gpt-5.5", validation_alias="OPENAI_MODEL")

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url
        prefix = "sqlite:///"
        if url.startswith(prefix) and not url.startswith("sqlite:////") and ":memory:" not in url:
            rel = url[len(prefix):]
            path = _resolve(rel)
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"{prefix}{path}"
        return url

    @property
    def llm_path(self) -> Path:
        return _resolve(self.llm_dir)

    @property
    def data_path(self) -> Path:
        p = _resolve(self.data_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    def env_key(self, provider: str) -> str | None:
        return {
            "gemini": self.gemini_api_key,
            "anthropic": self.anthropic_api_key,
            "openai": self.openai_api_key,
        }.get(provider) or None

    def model_for(self, provider: str) -> str:
        return {
            "gemini": self.gemini_model,
            "anthropic": self.anthropic_model,
            "openai": self.openai_model,
            "mock": "mock-v1",
        }[provider]


@lru_cache
def get_settings() -> Settings:
    return Settings()
