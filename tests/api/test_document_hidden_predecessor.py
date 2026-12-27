"""A version link must not tell a reader that a Document they cannot view exists.

A Manager edits a new version of their Department. The version it replaces is private to an Admin,
so the Manager must get what they would get if the new version replaced nothing.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Document,
    DocumentAccessScope,
    DocumentPermission,
    DocumentPermissionLevel,
    DocumentStatus,
    User,
    UserRole,
)
from app.repositories.document_repository import version_chains

pytestmark = pytest.mark.integration


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


class Versions:
    """A Manager's Department, its Documents, and requests as any User."""

    def __init__(self, client, sessions, make_user, make_auth_headers, department_id) -> None:
        self.client: TestClient = client
        self.sessions: async_sessionmaker[AsyncSession] = sessions
        self.headers = make_auth_headers
        self.department_id = department_id
        self.admin: User = make_user(role=UserRole.ADMIN)
        self.manager: User = make_user(role=UserRole.MANAGER, department_id=department_id)

    def add(self, *, hidden: bool = False, replaces: uuid.UUID | None = None, **values) -> Document:
        async def scenario() -> Document:
            async with self.sessions() as session:
                document = Document(
                    title="Leave policy",
                    original_filename="leave.pdf",
                    storage_key=f"documents/2026/12/{uuid.uuid4()}.pdf",
                    mime_type="application/pdf",
                    file_size=10,
                    checksum_sha256=uuid.uuid4().hex * 2,
                    status=DocumentStatus.READY,
                    access_scope=(
                        DocumentAccessScope.PRIVATE if hidden else DocumentAccessScope.DEPARTMENT
                    ),
                    department_id=None if hidden else self.department_id,
                    uploaded_by=self.admin.id,
                    supersedes_document_id=replaces,
                    **values,
                )
                session.add(document)
                await session.commit()
                return document

        return run_async(scenario())

    def stored(self, document: Document) -> Document:
        async def scenario() -> Document:
            async with self.sessions() as session:
                return await session.get(Document, document.id)

        return run_async(scenario())

    def update_audits(self, document: Document) -> list[dict[str, Any]]:
        """The metadata of the Document's update events, read as an Admin."""
        response = self.client.get(
            "/api/v1/audit-logs",
            params={"event_type": "DOCUMENT_UPDATED", "target_id": str(document.id)},
            headers=self.headers(self.admin),
        )
        assert response.status_code == 200
        return [item["metadata"] for item in response.json()["items"]]

    def patch(self, user: User, document: Document, **body: Any):
        return self.client.patch(
            f"/api/v1/documents/{document.id}", json=body, headers=self.headers(user)
        )

    def links(self, user: User, document: Document) -> list[str | None]:
        """The link in every response that returns the Document: list, detail, update."""
        headers = self.headers(user)
        listed = self.client.get("/api/v1/documents", headers=headers).json()["data"]
        detail = self.client.get(f"/api/v1/documents/{document.id}", headers=headers)
        items = [item for item in listed if item["id"] == str(document.id)] + [
            detail.json()["data"]
        ]
        if user.role != UserRole.STAFF:
            updated = self.patch(user, document, description="Checked")
            assert updated.status_code == 200
            items.append(updated.json()["data"])
        return [item["supersedes_document_id"] for item in items]


@pytest.fixture
def versions(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_department: Callable[..., Any],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> Versions:
    return Versions(
        api_client,
        async_session_factory_for_tests,
        make_user,
        make_auth_headers,
        make_department().id,
    )


def test_only_a_reader_of_the_old_version_gets_the_link(
    versions: Versions, make_user: Callable[..., User]
) -> None:
    old = versions.add(hidden=True)
    new = versions.add(replaces=old.id)
    staff = make_user(role=UserRole.STAFF, department_id=versions.department_id)
    granted = make_user(role=UserRole.STAFF, department_id=versions.department_id)

    async def grant() -> None:
        async with versions.sessions() as session:
            session.add(
                DocumentPermission(
                    document_id=old.id,
                    user_id=granted.id,
                    permission=DocumentPermissionLevel.VIEW,
                    created_by=versions.admin.id,
                )
            )
            await session.commit()

    run_async(grant())

    assert versions.links(versions.manager, new) == [None] * 3
    assert versions.links(staff, new) == [None] * 2
    assert versions.links(versions.admin, new) == [str(old.id)] * 3
    assert versions.links(granted, new) == [str(old.id)] * 2


def test_nobody_gets_a_link_to_a_deleted_version(versions: Versions) -> None:
    old = versions.add(is_deleted=True)
    new = versions.add(replaces=old.id)

    assert versions.links(versions.admin, new) == [None] * 3
    assert versions.links(versions.manager, new) == [None] * 3
    assert versions.stored(new).supersedes_document_id == old.id


def test_each_document_of_a_list_is_checked_by_its_own_old_version(versions: Versions) -> None:
    hidden, shown = versions.add(hidden=True), versions.add()
    new_of_hidden = versions.add(replaces=hidden.id)
    new_of_shown = versions.add(replaces=shown.id)

    listed = versions.client.get("/api/v1/documents", headers=versions.headers(versions.manager))

    links = {item["id"]: item["supersedes_document_id"] for item in listed.json()["data"]}
    assert links == {
        str(shown.id): None,
        str(new_of_hidden.id): None,
        str(new_of_shown.id): str(shown.id),
    }


@pytest.mark.parametrize("body", [{"title": "Renamed"}, {"effective_from": "2027-01-01"}])
def test_an_update_without_the_link_does_not_check_the_stored_one(
    versions: Versions, body: dict[str, str]
) -> None:
    old = versions.add(hidden=True)
    new = versions.add(replaces=old.id)

    response = versions.patch(versions.manager, new, **body)

    assert response.status_code == 200
    assert body.items() <= response.json()["data"].items()
    assert versions.stored(new).supersedes_document_id == old.id


def test_null_removes_a_link_the_caller_can_see(versions: Versions) -> None:
    old = versions.add()
    new = versions.add(replaces=old.id)

    response = versions.patch(versions.manager, new, supersedes_document_id=None)

    assert response.status_code == 200
    assert response.json()["data"]["supersedes_document_id"] is None
    assert versions.stored(new).supersedes_document_id is None


def test_null_keeps_a_link_the_caller_cannot_see(versions: Versions) -> None:
    oldest = versions.add()
    old = versions.add(hidden=True, replaces=oldest.id)
    new = versions.add(replaces=old.id)

    response = versions.patch(versions.manager, new, title="Renamed", supersedes_document_id=None)

    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Renamed"
    assert response.json()["data"]["supersedes_document_id"] is None
    assert versions.stored(new).supersedes_document_id == old.id
    assert versions.update_audits(new) == [{}]

    async def chain(user: User) -> dict[uuid.UUID, frozenset[uuid.UUID]]:
        async with versions.sessions() as session:
            facts = await version_chains(session, {new.id}, current_user=user)
            return {document_id: fact.replaces for document_id, fact in facts.items()}

    assert run_async(chain(versions.admin)) == {
        oldest.id: frozenset(),
        old.id: frozenset({oldest.id}),
        new.id: frozenset({oldest.id, old.id}),
    }
    assert run_async(chain(versions.manager)) == {
        oldest.id: frozenset(),
        new.id: frozenset({oldest.id}),
    }


def test_replacing_a_link_the_caller_cannot_see_is_audited(versions: Versions) -> None:
    old, other = versions.add(hidden=True), versions.add()
    new = versions.add(replaces=old.id)

    response = versions.patch(versions.manager, new, supersedes_document_id=str(other.id))

    assert response.status_code == 200
    assert response.json()["data"]["supersedes_document_id"] == str(other.id)
    assert versions.stored(new).supersedes_document_id == other.id
    assert versions.update_audits(new) == [{"supersedes_document_id_before": str(old.id)}]
    as_manager = versions.client.get(
        "/api/v1/audit-logs", headers=versions.headers(versions.manager)
    )
    assert as_manager.status_code == 403
    assert str(old.id) not in as_manager.text


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ("title", 200),
        ("null", 200),
        ("title and null", 200),
        ("another version", 200),
        ("the hidden version", 404),
        ("an unknown version", 404),
        ("itself", 422),
    ],
)
def test_a_hidden_old_version_answers_like_no_old_version(
    versions: Versions, change: str, status: int
) -> None:
    old, other = versions.add(hidden=True), versions.add()

    def answer(new: Document) -> tuple[int, dict[str, Any], bool]:
        body: dict[str, Any] = {
            "title": {"title": "Renamed"},
            "null": {"supersedes_document_id": None},
            "title and null": {"title": "Renamed", "supersedes_document_id": None},
            "another version": {"supersedes_document_id": str(other.id)},
            "the hidden version": {"supersedes_document_id": str(old.id)},
            "an unknown version": {"supersedes_document_id": str(uuid.uuid4())},
            "itself": {"supersedes_document_id": str(new.id)},
        }[change]
        response = versions.patch(versions.manager, new, **body)
        content = response.json()
        content.pop("request_id", None)
        content.get("error", {}).pop("request_id", None)
        data = content.get("data") or {}
        assert data.pop("id", str(new.id)) == str(new.id)
        data.pop("created_at", None)
        data.pop("updated_at", None)
        # Whether the update moved updated_at is visible too, so it must not differ either.
        return response.status_code, content, versions.stored(new).updated_at != new.updated_at

    hidden = answer(versions.add(replaces=old.id))
    none = answer(versions.add())

    assert hidden == none
    assert hidden[0] == status
