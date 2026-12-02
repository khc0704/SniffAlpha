"""report maturity price

Revision ID: 7c4e2a9d5b10
Revises: 1f8ab3823784
Create Date: 2026-12-03 00:00:00.000000

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7c4e2a9d5b10"
down_revision: str | None = "1f8ab3823784"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("reports") as batch:
        batch.add_column(sa.Column("maturity_price", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("reports") as batch:
        batch.drop_column("maturity_price")
