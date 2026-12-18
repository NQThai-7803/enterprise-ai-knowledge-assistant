from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import build_accessible_document_filter
from app.models import Document, DocumentChunk, DocumentStatus, User
from app.retrieval.authority import answer_document_filter


@dataclass(frozen=True, slots=True)
class PermittedCitationSourceRow:
    chunk_id: UUID
    document_id: UUID
    document_title: str
    # T23: the chunk's (page, text) parts in order; empty when the chunk has no page offsets.
    page_texts: tuple[tuple[int, str], ...] = field(default=(), repr=False)


async def get_permitted_ready_chunks_by_ids(
    session: AsyncSession,
    *,
    chunk_ids: Sequence[UUID],
    current_user: User,
) -> tuple[PermittedCitationSourceRow, ...]:
    unique_chunk_ids = tuple(dict.fromkeys(chunk_ids))
    if not unique_chunk_ids:
        return ()
    statement = (
        select(
            DocumentChunk.id.label("chunk_id"),
            DocumentChunk.document_id.label("document_id"),
            Document.title.label("document_title"),
            DocumentChunk.text,
            DocumentChunk.page_numbers,
            DocumentChunk.page_offsets,
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.id.in_(unique_chunk_ids),
            Document.status == DocumentStatus.READY,
            build_accessible_document_filter(current_user),
            answer_document_filter(),
        )
    )
    rows = (await session.execute(statement)).all()
    return tuple(
        PermittedCitationSourceRow(
            chunk_id=row.chunk_id,
            document_id=row.document_id,
            document_title=row.document_title,
            page_texts=_page_texts(row.text, row.page_numbers, row.page_offsets),
        )
        for row in rows
    )


def _page_texts(
    text: str, page_numbers: Sequence[int], page_offsets: Sequence[int] | None
) -> tuple[tuple[int, str], ...]:
    if page_offsets is None:
        return ()
    return tuple(
        (page, text[start:end])
        for page, start, end in zip(
            page_numbers, page_offsets, (*page_offsets[1:], len(text)), strict=True
        )
    )
