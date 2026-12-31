from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import Row, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import build_accessible_document_filter
from app.models import Document, DocumentChunk, DocumentStatus, User
from app.retrieval.authority import (
    answer_document_filter,
    current_authority_order_expression,
    within_documents,
)


@dataclass(frozen=True, slots=True)
class RetrievalRow:
    chunk_id: UUID
    document_id: UUID
    document_title: str
    chunk_index: int
    text: str = field(repr=False)
    page_numbers: tuple[int, ...]
    start_page: int
    end_page: int
    token_count: int
    relevance_score: float
    group_id: UUID | None = None  # DEC-034: the parent TEXT chunk of a row, else the chunk


class SemanticRetrievalRepository:
    def __init__(self, *, exact_permitted_knn: bool = True) -> None:
        self.exact_permitted_knn = exact_permitted_knn

    async def search_permitted_chunks(
        self,
        session: AsyncSession,
        *,
        query_vector: Sequence[float],
        current_user: User,
        top_k: int,
        min_relevance_score: float,
        document_ids: frozenset[UUID] | None = None,
        excluded_document_ids: frozenset[UUID] = frozenset(),
    ) -> tuple[RetrievalRow, ...]:
        return await search_permitted_chunks(
            session,
            query_vector=query_vector,
            current_user=current_user,
            top_k=top_k,
            min_relevance_score=min_relevance_score,
            exact_permitted_knn=self.exact_permitted_knn,
            document_ids=document_ids,
            excluded_document_ids=excluded_document_ids,
        )


async def search_permitted_chunks(
    session: AsyncSession,
    *,
    query_vector: Sequence[float],
    current_user: User,
    top_k: int,
    min_relevance_score: float,
    exact_permitted_knn: bool = True,
    document_ids: frozenset[UUID] | None = None,
    excluded_document_ids: frozenset[UUID] = frozenset(),
) -> tuple[RetrievalRow, ...]:
    vector = list(query_vector)
    cosine_distance = DocumentChunk.embedding.cosine_distance(vector)
    relevance_score = (1.0 - cosine_distance).label("relevance_score")
    max_cosine_distance = 1.0 - min_relevance_score

    # HNSW takes its candidates before the filters: it could miss the few chunks asked for, and an
    # excluded one would keep its place.
    if exact_permitted_knn or document_ids is not None or excluded_document_ids:
        rows = await session.execute(
            _exact_permitted_knn_statement(
                vector=vector,
                current_user=current_user,
                top_k=top_k,
                max_cosine_distance=max_cosine_distance,
                document_ids=document_ids,
                excluded_document_ids=excluded_document_ids,
            )
        )
        return _retrieval_rows(rows.all())

    statement = (
        select(
            DocumentChunk.id.label("chunk_id"),
            DocumentChunk.document_id.label("document_id"),
            Document.title.label("document_title"),
            DocumentChunk.chunk_index.label("chunk_index"),
            DocumentChunk.text.label("text"),
            DocumentChunk.page_numbers.label("page_numbers"),
            DocumentChunk.start_page.label("start_page"),
            DocumentChunk.end_page.label("end_page"),
            DocumentChunk.token_count.label("token_count"),
            relevance_score,
            func.coalesce(DocumentChunk.parent_chunk_id, DocumentChunk.id).label("group_id"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            Document.status == DocumentStatus.READY,
            build_accessible_document_filter(current_user),
            answer_document_filter(),
            within_documents(document_ids),
            cosine_distance <= max_cosine_distance,
        )
        .order_by(
            cosine_distance.asc(),
            current_authority_order_expression().desc(),
            Document.id.asc(),
            DocumentChunk.chunk_index.asc(),
            DocumentChunk.id.asc(),
        )
        .limit(top_k)
    )
    rows = await session.execute(statement)
    return _retrieval_rows(rows.all())


def _exact_permitted_knn_statement(
    *,
    vector: list[float],
    current_user: User,
    top_k: int,
    max_cosine_distance: float,
    document_ids: frozenset[UUID] | None = None,
    excluded_document_ids: frozenset[UUID] = frozenset(),
) -> Select:
    """Exact nearest neighbours over the chunks the user may read.

    The permission and status filters run inside a subquery that has no ORDER BY. Its
    ``OFFSET 0`` stops PostgreSQL from flattening it, so the outer ORDER BY on the distance
    cannot become an HNSW index-ordered scan. HNSW returns only ``hnsw.ef_search`` candidates
    before the permission join, and nearer unauthorized or dead index entries can hide every
    permitted chunk. The result columns, threshold and tie-break order match the default
    statement. See docs/design/hnsw-permission-recall.md.
    """

    permitted = (
        select(
            DocumentChunk.id.label("chunk_id"),
            DocumentChunk.document_id.label("document_id"),
            Document.title.label("document_title"),
            DocumentChunk.chunk_index.label("chunk_index"),
            DocumentChunk.text.label("text"),
            DocumentChunk.page_numbers.label("page_numbers"),
            DocumentChunk.start_page.label("start_page"),
            DocumentChunk.end_page.label("end_page"),
            DocumentChunk.token_count.label("token_count"),
            DocumentChunk.embedding.cosine_distance(vector).label("cosine_distance"),
            func.coalesce(DocumentChunk.parent_chunk_id, DocumentChunk.id).label("group_id"),
            current_authority_order_expression().label("authority_rank"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            Document.status == DocumentStatus.READY,
            build_accessible_document_filter(current_user),
            answer_document_filter(),
            within_documents(document_ids, excluded_document_ids),
        )
        .offset(0)
        .subquery("permitted_chunks")
    )
    return (
        select(
            permitted.c.chunk_id,
            permitted.c.document_id,
            permitted.c.document_title,
            permitted.c.chunk_index,
            permitted.c.text,
            permitted.c.page_numbers,
            permitted.c.start_page,
            permitted.c.end_page,
            permitted.c.token_count,
            (1.0 - permitted.c.cosine_distance).label("relevance_score"),
            permitted.c.group_id,
        )
        .where(permitted.c.cosine_distance <= max_cosine_distance)
        .order_by(
            permitted.c.cosine_distance.asc(),
            permitted.c.authority_rank.desc(),
            permitted.c.document_id.asc(),
            permitted.c.chunk_index.asc(),
            permitted.c.chunk_id.asc(),
        )
        .limit(top_k)
    )


def _retrieval_rows(rows: Sequence[Row]) -> tuple[RetrievalRow, ...]:
    return tuple(
        RetrievalRow(
            chunk_id=row.chunk_id,
            document_id=row.document_id,
            document_title=row.document_title,
            chunk_index=row.chunk_index,
            text=row.text,
            page_numbers=tuple(row.page_numbers),
            start_page=row.start_page,
            end_page=row.end_page,
            token_count=row.token_count,
            relevance_score=float(row.relevance_score),
            group_id=row.group_id,
        )
        for row in rows
    )
