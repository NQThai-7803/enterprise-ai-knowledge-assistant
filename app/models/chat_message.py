from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ChatMessageRole, ChatMessageStatus

if TYPE_CHECKING:
    from app.models.chat_session import ChatSession
    from app.models.feedback import Feedback
    from app.models.message_citation import MessageCitation


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        # BR-17: an answer still running, failed or cancelled has no content yet.
        CheckConstraint(
            "status <> 'COMPLETED' OR char_length(btrim(content)) > 0",
            name="ck_chat_messages_content_not_blank",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'STREAMING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_chat_messages_status_known",
        ),
        CheckConstraint(
            "response_time_ms IS NULL OR response_time_ms >= 0",
            name="ck_chat_messages_response_time_non_negative",
        ),
        CheckConstraint(
            "prompt_tokens IS NULL OR prompt_tokens >= 0",
            name="ck_chat_messages_prompt_tokens_non_negative",
        ),
        CheckConstraint(
            "completion_tokens IS NULL OR completion_tokens >= 0",
            name="ck_chat_messages_completion_tokens_non_negative",
        ),
        CheckConstraint(
            "grounding_status IS NULL OR grounding_status IN ('ANSWERED', 'NO_ANSWER')",
            name="ck_chat_messages_grounding_status_known",
        ),
        Index("ix_chat_messages_session_created", "session_id", "created_at", "id"),
        Index(
            "ix_chat_messages_running",
            "session_id",
            postgresql_where=text("status IN ('PENDING', 'STREAMING')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[ChatMessageRole] = mapped_column(
        Enum(ChatMessageRole, name="chat_message_role"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    retrieval_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # BR-3: ANSWERED or NO_ANSWER on assistant messages; NULL on user messages and on messages
    # stored before revision 20261120_0013.
    grounding_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # BR-3: the answer cut into verified / unverified sentences with their citation numbers;
    # NULL on user messages, NO_ANSWER messages and rows stored before revision 20261120_0014.
    segments: Mapped[list[dict[str, object]] | None] = mapped_column(JSONB, nullable=True)
    # T10 (revision 20261219_0017): on a refusal, the sections offered instead, each with its
    # label, question, document_id and document_title; NULL otherwise.
    suggestions: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    # BR-17 (revision 20261129_0015): the generation status, shared by a question and its answer.
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=ChatMessageStatus.COMPLETED.value,
        server_default=ChatMessageStatus.COMPLETED.value,
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # BR-17: an answer's question; NULL on questions and on rows stored by the synchronous path.
    reply_to_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("chat_messages.id", ondelete="CASCADE"),
        nullable=True,
    )

    session: Mapped[ChatSession] = relationship("ChatSession", back_populates="messages")
    citations: Mapped[list[MessageCitation]] = relationship(
        "MessageCitation",
        back_populates="message",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    feedback: Mapped[list[Feedback]] = relationship(
        "Feedback",
        back_populates="message",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
