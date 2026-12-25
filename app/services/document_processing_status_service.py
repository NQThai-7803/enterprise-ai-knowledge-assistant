from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy import BigInteger, func, literal, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentStatus

logger = logging.getLogger(__name__)

MAX_PROCESSING_ERROR_LENGTH = 1000
DOCUMENT_PROCESSING_INTERRUPTED = "DOCUMENT_PROCESSING_INTERRUPTED"
DOCUMENT_PROCESSING_INTERRUPTED_MESSAGE = (
    "Processing stopped unexpectedly several times. Delete the document and upload it again; "
    "split a large scan into smaller files first."
)


class DocumentProcessingClaimOutcome(StrEnum):
    CLAIMED = "CLAIMED"
    NOT_FOUND = "NOT_FOUND"
    DELETED = "DELETED"
    ALREADY_PROCESSING = "ALREADY_PROCESSING"
    ALREADY_READY = "ALREADY_READY"
    ARCHIVED = "ARCHIVED"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"


@dataclass(frozen=True)
class DocumentProcessingClaimResult:
    outcome: DocumentProcessingClaimOutcome
    document_id: UUID | None = None
    status: DocumentStatus | None = None


@asynccontextmanager
async def advisory_lock(session: AsyncSession, key: int) -> AsyncIterator[bool]:
    """Whether this session got the lock. PostgreSQL frees it when the holder's connection dies.

    The session keeps one connection for as long as the lock is held, in autocommit so that no
    transaction stays open; use another session for the work.
    """
    connection = await session.connection(execution_options={"isolation_level": "AUTOCOMMIT"})
    lock_key = literal(key, BigInteger)
    locked = bool(await connection.scalar(select(func.pg_try_advisory_lock(lock_key))))
    try:
        yield locked
    finally:
        if locked:
            try:
                await connection.execute(select(func.pg_advisory_unlock(lock_key)))
            except SQLAlchemyError as exc:  # the connection died, and the lock with it
                logger.warning(
                    "Advisory lock connection was lost.",
                    extra={"error_type": exc.__class__.__name__},
                )


def document_lock_key(document_id: UUID) -> int:
    return int.from_bytes(document_id.bytes[:8], "big", signed=True)


class DocumentProcessingStatusService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def processing_lock(self, document_id: UUID) -> AbstractAsyncContextManager[bool]:
        """Held by a worker from before its claim to its last write."""
        return advisory_lock(self.session, document_lock_key(document_id))

    async def claim_document_for_processing(
        self,
        document_id: UUID,
    ) -> DocumentProcessingClaimResult:
        statement = (
            update(Document)
            .where(
                Document.id == document_id,
                Document.is_deleted.is_(False),
                Document.status == DocumentStatus.UPLOADED,
            )
            .values(
                status=DocumentStatus.PROCESSING,
                error_message=None,
                error_code=None,
                updated_at=func.now(),
            )
            .returning(Document.id)
        )
        result = await self.session.execute(statement)
        claimed_id = result.scalar_one_or_none()
        if claimed_id is not None:
            await self.session.commit()
            return DocumentProcessingClaimResult(
                outcome=DocumentProcessingClaimOutcome.CLAIMED,
                document_id=claimed_id,
                status=DocumentStatus.PROCESSING,
            )

        await self.session.rollback()
        document_state = await self.session.execute(
            select(Document.status, Document.is_deleted).where(Document.id == document_id)
        )
        row = document_state.one_or_none()
        await self.session.rollback()
        if row is None:
            return DocumentProcessingClaimResult(DocumentProcessingClaimOutcome.NOT_FOUND)

        status, is_deleted = row
        if is_deleted:
            return DocumentProcessingClaimResult(
                DocumentProcessingClaimOutcome.DELETED,
                document_id=document_id,
                status=status,
            )
        if status == DocumentStatus.PROCESSING:
            outcome = DocumentProcessingClaimOutcome.ALREADY_PROCESSING
        elif status == DocumentStatus.READY:
            outcome = DocumentProcessingClaimOutcome.ALREADY_READY
        elif status == DocumentStatus.ARCHIVED:
            outcome = DocumentProcessingClaimOutcome.ARCHIVED
        else:
            outcome = DocumentProcessingClaimOutcome.NOT_ELIGIBLE
        return DocumentProcessingClaimResult(
            outcome=outcome,
            document_id=document_id,
            status=status,
        )

    async def mark_document_failed(
        self,
        document_id: UUID,
        error_message: str,
        error_code: str | None = None,
    ) -> bool:
        statement = (
            update(Document)
            .where(
                Document.id == document_id,
                Document.is_deleted.is_(False),
                Document.status.in_(
                    (
                        DocumentStatus.UPLOADED,
                        DocumentStatus.PROCESSING,
                        DocumentStatus.FAILED,
                    )
                ),
            )
            .values(
                status=DocumentStatus.FAILED,
                error_message=sanitize_processing_error(error_message),
                error_code=error_code[:64] if error_code else None,
                updated_at=func.now(),
            )
            .returning(Document.id)
        )
        result = await self.session.execute(statement)
        changed = result.scalar_one_or_none() is not None
        await self.session.commit()
        return changed

    async def reset_document_for_retry(self, document_id: UUID) -> bool:
        statement = (
            update(Document)
            .where(
                Document.id == document_id,
                Document.is_deleted.is_(False),
                Document.status == DocumentStatus.PROCESSING,
            )
            .values(
                status=DocumentStatus.UPLOADED,
                error_message=None,
                error_code=None,
                updated_at=func.now(),
            )
            .returning(Document.id)
        )
        result = await self.session.execute(statement)
        changed = result.scalar_one_or_none() is not None
        await self.session.commit()
        return changed

    async def list_overdue_processing(self, after_seconds: int) -> list[UUID]:
        rows = await self.session.scalars(
            select(Document.id)
            .where(
                Document.is_deleted.is_(False),
                Document.status == DocumentStatus.PROCESSING,
                Document.updated_at < func.now() - timedelta(seconds=after_seconds),
            )
            .order_by(Document.updated_at)
        )
        overdue = list(rows)
        await self.session.commit()
        return overdue

    async def take_over_overdue(
        self, document_id: UUID, after_seconds: int, *, give_up: bool
    ) -> bool:
        """Take an overdue document from its dead worker, in one statement so that one caller wins.

        A worker that is alive after all (the machine slept, say) still holds the processing lock,
        and keeps the document.
        """
        result = await self.session.execute(
            update(Document)
            .where(
                Document.id == document_id,
                Document.is_deleted.is_(False),
                Document.status == DocumentStatus.PROCESSING,
                Document.updated_at < func.now() - timedelta(seconds=after_seconds),
                func.pg_try_advisory_xact_lock(literal(document_lock_key(document_id), BigInteger)),
            )
            .values(
                status=DocumentStatus.FAILED if give_up else DocumentStatus.UPLOADED,
                error_message=DOCUMENT_PROCESSING_INTERRUPTED_MESSAGE if give_up else None,
                error_code=DOCUMENT_PROCESSING_INTERRUPTED if give_up else None,
                updated_at=func.now(),
            )
            .returning(Document.id)
        )
        taken = result.scalar_one_or_none() is not None
        await self.session.commit()
        return taken

    async def renew_overdue_uploads(self, after_seconds: int) -> list[UUID]:
        """The overdue UPLOADED documents, each given to one caller and not overdue any more."""
        result = await self.session.scalars(
            update(Document)
            .where(
                Document.is_deleted.is_(False),
                Document.status == DocumentStatus.UPLOADED,
                Document.updated_at < func.now() - timedelta(seconds=after_seconds),
            )
            .values(updated_at=func.now())
            .returning(Document.id)
        )
        renewed = list(result)
        await self.session.commit()
        return renewed


def sanitize_processing_error(error_message: str) -> str:
    sanitized = " ".join(error_message.replace("\x00", " ").split())
    if not sanitized:
        sanitized = "Document processing failed."
    return sanitized[:MAX_PROCESSING_ERROR_LENGTH]
