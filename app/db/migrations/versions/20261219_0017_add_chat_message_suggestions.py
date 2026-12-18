"""store the sections a refusal offers instead (T10, DEC-064)

Revision ID: 20261219_0017
Revises: 20261218_0016
Create Date: 2026-12-19 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261219_0017"
down_revision: str | Sequence[str] | None = "20261218_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable: only refusals with RAG_CLARIFY_SUGGESTIONS_ENABLED have suggestions.
    op.add_column("chat_messages", sa.Column("suggestions", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("chat_messages", "suggestions")
