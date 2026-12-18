"""Add document_chunks.page_offsets: where each page begins in a chunk's text (T23).

Revision ID: 20261218_0016
Revises: 20261129_0015
Create Date: 2026-12-18 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261218_0016"
down_revision: str | Sequence[str] | None = "20261129_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NULL on stored chunks: their citations keep the chunk's first page until the document is
    # processed again.
    op.add_column(
        "document_chunks", sa.Column("page_offsets", sa.ARRAY(sa.Integer()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("document_chunks", "page_offsets")
