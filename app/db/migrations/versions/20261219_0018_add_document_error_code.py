"""store why document processing failed as a stable code (BR-7)

Revision ID: 20261219_0018
Revises: 20261219_0017
Create Date: 2026-12-19 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261219_0018"
down_revision: str | Sequence[str] | None = "20261219_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable: only FAILED documents have one; documents that failed before have none.
    op.add_column("documents", sa.Column("error_code", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "error_code")
