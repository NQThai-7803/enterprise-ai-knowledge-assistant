"""T23: send the documents whose stored chunks have no page offsets through the pipeline again.

python -m app.scripts.reprocess_documents            # list only
python -m app.scripts.reprocess_documents --apply    # queue them on the worker
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable, Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk, DocumentStatus

_STATUSES = (DocumentStatus.READY, DocumentStatus.FAILED)


async def documents_without_page_offsets(
    session: AsyncSession,
) -> Sequence[tuple[UUID, DocumentStatus]]:
    """Documents with a chunk over several pages whose offsets are unknown."""
    affected = select(DocumentChunk.document_id).where(
        DocumentChunk.page_offsets.is_(None), func.cardinality(DocumentChunk.page_numbers) > 1
    )
    rows = await session.execute(
        select(Document.id, Document.status)
        .where(
            Document.is_deleted.is_(False),
            Document.status.in_(_STATUSES),
            Document.id.in_(affected),
        )
        .order_by(Document.created_at)
    )
    return [(row.id, row.status) for row in rows]


async def requeue(
    session: AsyncSession,
    document_id: UUID,
    status: DocumentStatus,
    enqueue: Callable[[UUID], bool],
) -> bool:
    """Back to UPLOADED and onto the queue; the old status again when the broker refuses it."""
    await _set_status(session, document_id, DocumentStatus.UPLOADED)
    if enqueue(document_id):
        return True
    await _set_status(session, document_id, status)
    return False


async def _set_status(session: AsyncSession, document_id: UUID, status: DocumentStatus) -> None:
    await session.execute(update(Document).where(Document.id == document_id).values(status=status))
    await session.commit()


async def _run(*, apply: bool) -> int:
    from app.db.session import async_session_factory, dispose_database_engine
    from app.workers.document_tasks import try_enqueue_document_processing

    failed = 0
    async with async_session_factory() as session:
        documents = await documents_without_page_offsets(session)
        for document_id, status in documents:
            queued = apply and await requeue(
                session, document_id, status, try_enqueue_document_processing
            )
            failed += apply and not queued
            print(document_id, status.value, "queued" if queued else "not queued")
    await dispose_database_engine()
    print(f"{len(documents)} document(s)" + ("" if apply else "; nothing changed, use --apply"))
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="queue the documents")
    return asyncio.run(_run(apply=parser.parse_args().apply))


if __name__ == "__main__":
    raise SystemExit(main())
