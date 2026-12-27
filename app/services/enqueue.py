"""Queue a job without holding the API: Celery publishes synchronously, and Redis may be dead."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

import anyio

ENQUEUE_TIMEOUT_SECONDS = 3.0


async def enqueue_in_thread(enqueue: Callable[[UUID], bool], item_id: UUID) -> bool:
    """Raises ``TimeoutError`` after the limit. The publish may still succeed later: a job starts
    only from ``PENDING`` or ``UPLOADED``, so a late message is harmless."""
    with anyio.fail_after(ENQUEUE_TIMEOUT_SECONDS):
        return await anyio.to_thread.run_sync(enqueue, item_id, abandon_on_cancel=True)
