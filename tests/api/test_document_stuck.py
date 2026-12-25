"""Documents whose processing stopped without READY or FAILED, and the sweep that recovers them.

- UPLOADED: the upload commits, the enqueue fails (Redis down) and is only logged.
- PROCESSING: the worker dies after its claim. Its task comes back too early or too late, or, past
  the hard time limit, never.
Real PostgreSQL and Redis; each test has a document queue of its own.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Coroutine, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import asyncpg
import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import column, func, select, table, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.dependencies import get_document_processing_enqueue
from app.core.config import Settings, get_settings
from app.main import app
from app.models import Document, DocumentAccessScope, DocumentStatus, User, UserRole
from app.services.document_processing_pipeline import (
    DocumentProcessingOutcome,
    DocumentProcessingResult,
    PermanentDocumentProcessingError,
)
from app.services.document_processing_status_service import (
    DOCUMENT_PROCESSING_INTERRUPTED,
    DocumentProcessingClaimOutcome,
    DocumentProcessingStatusService,
    document_lock_key,
)
from app.services.document_recovery_service import recover_stuck_documents
from app.storage.factory import get_file_storage
from app.storage.local import LocalFileStorage
from app.workers import document_tasks

pytestmark = pytest.mark.integration
PDF_BYTES = b"%PDF-1.7\nstuck document"
DEAD_REDIS = "redis://127.0.0.1:1/0"
Factory = async_sessionmaker[AsyncSession]


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


class Stack:
    """The sweep with its queue, and the worker with a pipeline that ends as told."""

    def __init__(self, factory: Factory, settings: Settings) -> None:
        self.factory = factory
        self.settings = settings
        self.broker = redis.Redis.from_url(settings.celery_broker_url, socket_connect_timeout=2)
        self.counters = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2)
        self.enqueued: list[uuid.UUID] = []
        self.processed: list[uuid.UUID] = []
        self.pipeline_error: Exception | None = None

    def enqueue(self, document_id: uuid.UUID) -> bool:
        self.enqueued.append(document_id)
        self.broker.lpush(self.settings.celery_document_queue, str(document_id))
        return True

    def sweep(self, **changes: Any) -> dict[str, int]:
        return run_async(self.sweep_async(**changes))

    async def sweep_async(self, **changes: Any) -> dict[str, int]:
        return await recover_stuck_documents(
            settings=self.settings.model_copy(update=changes),
            session_provider=self.factory,
            enqueue=self.enqueue,
        )

    async def take_over(self, document_id: uuid.UUID) -> bool:
        async with self.factory() as session:
            return await DocumentProcessingStatusService(session).take_over_overdue(
                document_id, self.settings.document_stuck_after_seconds, give_up=False
            )

    def work(self) -> list[str]:
        """Run what is queued, as the worker would."""
        outcomes = []
        while message := self.broker.rpop(self.settings.celery_document_queue):
            outcomes.append(self.deliver(uuid.UUID(message.decode())))
        return outcomes

    def deliver(self, document_id: uuid.UUID) -> str:
        return run_async(document_tasks.process_document_async(document_id))["outcome"]

    async def pipeline(self, document_id: uuid.UUID) -> DocumentProcessingResult:
        self.processed.append(document_id)
        if self.pipeline_error is not None:
            raise self.pipeline_error
        async with self.factory() as session:
            document = await session.get(Document, document_id)
            document.status = DocumentStatus.READY
            await session.commit()
        return DocumentProcessingResult(
            document_id=document_id,
            outcome=DocumentProcessingOutcome.READY,
            status=DocumentStatus.READY,
        )

    def document(self, uploader: User, status: DocumentStatus, **values: Any) -> uuid.UUID:
        async def create() -> uuid.UUID:
            async with self.factory() as session:
                document = Document(
                    title="Stuck",
                    original_filename="stuck.pdf",
                    storage_key=f"documents/stuck/{uuid.uuid4()}.pdf",
                    mime_type="application/pdf",
                    file_size=len(PDF_BYTES),
                    checksum_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
                    status=status,
                    access_scope=DocumentAccessScope.PRIVATE,
                    uploaded_by=uploader.id,
                    **values,
                )
                session.add(document)
                await session.commit()
                return document.id

        return run_async(create())

    def claim(self, document_id: uuid.UUID) -> None:
        """What a worker that dies right after its claim leaves behind."""

        async def claim() -> DocumentProcessingClaimOutcome:
            async with self.factory() as session:
                service = DocumentProcessingStatusService(session)
                return (await service.claim_document_for_processing(document_id)).outcome

        assert run_async(claim()) == DocumentProcessingClaimOutcome.CLAIMED

    def age(self, document_id: uuid.UUID, seconds: int | None = None) -> None:
        by = timedelta(seconds=seconds or self.settings.document_stuck_after_seconds + 60)

        async def age() -> None:
            async with self.factory() as session:
                await session.execute(
                    update(Document)
                    .where(Document.id == document_id)
                    .values(updated_at=func.now() - by)
                )
                await session.commit()

        run_async(age())

    def read(self, document_id: uuid.UUID) -> Document:
        async def read() -> Document:
            async with self.factory() as session:
                return await session.scalar(select(Document).where(Document.id == document_id))

        return run_async(read())

    def interruptions(self, document_id: uuid.UUID) -> bytes | None:
        return self.counters.get(f"document:interruptions:{document_id}")


@pytest.fixture
def stack(
    async_session_factory_for_tests: Factory, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Stack]:
    settings = get_settings().model_copy(
        update={"celery_document_queue": f"test-documents-{uuid.uuid4()}"}
    )
    stack = Stack(async_session_factory_for_tests, settings)
    try:
        stack.broker.ping()
    except redis.RedisError as exc:
        pytest.skip(f"Redis is not available: {exc}")
    monkeypatch.setattr(document_tasks, "worker_session", async_session_factory_for_tests)
    monkeypatch.setattr(document_tasks, "execute_document_processing", stack.pipeline)
    yield stack
    stack.broker.delete(settings.celery_document_queue)


@pytest.fixture
def admin(make_user: Callable[..., User]) -> User:
    return make_user(role=UserRole.ADMIN)


@pytest.fixture
def upload(
    api_client: TestClient,
    admin: User,
    make_auth_headers: Callable[[User], dict[str, str]],
    tmp_path: Path,
) -> Callable[[], Any]:
    app.dependency_overrides[get_file_storage] = lambda: LocalFileStorage(tmp_path)
    return lambda: api_client.post(
        "/api/v1/documents/upload",
        headers=make_auth_headers(admin),
        data={"title": "Stuck upload", "access_scope": "PRIVATE"},
        files={"file": ("stuck.pdf", PDF_BYTES, "application/pdf")},
    )


def test_an_upload_whose_enqueue_failed_is_queued_by_a_later_sweep(
    stack: Stack, upload: Callable[[], Any]
) -> None:
    def broker_is_down(document_id: uuid.UUID) -> bool:
        raise ConnectionError("redis down")

    app.dependency_overrides[get_document_processing_enqueue] = lambda: broker_is_down
    response = upload()
    assert response.status_code == 202, response.text
    document_id = uuid.UUID(response.json()["data"]["id"])
    assert upload().status_code == 409

    stack.sweep()
    assert stack.enqueued == []  # too young: its message may be on the way

    stack.age(document_id)
    with pytest.raises(redis.RedisError):
        stack.sweep(celery_broker_url=DEAD_REDIS)  # Redis is still down
    assert stack.sweep()["never_queued"] == 1  # and back, with no restart
    assert stack.enqueued == [document_id]
    assert stack.work() == ["READY"]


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
def test_a_document_whose_worker_died_is_processed_again(
    stack: Stack, admin: User, redelivery: str
) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    if redelivery == "at_once":
        assert stack.deliver(document_id) == "ALREADY_PROCESSING"
    stack.age(document_id)

    assert stack.sweep()["interrupted"] == 1
    assert stack.interruptions(document_id) == b"1"
    assert stack.work() == ["READY"]
    if redelivery == "late":
        assert stack.deliver(document_id) == "ALREADY_READY"

    assert stack.processed == [document_id]
    assert stack.read(document_id).status == DocumentStatus.READY
    assert stack.interruptions(document_id) is None  # a later reprocessing counts from zero


def test_a_slow_document_within_the_time_limit_is_left_alone(stack: Stack, admin: User) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    stack.age(document_id, seconds=stack.settings.celery_task_time_limit_seconds + 60)

    stack.sweep()

    assert stack.deliver(document_id) == "ALREADY_PROCESSING"
    assert (stack.enqueued, stack.processed) == ([], [])
    # The takeover checks the age itself: a claim may be newer than the sweep's list.
    assert run_async(stack.take_over(document_id)) is False


def test_a_live_worker_keeps_an_overdue_document_until_its_connection_dies(
    stack: Stack, admin: User
) -> None:
    """The machine slept: long overdue by the clock, but the worker is alive and holds the lock."""
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    stack.age(document_id)

    async def scenario() -> None:
        url = stack.settings.database_url.replace("+asyncpg", "")
        worker = await asyncpg.connect(url)
        await worker.execute("SELECT pg_advisory_lock($1)", document_lock_key(document_id))
        await stack.sweep_async()
        assert stack.enqueued == []
        redelivered = await document_tasks.process_document_async(document_id)
        assert redelivered["outcome"] == "ALREADY_PROCESSING"

        worker.terminate()  # the socket closes with no goodbye, as when the process is killed
        for _ in range(100):
            await stack.sweep_async()
            if stack.enqueued:
                break
            await asyncio.sleep(0.05)

    run_async(scenario())
    assert stack.enqueued == [document_id]
    assert stack.interruptions(document_id) == b"1"


def test_the_worker_holds_the_lock_while_it_processes(
    stack: Stack, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    second_delivery: list[str] = []

    async def slow_pipeline(document_id: uuid.UUID) -> DocumentProcessingResult:
        async with stack.factory() as session:
            await session.execute(
                update(Document)
                .where(Document.id == document_id)
                .values(updated_at=func.now() - timedelta(days=1))
            )
            await session.commit()
        await stack.sweep_async()
        redelivered = await document_tasks.process_document_async(document_id)
        second_delivery.append(redelivered["outcome"])
        return await stack.pipeline(document_id)

    monkeypatch.setattr(document_tasks, "execute_document_processing", slow_pipeline)

    assert stack.deliver(document_id) == "READY"
    assert second_delivery == ["ALREADY_PROCESSING"]
    assert (stack.enqueued, stack.processed) == ([], [document_id])


def test_losing_the_lock_connection_does_not_lose_the_result(
    stack: Stack, admin: User, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)

    async def pipeline(document_id: uuid.UUID) -> DocumentProcessingResult:
        async with stack.factory() as session:
            killed = await session.scalars(
                select(func.pg_terminate_backend(column("pid")))
                .select_from(table("pg_locks"))
                .where(
                    column("locktype") == "advisory",
                    column("database")
                    == text("(SELECT oid FROM pg_database WHERE datname = current_database())"),
                )
            )
            assert list(killed) == [True]
        return await stack.pipeline(document_id)

    monkeypatch.setattr(document_tasks, "execute_document_processing", pipeline)

    assert stack.deliver(document_id) == "READY"
    assert "Advisory lock connection was lost." in caplog.text


def test_of_two_takeovers_at_once_one_wins(stack: Stack, admin: User) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    stack.age(document_id)

    async def scenario() -> list[bool]:
        return await asyncio.gather(*(stack.take_over(document_id) for _ in range(5)))

    assert sorted(run_async(scenario())) == [False] * 4 + [True]


@pytest.mark.parametrize("status", [DocumentStatus.UPLOADED, DocumentStatus.PROCESSING])
def test_sweeps_at_once_queue_a_document_once(
    stack: Stack, admin: User, status: DocumentStatus
) -> None:
    document_id = stack.document(admin, status)
    stack.age(document_id)

    async def scenario() -> None:
        await asyncio.gather(*(stack.sweep_async() for _ in range(5)))

    run_async(scenario())
    assert stack.enqueued == [document_id]


def test_sweeps_add_no_second_message_while_the_queue_is_long(stack: Stack, admin: User) -> None:
    waiting = [stack.document(admin, DocumentStatus.UPLOADED) for _ in range(3)]
    for document_id in waiting:
        stack.enqueue(document_id)
    for _ in range(4):
        for document_id in waiting:
            stack.age(document_id)
        assert stack.sweep()["never_queued"] == 0
    assert stack.enqueued == waiting
    assert stack.work() == ["READY"] * 3

    lost = stack.document(admin, DocumentStatus.UPLOADED)
    stack.age(lost)
    stack.sweep()
    stack.sweep()
    assert stack.enqueued == [*waiting, lost]  # recovered once the queue is empty, and once only


def test_a_late_message_does_not_run_a_failed_document_again(stack: Stack, admin: User) -> None:
    document_id = stack.document(
        admin, DocumentStatus.FAILED, error_message="Damaged.", error_code="INVALID_PDF"
    )
    stack.age(document_id)

    assert stack.deliver(document_id) == "NOT_ELIGIBLE"
    stack.sweep()

    document = stack.read(document_id)
    assert (document.status, document.error_code) == (DocumentStatus.FAILED, "INVALID_PDF")
    assert (stack.enqueued, stack.processed) == ([], [])


def test_a_document_deleted_while_it_waits_is_not_processed(stack: Stack, admin: User) -> None:
    for status in (DocumentStatus.UPLOADED, DocumentStatus.PROCESSING):
        stack.age(stack.document(admin, status, is_deleted=True))
    stack.sweep()
    assert stack.enqueued == []

    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.age(document_id)
    stack.sweep()

    async def delete() -> None:
        async with stack.factory() as session:
            (await session.get(Document, document_id)).is_deleted = True
            await session.commit()

    run_async(delete())
    assert stack.work() == ["DELETED"]
    assert stack.processed == []


def test_the_third_interruption_fails_the_document_and_tells_the_way_out(
    stack: Stack,
    upload: Callable[[], Any],
    admin: User,
    api_client: TestClient,
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    document_id = uuid.UUID(upload().json()["data"]["id"])
    for _ in range(3):
        stack.broker.delete(stack.settings.celery_document_queue)
        stack.claim(document_id)
        stack.age(document_id)
        stack.sweep()

    assert stack.enqueued == [document_id] * 2
    headers = make_auth_headers(admin)
    url = f"/api/v1/documents/{document_id}"
    shown = api_client.get(f"{url}/status", headers=headers).json()["data"]
    assert (shown["status"], shown["error_code"]) == ("FAILED", DOCUMENT_PROCESSING_INTERRUPTED)
    assert "Delete the document and upload it again" in shown["error_message"]
    assert stack.interruptions(document_id) is None

    stack.age(document_id)
    stack.broker.delete(stack.settings.celery_document_queue)
    stack.sweep()
    assert stack.enqueued == [document_id] * 2

    assert api_client.delete(url, headers=headers).status_code == 204
    assert upload().status_code == 202


def test_a_failure_clears_the_count(stack: Stack, admin: User) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    stack.age(document_id)
    stack.sweep()
    assert stack.interruptions(document_id) == b"1"

    stack.pipeline_error = PermanentDocumentProcessingError(code="INVALID_PDF", safe_message="Bad.")
    assert stack.work() == ["FAILED"]
    assert stack.interruptions(document_id) is None


@pytest.mark.parametrize("unreadable", ["celery_broker_url", "redis_url"])
def test_a_sweep_that_cannot_read_redis_takes_nothing_over(
    stack: Stack, admin: User, unreadable: str
) -> None:
    document_id = stack.document(admin, DocumentStatus.UPLOADED)
    stack.claim(document_id)
    stack.age(document_id)

    with pytest.raises(redis.RedisError):
        stack.sweep(**{unreadable: DEAD_REDIS})

    assert stack.read(document_id).status == DocumentStatus.PROCESSING
    assert stack.enqueued == []
    assert stack.sweep()["interrupted"] == 1  # the next one does
