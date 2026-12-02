"""Run Alembic migrations programmatically."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from .config import API_ROOT, get_settings


def alembic_config() -> Config:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(API_ROOT) / "migrations"))
    cfg.set_main_option("sqlalchemy.url", get_settings().resolved_database_url)
    cfg.attributes["configure_logger"] = False
    return cfg


def upgrade_db() -> None:
    command.upgrade(alembic_config(), "head")
