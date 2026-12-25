"""Documents stuck for good (Việc 1a): reproduced before any fix.

Two ways a document never reaches READY or FAILED on main:
- UPLOADED: the upload commits, the enqueue fails (Redis down) and is only logged.
- PROCESSING: the worker dies after its claim. The task comes back (acks_late,
  reject_on_worker_lost), finds PROCESSING and ends as ALREADY_PROCESSING, or, past the hard
  time limit, was acked and never comes back.
Either way a new upload of the same file is a 409; the only way out is to delete the document and
upload it again, and nothing tells the user so. A claim older
than Celery's hard time limit cannot belong to a live task (the prefork pool kills it there);
one younger may be a slow OCR and is left alone.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Coroutine
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.dependencies import get_document_processing_enqueue
from app.core.config import get_settings
from app.main import app
from app.models import Document, DocumentAccessScope, DocumentStatus, User, UserRole
from app.services.document_processing_pipeline import (
    DocumentProcessingOutcome,
    DocumentProcessingResult,
)
from app.services.document_processing_status_service import (
    DocumentProcessingClaimOutcome,
    DocumentProcessingStatusService,
)
from app.storage.factory import get_file_storage
from app.storage.local import LocalFileStorage
from app.workers import document_tasks

pytestmark = pytest.mark.integration
PDF_BYTES = b"%PDF-1.7\nstuck document"
NOTHING_RECOVERS = "nothing on main takes this document out of {}: it is stuck for good"


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


def beyond_time_limit() -> timedelta:
    return timedelta(seconds=get_settings().celery_task_time_limit_seconds + 600)


async def age(
    factory: async_sessionmaker[AsyncSession], document_id: object, by: timedelta
) -> None:
    async with factory() as session:
        await session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(updated_at=func.now() - by, created_at=func.now() - by)
        )
        await session.commit()


async def status_of(factory: async_sessionmaker[AsyncSession], document_id: object) -> str:
    async with factory() as session:
        return await session.scalar(select(Document.status).where(Document.id == document_id))


async def claimed_document(factory: async_sessionmaker[AsyncSession], uploader: User) -> uuid.UUID:
    """A document a worker claimed (PROCESSING), as the worker that then died left it."""
    async with factory() as session:
        document = Document(
            title="Stuck",
            original_filename="stuck.pdf",
            storage_key=f"documents/stuck/{uuid.uuid4()}.pdf",
            mime_type="application/pdf",
            file_size=len(PDF_BYTES),
            checksum_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            status=DocumentStatus.UPLOADED,
            access_scope=DocumentAccessScope.PRIVATE,
            uploaded_by=uploader.id,
        )
        session.add(document)
        await session.commit()
        claim = await DocumentProcessingStatusService(session).claim_document_for_processing(
            document.id
        )
        assert claim.outcome == DocumentProcessingClaimOutcome.CLAIMED
        return document.id


def fake_pipeline(
    factory: async_sessionmaker[AsyncSession], calls: list[uuid.UUID]
) -> Callable[..., Any]:
    async def execute(document_id: uuid.UUID) -> DocumentProcessingResult:
        calls.append(document_id)
        async with factory() as session:
            document = await session.get(Document, document_id)
            document.status = DocumentStatus.READY
            await session.commit()
        return DocumentProcessingResult(
            document_id=document_id,
            outcome=DocumentProcessingOutcome.READY,
            status=DocumentStatus.READY,
            page_count=1,
            chunk_count=1,
            total_tokens=3,
            embedding_dimensions=384,
        )

    return execute


def test_a_document_whose_enqueue_failed_is_left_uploaded_for_good(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
    tmp_path: Path,
) -> None:
    factory = async_session_factory_for_tests
    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(tmp_path)
    broker = {"up": False, "enqueued": []}

    def enqueue(document_id: uuid.UUID) -> bool:
        if not broker["up"]:
            raise ConnectionError("redis down")
        broker["enqueued"].append(document_id)
        return True

    app.dependency_overrides[get_document_processing_enqueue] = lambda: enqueue
    admin = make_user(role=UserRole.ADMIN)
    headers = make_auth_headers(admin)

    def upload() -> Any:
        return api_client.post(
            "/api/v1/documents/upload",
            headers=headers,
            data={"title": "Stuck upload", "access_scope": "PRIVATE"},
            files={"file": ("stuck.pdf", PDF_BYTES, "application/pdf")},
        )

    first = upload()
    assert first.status_code == 202, first.text
    document_id = uuid.UUID(first.json()["data"]["id"])
    run_async(age(factory, document_id, timedelta(hours=2)))
    broker["up"] = True

    status = api_client.get(f"/api/v1/documents/{document_id}/status", headers=headers)
    assert status.json()["data"]["status"] == DocumentStatus.UPLOADED.value
    assert upload().status_code == 409  # uploading again does not help
    assert broker["enqueued"] == []

    recover = getattr(document_tasks, "recover_stuck_documents", None)
    assert recover is not None, NOTHING_RECOVERS.format("UPLOADED")
    run_async(recover(enqueue=enqueue))
    assert broker["enqueued"] == [document_id]


@pytest.mark.parametrize(
    "redelivery",
    [
        # Only the pool's child died (OOM in OCR, say): reject_on_worker_lost requeues at once.
        pytest.param("at_once", id="child_killed"),
        # The whole worker died: Redis redelivers after its visibility timeout (1 h by default).
        pytest.param("late", id="worker_killed"),
        # Past the hard time limit Celery kills the child and acks: no redelivery at all.
        pytest.param("never", id="hard_time_limit"),
    ],
)
def test_a_document_whose_worker_died_is_left_processing_for_good(
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    monkeypatch: pytest.MonkeyPatch,
    redelivery: str,
) -> None:
    factory = async_session_factory_for_tests
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(
        document_tasks, "execute_document_processing", fake_pipeline(factory, calls)
    )
    document_id = run_async(claimed_document(factory, make_user(role=UserRole.ADMIN)))

    if redelivery == "at_once":
        run_async(document_tasks.process_document_async(document_id))
    run_async(age(factory, document_id, beyond_time_limit()))
    if redelivery == "late":
        run_async(document_tasks.process_document_async(document_id))

    recover = getattr(document_tasks, "recover_stuck_documents", None)
    if recover is None:  # main: the state the document stays in
        assert calls == []
        assert run_async(status_of(factory, document_id)) == DocumentStatus.PROCESSING
        pytest.fail(NOTHING_RECOVERS.format("PROCESSING"))
    enqueued: list[uuid.UUID] = []
    run_async(recover(enqueue=lambda document_id: enqueued.append(document_id) or True))
    for requeued in enqueued:
        run_async(document_tasks.process_document_async(requeued))
    assert calls == [document_id]
    assert run_async(status_of(factory, document_id)) == DocumentStatus.READY


def test_a_slow_document_within_the_time_limit_is_not_taken_over(
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Guard, green on main and after the fix: a claim younger than the hard time limit may be
    a slow OCR still running, so a second task must not process the document too."""
    factory = async_session_factory_for_tests
    document_id = run_async(claimed_document(factory, make_user(role=UserRole.ADMIN)))
    run_async(
        age(
            factory,
            document_id,
            timedelta(seconds=get_settings().celery_task_time_limit_seconds - 60),
        )
    )
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(
        document_tasks, "execute_document_processing", fake_pipeline(factory, calls)
    )

    result = run_async(document_tasks.process_document_async(document_id))
    recover = getattr(document_tasks, "recover_stuck_documents", None)
    enqueued: list[uuid.UUID] = []
    if recover is not None:
        run_async(recover(enqueue=lambda document_id: enqueued.append(document_id) or True))

    assert result["outcome"] == DocumentProcessingOutcome.ALREADY_PROCESSING.value
    assert enqueued == []
    assert calls == []
    assert run_async(status_of(factory, document_id)) == DocumentStatus.PROCESSING
