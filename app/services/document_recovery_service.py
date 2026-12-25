"""Documents whose processing stopped without reaching READY or FAILED.

- ``PROCESSING``: the worker died. The document goes back to the queue, and to ``FAILED`` the third
  time it happens: it is probably what kills the worker.
- ``UPLOADED``: the enqueue failed. It is queued again, but only while the queue is empty: with
  messages waiting, one of them may well be this document's.

See DOCUMENT_PROCESSING.md, "Stuck documents".
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.services.document_processing_status_service import (
    DocumentProcessingStatusService,
    advisory_lock,
)

logger = logging.getLogger(__name__)

MAX_INTERRUPTIONS = 3
INTERRUPTIONS_TTL_SECONDS = 24 * 3600
SWEEP_LOCK_KEY = 0  # no document has it: a version 4 UUID never starts with 64 zero bits


async def recover_stuck_documents(
    *,
    settings: Settings,
    session_provider: Callable[[], AbstractAsyncContextManager[AsyncSession]],
    enqueue: Callable[[UUID], bool],
) -> dict[str, int]:
    """One sweep. Raises when the database or Redis does not answer, having taken nothing over."""
    counts = {"interrupted": 0, "given_up": 0, "never_queued": 0}
    after = settings.document_stuck_after_seconds
    async with (
        session_provider() as lock_session,
        advisory_lock(lock_session, SWEEP_LOCK_KEY) as alone,
        _redis(settings.celery_broker_url, settings) as broker,
        _redis(settings.redis_url, settings) as counters,
        session_provider() as session,
    ):
        if not alone:
            return counts
        waiting = await broker.llen(settings.celery_document_queue)
        service = DocumentProcessingStatusService(session)
        for document_id in await service.list_overdue_processing(after):
            key = _interruptions_key(document_id)
            give_up = int(await counters.get(key) or 0) + 1 >= MAX_INTERRUPTIONS
            if not await service.take_over_overdue(document_id, after, give_up=give_up):
                continue
            if give_up:
                counts["given_up"] += 1
                await counters.delete(key)
                continue
            async with counters.pipeline(transaction=True) as pipe:
                await pipe.incr(key).expire(key, INTERRUPTIONS_TTL_SECONDS).execute()
            counts["interrupted"] += enqueue(document_id)
        if waiting == 0:
            for document_id in await service.renew_overdue_uploads(after):
                counts["never_queued"] += enqueue(document_id)
    return counts


async def forget_interruptions(document_id: UUID, *, settings: Settings) -> None:
    """The document reached an end state, so a later reprocessing counts from zero."""
    try:
        async with _redis(settings.redis_url, settings) as counters:
            await counters.delete(_interruptions_key(document_id))
    except Exception as exc:  # noqa: BLE001 - the document is done; the key expires by itself.
        logger.warning(
            "Could not clear the interruption count.",
            extra={"document_id": str(document_id), "error_type": exc.__class__.__name__},
        )


def _interruptions_key(document_id: UUID) -> str:
    return f"document:interruptions:{document_id}"


def _redis(url: str, settings: Settings) -> Redis:
    return Redis.from_url(
        url,
        socket_connect_timeout=settings.redis_connect_timeout_seconds,
        socket_timeout=settings.redis_socket_timeout_seconds,
    )
