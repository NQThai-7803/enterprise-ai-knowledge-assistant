"""BR-17: generation status of chat messages, answered by a background job

Revision ID: 20261129_0015
Revises: 20261120_0014
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261129_0015"
down_revision: str | Sequence[str] | None = "20261120_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUSES = "'PENDING', 'STREAMING', 'COMPLETED', 'FAILED', 'CANCELLED'"


def upgrade() -> None:
    # Every stored message is a finished one: the server default fills existing rows.
    op.add_column(
        "chat_messages",
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="COMPLETED",
        ),
    )
    op.add_column("chat_messages", sa.Column("error_code", sa.String(length=64), nullable=True))
    op.add_column(
        "chat_messages", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "chat_messages",
        sa.Column("reply_to_message_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_messages_reply_to_message_id_chat_messages",
        "chat_messages",
        "chat_messages",
        ["reply_to_message_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_chat_messages_status_known", "chat_messages", f"status IN ({_STATUSES})"
    )
    op.drop_constraint("ck_chat_messages_content_not_blank", "chat_messages", type_="check")
    op.create_check_constraint(
        "ck_chat_messages_content_not_blank",
        "chat_messages",
        "status <> 'COMPLETED' OR char_length(btrim(content)) > 0",
    )
    op.create_index(
        "ix_chat_messages_running",
        "chat_messages",
        ["session_id"],
        postgresql_where=sa.text("status IN ('PENDING', 'STREAMING')"),
    )


def downgrade() -> None:
    # Answers that never finished have no content and cannot satisfy the old constraint.
    op.execute("DELETE FROM chat_messages WHERE char_length(btrim(content)) = 0")
    op.drop_index("ix_chat_messages_running", table_name="chat_messages")
    op.drop_constraint("ck_chat_messages_content_not_blank", "chat_messages", type_="check")
    op.create_check_constraint(
        "ck_chat_messages_content_not_blank",
        "chat_messages",
        "char_length(btrim(content)) > 0",
    )
    op.drop_constraint("ck_chat_messages_status_known", "chat_messages", type_="check")
    op.drop_constraint(
        "fk_chat_messages_reply_to_message_id_chat_messages", "chat_messages", type_="foreignkey"
    )
    op.drop_column("chat_messages", "reply_to_message_id")
    op.drop_column("chat_messages", "started_at")
    op.drop_column("chat_messages", "error_code")
    op.drop_column("chat_messages", "status")
