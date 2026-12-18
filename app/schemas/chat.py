from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer

from app.chat.models import ChatAnswerResult, GroundingStatus
from app.citations.excerpt import evidence_spans
from app.models import ChatMessage, ChatSession, CitationSourceType, FeedbackRating
from app.repositories.chat_message_repository import VisibleChatMessageRow
from app.repositories.chat_session_repository import ChatSessionListRow
from app.schemas.common import PaginationMeta

CHAT_SESSION_TITLE_SCHEMA_MAX_CHARACTERS = 200
CHAT_MESSAGE_SCHEMA_MAX_CHARACTERS = 12000
ChatMessageStatusName = Literal["PENDING", "STREAMING", "COMPLETED", "FAILED", "CANCELLED"]


class ChatSessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=CHAT_SESSION_TITLE_SCHEMA_MAX_CHARACTERS)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class ChatMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(max_length=CHAT_MESSAGE_SCHEMA_MAX_CHARACTERS)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            msg = "Chat message content must not be empty."
            raise ValueError(msg)
        return normalized


class ChatSessionSummary(BaseModel):
    id: UUID
    title: str | None
    is_archived: bool
    message_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_session_row(cls, row: ChatSessionListRow) -> ChatSessionSummary:
        return cls(
            id=row.chat_session.id,
            title=row.chat_session.title,
            is_archived=row.chat_session.is_archived,
            message_count=row.visible_message_count,
            created_at=row.chat_session.created_at,
            updated_at=row.chat_session.updated_at,
        )

    @classmethod
    def from_session(
        cls, chat_session: ChatSession, *, message_count: int = 0
    ) -> ChatSessionSummary:
        return cls(
            id=chat_session.id,
            title=chat_session.title,
            is_archived=chat_session.is_archived,
            message_count=message_count,
            created_at=chat_session.created_at,
            updated_at=chat_session.updated_at,
        )


class EvidenceSpan(BaseModel):
    """One piece of the evidence inside ``excerpt``: [start, end) in characters (BR-15)."""

    start: int = Field(ge=0)
    end: int = Field(gt=0)


class CitationRead(BaseModel):
    document_id: UUID | None
    document_title: str
    chunk_id: UUID | None
    page_number: int = Field(gt=0)
    excerpt: str
    evidence_text: str | None = None
    # BR-15: where the evidence sits in this excerpt; [] when it is not found (no highlight).
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    relevance_score: float | None
    citation_order: int = Field(ge=1)
    source_type: CitationSourceType | None = None
    source_url: str | None = None

    @model_serializer(mode="wrap")
    def serialize_citation(self, handler):  # noqa: ANN001, ANN202
        data = handler(self)
        if data.get("source_type") is None:
            data.pop("source_type", None)
        if data.get("source_url") is None:
            data.pop("source_url", None)
        if data.get("evidence_text") is None:
            data.pop("evidence_text", None)
        return data

    @classmethod
    def from_citation(cls, citation: object) -> CitationRead:
        source_type = CitationSourceType(
            getattr(citation, "source_type", CitationSourceType.INTERNAL)
        )
        evidence_text = getattr(citation, "evidence_text", None)
        return cls(
            document_id=getattr(citation, "document_id", None),
            document_title=citation.document_title,
            chunk_id=getattr(citation, "chunk_id", None),
            page_number=citation.page_number,
            excerpt=citation.excerpt,
            evidence_text=evidence_text,
            # Computed on read from the stored pair, so older citations get spans too.
            evidence_spans=[
                EvidenceSpan(start=start, end=end)
                for start, end in evidence_spans(citation.excerpt, evidence_text)
            ],
            relevance_score=citation.relevance_score,
            citation_order=citation.citation_order,
            source_type=source_type if source_type == CitationSourceType.WEB else None,
            source_url=(
                getattr(citation, "source_url", None)
                if source_type == CitationSourceType.WEB
                else None
            ),
        )


class AnswerSegment(BaseModel):
    """BR-3: one sentence of an answer; citation_ids are its citations' citation_order.
    BR-12: break_after is what separates it from the next one ("none" = one space)."""

    kind: Literal["verified", "unverified"]
    text: str
    citation_ids: list[int] = Field(default_factory=list)
    # Segments stored before BR-12 have no break_after and read as "none".
    break_after: Literal["none", "line", "paragraph"] = "none"


class MyFeedback(BaseModel):
    """BR-18: the viewer's own rating of an answer, and their note."""

    rating: FeedbackRating
    reason: str | None


class SuggestionRead(BaseModel):
    """T10: a section offered after a refusal; pressing it sends `question`."""

    label: str
    document_title: str
    question: str


def suggestion_document_ids(*stored: list[dict[str, str]] | None) -> set[UUID]:
    return {UUID(entry["document_id"]) for entries in stored if entries for entry in entries}


def shown_suggestions(
    stored: list[dict[str, str]] | None, readable_titles: dict[UUID, str] | None
) -> list[SuggestionRead] | None:
    """The stored options whose document the viewer may read now (readable_titles), with its
    current title; None when fewer than two remain. readable_titles None: the answer was just
    made from chunks the permission filter let through, so the stored titles are shown."""
    shown = [
        SuggestionRead(
            label=entry["label"],
            document_title=entry["document_title"]
            if readable_titles is None
            else readable_titles[UUID(entry["document_id"])],
            question=entry["question"],
        )
        for entry in stored or ()
        if readable_titles is None or UUID(entry["document_id"]) in readable_titles
    ]
    return shown if len(shown) >= 2 else None


class ChatMessageRead(BaseModel):
    id: UUID
    role: Literal["USER", "ASSISTANT"]
    content: str
    response_time_ms: int | None
    citations: list[CitationRead] = Field(default_factory=list)
    created_at: datetime
    # BR-3: ANSWERED or NO_ANSWER on assistant messages; null on user messages and on assistant
    # messages stored before the status was kept.
    grounding_status: GroundingStatus | None = None
    # BR-3: null on user messages, NO_ANSWER messages and older answers; content is unchanged.
    segments: list[AnswerSegment] | None = None
    # BR-17: a question shares its answer's status. Content stays empty until the answer is
    # validated (COMPLETED); FAILED carries error_code.
    status: ChatMessageStatusName = "COMPLETED"
    error_code: str | None = None
    # BR-18: on an ASSISTANT message, the viewer's own rating; null when they gave none.
    my_feedback: MyFeedback | None = None
    # T10: on a refusal, sections to ask about instead; null otherwise.
    suggestions: list[SuggestionRead] | None = None

    @classmethod
    def from_visible_row(
        cls,
        row: VisibleChatMessageRow,
        *,
        citations: tuple[object, ...] = (),
        my_feedback: tuple[FeedbackRating, str | None] | None = None,
        readable_titles: dict[UUID, str] | None = None,
    ) -> ChatMessageRead:
        return cls(
            id=row.id,
            role=row.role.value,
            content=row.content,
            response_time_ms=row.response_time_ms,
            citations=[CitationRead.from_citation(citation) for citation in citations]
            if row.role.value == "ASSISTANT"
            else [],
            created_at=row.created_at,
            grounding_status=row.grounding_status if row.role.value == "ASSISTANT" else None,
            segments=row.segments if row.role.value == "ASSISTANT" else None,
            status=row.status,
            error_code=row.error_code,
            my_feedback=MyFeedback(rating=my_feedback[0], reason=my_feedback[1])
            if my_feedback and row.role.value == "ASSISTANT"
            else None,
            suggestions=shown_suggestions(row.suggestions, readable_titles or {}),
        )

    @classmethod
    def from_message(
        cls,
        message: ChatMessage,
        *,
        citations: tuple[object, ...] = (),
        readable_titles: dict[UUID, str] | None = None,
    ) -> ChatMessageRead:
        return cls(
            id=message.id,
            role=message.role.value,
            content=message.content,
            response_time_ms=message.response_time_ms,
            citations=[CitationRead.from_citation(citation) for citation in citations]
            if message.role.value == "ASSISTANT"
            else [],
            created_at=message.created_at,
            grounding_status=message.grounding_status
            if message.role.value == "ASSISTANT"
            else None,
            segments=message.segments if message.role.value == "ASSISTANT" else None,
            # Before its first flush an ORM message has no status yet: it is a finished one.
            status=getattr(message, "status", None) or "COMPLETED",
            error_code=getattr(message, "error_code", None),
            suggestions=shown_suggestions(getattr(message, "suggestions", None), readable_titles),
        )


class ChatSessionDetail(BaseModel):
    id: UUID
    title: str | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageRead]
    message_pagination: PaginationMeta

    @classmethod
    def from_parts(
        cls,
        *,
        chat_session: ChatSession,
        messages: tuple[VisibleChatMessageRow, ...],
        message_pagination: PaginationMeta,
        citations_by_message_id: dict[UUID, tuple[object, ...]] | None = None,
        feedback_by_message_id: dict[UUID, tuple[FeedbackRating, str | None]] | None = None,
        readable_titles: dict[UUID, str] | None = None,
    ) -> ChatSessionDetail:
        return cls(
            id=chat_session.id,
            title=chat_session.title,
            is_archived=chat_session.is_archived,
            created_at=chat_session.created_at,
            updated_at=chat_session.updated_at,
            messages=[
                ChatMessageRead.from_visible_row(
                    message,
                    citations=(citations_by_message_id or {}).get(message.id, ()),
                    my_feedback=(feedback_by_message_id or {}).get(message.id),
                    readable_titles=readable_titles,
                )
                for message in messages
            ],
            message_pagination=message_pagination,
        )


class ChatAnswerResponse(BaseModel):
    session_id: UUID
    user_message: ChatMessageRead
    assistant_message: ChatMessageRead
    grounding_status: GroundingStatus
    retrieved_chunk_count: int = Field(ge=0)

    @classmethod
    def from_result(cls, result: ChatAnswerResult) -> ChatAnswerResponse:
        return cls(
            session_id=result.session_id,
            user_message=ChatMessageRead.from_message(result.user_message),
            assistant_message=ChatMessageRead.from_message(
                result.assistant_message,
                citations=result.assistant_citations,
            ),
            grounding_status=result.grounding_status,
            retrieved_chunk_count=result.retrieved_chunk_count,
        )


class ActiveChatMessage(BaseModel):
    """BR-17: an answer still PENDING or STREAMING, for the UI's badge and to resume it."""

    message_id: UUID
    session_id: UUID
    status: Literal["PENDING", "STREAMING"]
    created_at: datetime


class ChatMessageStatusRead(BaseModel):
    """BR-17: what POST /chat/messages/{id}/cancel returns."""

    message_id: UUID
    session_id: UUID
    status: ChatMessageStatusName
    error_code: str | None = None
