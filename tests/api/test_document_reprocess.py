"""POST /documents/{document_id}/reprocess: a FAILED Document goes back to the queue, once."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.dependencies import get_document_processing_enqueue
from app.core import rate_limit
from app.core.config import Settings
from app.core.exceptions import DocumentAlreadyProcessingError
from app.main import app
from app.models import (
    Document,
    DocumentAccessScope,
    DocumentPermission,
    DocumentPermissionLevel,
    DocumentStatus,
    User,
    UserRole,
)
from app.services.document_service import DocumentService

pytestmark = pytest.mark.integration

ERROR = {"error_code": "EMBEDDING_PROVIDER_UNAVAILABLE", "error_message": "Embedding failed."}


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


class Failed:
    """Documents of an Admin, requests as any User, and what reached the queue."""

    def __init__(self, client, sessions, make_user, make_auth_headers, department_id) -> None:
        self.client: TestClient = client
        self.sessions: async_sessionmaker[AsyncSession] = sessions
        self.make_user = make_user
        self.headers = make_auth_headers
        self.department_id = department_id
        self.admin: User = make_user(role=UserRole.ADMIN)
        self.queue: list[uuid.UUID] = []
        self.enqueue: Callable[[uuid.UUID], bool] = lambda document_id: (
            self.queue.append(document_id) or True
        )
        app.dependency_overrides[get_document_processing_enqueue] = lambda: self.enqueue

    def add(
        self,
        status: DocumentStatus = DocumentStatus.FAILED,
        scope: DocumentAccessScope = DocumentAccessScope.DEPARTMENT,
        **values: Any,
    ) -> Document:
        async def scenario() -> Document:
            async with self.sessions() as session:
                document = Document(
                    title="Leave policy",
                    original_filename="leave.pdf",
                    storage_key=f"documents/2026/12/{uuid.uuid4()}.pdf",
                    mime_type="application/pdf",
                    file_size=10,
                    checksum_sha256=uuid.uuid4().hex * 2,
                    status=status,
                    access_scope=scope,
                    department_id=(
                        self.department_id if scope == DocumentAccessScope.DEPARTMENT else None
                    ),
                    **{
                        "uploaded_by": self.admin.id,
                        **(ERROR if status == DocumentStatus.FAILED else {}),
                        **values,
                    },
                )
                session.add(document)
                await session.commit()
                return document

        return run_async(scenario())

    def grant(self, document: Document, user: User, level: DocumentPermissionLevel) -> None:
        async def scenario() -> None:
            async with self.sessions() as session:
                session.add(
                    DocumentPermission(
                        document_id=document.id,
                        user_id=user.id,
                        permission=level,
                        created_by=self.admin.id,
                    )
                )
                await session.commit()

        run_async(scenario())

    def set_status(self, document_id: uuid.UUID, status: DocumentStatus) -> None:
        async def scenario() -> None:
            async with self.sessions() as session:
                (await session.get(Document, document_id)).status = status
                await session.commit()

        run_async(scenario())

    def stored(self, document: Document) -> Document:
        async def scenario() -> Document:
            async with self.sessions() as session:
                return await session.get(Document, document.id)

        return run_async(scenario())

    def is_still_failed(self, document: Document) -> bool:
        stored = self.stored(document)
        return (
            stored.status == DocumentStatus.FAILED
            and stored.error_code == ERROR["error_code"]
            and stored.error_message == ERROR["error_message"]
        )

    def reprocess(self, user: User, document_id: uuid.UUID):
        return self.client.post(
            f"/api/v1/documents/{document_id}/reprocess", headers=self.headers(user)
        )

    def may_reprocess(self, user: User, document: Document) -> bool:
        """What the status tells the page, which shows its button by it."""
        response = self.client.get(
            f"/api/v1/documents/{document.id}/status", headers=self.headers(user)
        )
        assert response.status_code == 200
        return response.json()["data"]["can_reprocess"]

    def audits(self, document: Document) -> list[tuple[str, str | None, dict[str, Any]]]:
        response = self.client.get(
            "/api/v1/audit-logs",
            params={"event_type": "DOCUMENT_REPROCESSED", "target_id": str(document.id)},
            headers=self.headers(self.admin),
        )
        assert response.status_code == 200
        return [
            (item["outcome"], item["error_code"], item["metadata"])
            for item in response.json()["items"]
        ]


@pytest.fixture
def failed(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_department: Callable[..., Any],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> Failed:
    return Failed(
        api_client,
        async_session_factory_for_tests,
        make_user,
        make_auth_headers,
        make_department().id,
    )


@pytest.mark.parametrize("who", ["admin", "department manager", "uploader", "granted manager"])
def test_who_manages_a_failed_document_can_queue_it_again(failed: Failed, who: str) -> None:
    private = DocumentAccessScope.PRIVATE
    if who == "admin":
        user, document = failed.admin, failed.add(scope=private)
    elif who == "department manager":
        user = failed.make_user(role=UserRole.MANAGER, department_id=failed.department_id)
        document = failed.add()
    elif who == "uploader":
        user = failed.make_user(role=UserRole.MANAGER)
        document = failed.add(scope=private, uploaded_by=user.id)
    else:
        user, document = failed.make_user(role=UserRole.MANAGER), failed.add(scope=private)
        failed.grant(document, user, DocumentPermissionLevel.MANAGE)
    assert failed.may_reprocess(user, document)

    response = failed.reprocess(user, document.id)

    assert response.status_code == 202, response.text
    data = response.json()["data"]
    assert (data["id"], data["status"]) == (str(document.id), "UPLOADED")
    assert (data["error_code"], data["error_message"]) == (None, None)
    assert failed.queue == [document.id]
    stored = failed.stored(document)
    assert stored.status == DocumentStatus.UPLOADED
    assert (stored.error_code, stored.error_message) == (None, None)
    assert failed.audits(document) == [
        ("SUCCESS", None, {"status_before": "FAILED", "status_after": "UPLOADED"})
    ]


@pytest.mark.parametrize(
    ("role", "in_department", "grant"),
    [
        (UserRole.STAFF, True, None),
        (UserRole.STAFF, False, DocumentPermissionLevel.MANAGE),  # staff only read, by any grant
        (UserRole.MANAGER, False, DocumentPermissionLevel.EDIT),
    ],
)
def test_a_reader_who_does_not_manage_it_is_refused(
    failed: Failed, role: UserRole, in_department: bool, grant: DocumentPermissionLevel | None
) -> None:
    user = failed.make_user(
        role=role, department_id=failed.department_id if in_department else None
    )
    document = failed.add()
    if grant:
        failed.grant(document, user, grant)

    response = failed.reprocess(user, document.id)

    assert (response.status_code, response.json()["error"]["code"]) == (403, "FORBIDDEN")
    assert not failed.may_reprocess(user, document)
    assert failed.queue == []
    assert failed.is_still_failed(document)


@pytest.mark.parametrize("role", [UserRole.STAFF, UserRole.MANAGER])
def test_a_document_the_caller_cannot_view_is_not_found(failed: Failed, role: UserRole) -> None:
    document = failed.add()
    user = failed.make_user(role=role)

    hidden, unknown = failed.reprocess(user, document.id), failed.reprocess(user, uuid.uuid4())

    for response in (hidden, unknown):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert failed.queue == []
    assert failed.is_still_failed(document)


def test_a_deleted_document_is_not_found(failed: Failed) -> None:
    document = failed.add(is_deleted=True)

    assert failed.reprocess(failed.admin, document.id).status_code == 404
    assert failed.queue == []


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (DocumentStatus.READY, "DOCUMENT_NOT_FAILED"),
        (DocumentStatus.ARCHIVED, "DOCUMENT_NOT_FAILED"),
        (DocumentStatus.UPLOADED, "DOCUMENT_ALREADY_PROCESSING"),
        (DocumentStatus.PROCESSING, "DOCUMENT_ALREADY_PROCESSING"),
    ],
)
def test_only_a_failed_document_is_queued_again(
    failed: Failed, status: DocumentStatus, code: str
) -> None:
    document = failed.add(status)

    response = failed.reprocess(failed.admin, document.id)

    assert (response.status_code, response.json()["error"]["code"]) == (409, code)
    assert not failed.may_reprocess(failed.admin, document)
    assert failed.queue == []
    assert failed.stored(document).status == status
    assert failed.audits(document) == []


def test_two_requests_at_once_queue_one_job(failed: Failed) -> None:
    document = failed.add()

    async def both() -> list[Any]:
        async with failed.sessions() as holder, failed.sessions() as one, failed.sessions() as two:
            # Both requests read FAILED and then wait for this lock, so neither can come first.
            await holder.execute(
                select(Document.id).where(Document.id == document.id).with_for_update()
            )
            requests = [
                asyncio.create_task(
                    DocumentService(session, enqueue_processing=failed.enqueue).reprocess_document(
                        document_id=document.id, current_user=failed.admin
                    )
                )
                for session in (one, two)
            ]
            waiting = text("SELECT count(*) FROM pg_locks WHERE NOT granted")
            async with asyncio.timeout(10):
                while await holder.scalar(waiting) < 2:
                    await asyncio.sleep(0.05)
            await holder.rollback()
            return await asyncio.gather(*requests, return_exceptions=True)

    results = run_async(both())

    assert sorted(type(result).__name__ for result in results) == [
        "Document",
        DocumentAlreadyProcessingError.__name__,
    ]
    assert failed.queue == [document.id]
    assert len(failed.audits(document)) == 1


@pytest.mark.parametrize("broker", ["refuses", "raises"])
def test_a_document_the_queue_refuses_is_failed_again(failed: Failed, broker: str) -> None:
    document = failed.add()
    working = failed.enqueue

    def broken(document_id: uuid.UUID) -> bool:
        if broker == "raises":
            raise ConnectionError("redis down")
        return False

    failed.enqueue = broken
    response = failed.reprocess(failed.admin, document.id)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DOCUMENT_QUEUE_UNAVAILABLE"
    assert failed.is_still_failed(document)
    assert ("FAILURE", "DOCUMENT_QUEUE_UNAVAILABLE", {}) in failed.audits(document)

    failed.enqueue = working  # Redis is back
    assert failed.reprocess(failed.admin, document.id).status_code == 202
    assert failed.queue == [document.id]


def test_a_document_a_worker_took_is_not_failed_by_a_late_refusal(failed: Failed) -> None:
    document = failed.add()

    def published_then_timed_out(document_id: uuid.UUID) -> bool:
        with ThreadPoolExecutor(1) as pool:  # an event loop may be running in this thread
            pool.submit(failed.set_status, document_id, DocumentStatus.PROCESSING).result()
        return False

    failed.enqueue = published_then_timed_out
    response = failed.reprocess(failed.admin, document.id)

    assert (response.status_code, response.json()["data"]["status"]) == (202, "PROCESSING")
    assert failed.stored(document).status == DocumentStatus.PROCESSING


@pytest.fixture
def limiter(monkeypatch: pytest.MonkeyPatch) -> rate_limit.InMemoryFixedWindowRateLimiter:
    """The upload limit of .env.example, counted here instead of in Redis, in one window."""
    limiter = rate_limit.InMemoryFixedWindowRateLimiter()
    settings = Settings(
        _env_file=None,
        rate_limit_enabled=True,
        rate_limit_upload_requests=10,
        rate_limit_upload_window_seconds=300,
    )
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)
    monkeypatch.setattr(rate_limit, "RedisFixedWindowRateLimiter", lambda _settings: limiter)
    monkeypatch.setattr(rate_limit, "time", SimpleNamespace(time=lambda: 1_000_000_000.0))
    return limiter


def test_the_eleventh_reprocess_in_a_window_is_refused(
    failed: Failed, limiter: rate_limit.InMemoryFixedWindowRateLimiter
) -> None:
    *documents, last = [failed.add() for _ in range(11)]
    assert {failed.reprocess(failed.admin, d.id).status_code for d in documents} == {202}

    refused = failed.reprocess(failed.admin, last.id)

    assert (refused.status_code, refused.json()["error"]["code"]) == (429, "RATE_LIMIT_EXCEEDED")
    assert 0 < int(refused.headers["retry-after"]) <= 300
    assert failed.queue == [d.id for d in documents]
    assert failed.is_still_failed(last)
    # The limit is per account.
    assert failed.reprocess(failed.make_user(role=UserRole.ADMIN), last.id).status_code == 202


def test_uploads_and_reprocesses_share_one_limit(
    failed: Failed, limiter: rate_limit.InMemoryFixedWindowRateLimiter
) -> None:
    async def ten_uploads() -> None:
        for _ in range(10):
            await limiter.check(
                identity=rate_limit.user_identity(failed.admin.id), rule=rate_limit.upload_rule()
            )

    run_async(ten_uploads())
    document = failed.add()

    assert failed.reprocess(failed.admin, document.id).status_code == 429
    assert failed.is_still_failed(document)
