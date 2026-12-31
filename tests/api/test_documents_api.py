from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.dependencies import get_document_upload_limits
from app.main import app
from app.models import (
    Department,
    Document,
    DocumentAccessScope,
    DocumentPermission,
    DocumentPermissionLevel,
    DocumentStatus,
    User,
    UserRole,
)
from app.services.document_service import DocumentUploadLimits
from app.storage.factory import get_file_storage
from app.storage.local import LocalFileStorage

pytestmark = pytest.mark.integration
PDF_BYTES = b"%PDF-1.7\napi document bytes"


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


async def one_chunk(content: bytes) -> AsyncIterator[bytes]:
    yield content


@pytest.fixture
def documents_storage(api_client: TestClient, tmp_path: Path) -> LocalFileStorage:
    storage = LocalFileStorage(tmp_path)
    app.dependency_overrides[get_file_storage] = lambda: storage
    app.dependency_overrides[get_document_upload_limits] = lambda: DocumentUploadLimits(1024, 7)
    return storage


async def create_document_record(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    uploader: User,
    title: str = "API Policy",
    access_scope: DocumentAccessScope = DocumentAccessScope.PRIVATE,
    department_id: uuid.UUID | None = None,
    storage_key: str | None = None,
    is_deleted: bool = False,
    document_code: str | None = None,
) -> Document:
    async with session_factory() as session:
        document = Document(
            title=title,
            description="API searchable description",
            original_filename="api-policy.pdf",
            storage_key=storage_key or f"documents/2026/07/{uuid.uuid4()}.pdf",
            mime_type="application/pdf",
            file_size=len(PDF_BYTES),
            checksum_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            status=DocumentStatus.UPLOADED,
            access_scope=access_scope,
            department_id=department_id,
            uploaded_by=uploader.id,
            is_deleted=is_deleted,
            document_code=document_code,
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)
        return document


def make_document(
    session_factory: async_sessionmaker[AsyncSession],
    **kwargs: object,
) -> Document:
    return run_async(create_document_record(session_factory, **kwargs))


def create_storage_document(
    session_factory: async_sessionmaker[AsyncSession],
    storage: LocalFileStorage,
    *,
    uploader: User,
) -> Document:
    async def scenario() -> Document:
        storage_key = f"documents/2026/07/{uuid.uuid4()}.pdf"
        await storage.save(storage_key, one_chunk(PDF_BYTES))
        return await create_document_record(
            session_factory,
            uploader=uploader,
            storage_key=storage_key,
        )

    return run_async(scenario())


def test_documents_list_requires_authentication(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/documents")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "ACCESS_TOKEN_INVALID"


def test_documents_list_returns_pagination_meta_and_filters(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    visible = make_document(
        async_session_factory_for_tests,
        uploader=admin,
        title="Searchable Handbook",
        access_scope=DocumentAccessScope.ORGANIZATION,
    )
    make_document(async_session_factory_for_tests, uploader=admin, title="Other", is_deleted=True)

    response = api_client.get(
        "/api/v1/documents?page=1&page_size=20&search=Handbook&status=UPLOADED",
        headers=make_auth_headers(admin),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["meta"] == {"page": 1, "page_size": 20, "total": 1, "total_pages": 1}
    assert body["data"][0]["id"] == str(visible.id)
    assert "storage_key" not in body["data"][0]


def test_documents_list_rejects_invalid_sort_and_page_size(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)

    invalid_sort = api_client.get(
        "/api/v1/documents?sort_by=storage_key",
        headers=make_auth_headers(admin),
    )
    invalid_page_size = api_client.get(
        "/api/v1/documents?page_size=101",
        headers=make_auth_headers(admin),
    )

    assert invalid_sort.status_code == 422
    assert invalid_sort.json()["error"]["code"] == "VALIDATION_ERROR"
    assert invalid_page_size.status_code == 422
    assert invalid_page_size.json()["error"]["code"] == "VALIDATION_ERROR"


def test_document_detail_status_and_inaccessible_document_returns_404(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    visible = make_document(
        async_session_factory_for_tests,
        uploader=admin,
        access_scope=DocumentAccessScope.ORGANIZATION,
    )
    hidden = make_document(async_session_factory_for_tests, uploader=admin)

    detail = api_client.get(f"/api/v1/documents/{visible.id}", headers=make_auth_headers(staff))
    status_response = api_client.get(
        f"/api/v1/documents/{visible.id}/status",
        headers=make_auth_headers(staff),
    )
    inaccessible = api_client.get(
        f"/api/v1/documents/{hidden.id}",
        headers=make_auth_headers(staff),
    )

    assert detail.status_code == 200
    assert status_response.status_code == 200
    assert "checksum_sha256" not in detail.json()["data"]
    assert inaccessible.status_code == 404
    assert inaccessible.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_status_endpoint_reflects_pipeline_statuses_without_internal_content(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    document = make_document(async_session_factory_for_tests, uploader=admin)

    async def set_status(status: DocumentStatus, error_message: str | None = None) -> None:
        async with async_session_factory_for_tests() as session:
            saved = await session.get(Document, document.id)
            assert saved is not None
            saved.status = status
            saved.error_message = error_message
            saved.error_code = "ENCRYPTED_PDF" if error_message else None
            await session.commit()

    for status_value in (
        DocumentStatus.UPLOADED,
        DocumentStatus.PROCESSING,
        DocumentStatus.READY,
        DocumentStatus.FAILED,
    ):
        error_message = (
            "The document processing operation failed."
            if status_value == DocumentStatus.FAILED
            else None
        )
        run_async(set_status(status_value, error_message))
        response = api_client.get(
            f"/api/v1/documents/{document.id}/status",
            headers=make_auth_headers(admin),
        )
        body = response.json()["data"]

        assert response.status_code == 200
        assert body["status"] == status_value.value
        assert body["error_code"] == ("ENCRYPTED_PDF" if error_message else None)  # BR-7
        assert "chunks" not in body
        assert "embedding" not in body
        assert "traceback" not in response.text.lower()
        assert "CONFIDENTIAL_PIPELINE_TEST_MARKER" not in response.text


def test_document_download_returns_200_with_secure_headers(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    uploader = make_user(role=UserRole.STAFF)
    document = create_storage_document(
        async_session_factory_for_tests,
        documents_storage,
        uploader=uploader,
    )

    response = api_client.get(
        f"/api/v1/documents/{document.id}/download",
        headers=make_auth_headers(uploader),
    )

    assert response.status_code == 200
    assert response.content == PDF_BYTES
    assert response.headers["content-type"].startswith("application/pdf")
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-store"
    assert str(documents_storage.root_path) not in response.text


def test_document_patch_and_delete(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    document = make_document(async_session_factory_for_tests, uploader=admin)

    patch = api_client.patch(
        f"/api/v1/documents/{document.id}",
        headers=make_auth_headers(admin),
        json={"title": "Updated API Title"},
    )
    delete = api_client.delete(f"/api/v1/documents/{document.id}", headers=make_auth_headers(admin))
    detail_after_delete = api_client.get(
        f"/api/v1/documents/{document.id}",
        headers=make_auth_headers(admin),
    )

    assert patch.status_code == 200
    assert patch.json()["data"]["title"] == "Updated API Title"
    assert delete.status_code == 204
    assert delete.content == b""
    assert detail_after_delete.status_code == 404


def test_staff_patch_and_delete_are_rejected(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    document = make_document(
        async_session_factory_for_tests,
        uploader=admin,
        access_scope=DocumentAccessScope.ORGANIZATION,
    )

    patch = api_client.patch(
        f"/api/v1/documents/{document.id}",
        headers=make_auth_headers(staff),
        json={"title": "Nope"},
    )
    delete = api_client.delete(f"/api/v1/documents/{document.id}", headers=make_auth_headers(staff))

    assert patch.status_code == 403
    assert patch.json()["error"]["code"] == "FORBIDDEN"
    assert delete.status_code == 403
    assert delete.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize(
    ("role", "relation", "allowed"),
    [
        (UserRole.ADMIN, None, True),
        (UserRole.MANAGER, "uploader", True),
        (UserRole.MANAGER, "department", True),
        (UserRole.MANAGER, DocumentPermissionLevel.MANAGE, True),
        (UserRole.MANAGER, DocumentPermissionLevel.EDIT, False),
        (UserRole.STAFF, "uploader", False),
        (UserRole.STAFF, "department", False),
        (UserRole.STAFF, DocumentPermissionLevel.MANAGE, False),
    ],
)
def test_status_says_whether_the_caller_may_delete(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_department: Callable[..., Any],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
    role: UserRole,
    relation: str | DocumentPermissionLevel | None,
    allowed: bool,
) -> None:
    """The page shows its delete button by `can_delete`, so it must agree with DELETE."""
    admin = make_user(role=UserRole.ADMIN)
    in_department = relation == "department"
    department_id = make_department().id if in_department else None
    caller = make_user(role=role, department_id=department_id)
    document = make_document(
        async_session_factory_for_tests,
        uploader=caller if relation == "uploader" else admin,
        access_scope=(
            DocumentAccessScope.DEPARTMENT if in_department else DocumentAccessScope.PRIVATE
        ),
        department_id=department_id,
    )

    async def grant() -> None:
        async with async_session_factory_for_tests() as session:
            session.add(
                DocumentPermission(
                    document_id=document.id,
                    user_id=caller.id,
                    permission=relation,
                    created_by=admin.id,
                )
            )
            await session.commit()

    if isinstance(relation, DocumentPermissionLevel):
        run_async(grant())
    url, headers = f"/api/v1/documents/{document.id}", make_auth_headers(caller)

    shown = api_client.get(f"{url}/status", headers=headers)
    deleted = api_client.delete(url, headers=headers)

    assert shown.status_code == 200
    assert deleted.status_code == (204 if allowed else 403)
    assert shown.json()["data"].get("can_delete") is allowed


def test_permission_endpoints_require_admin(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    manager = make_user(role=UserRole.MANAGER)
    document = make_document(async_session_factory_for_tests, uploader=admin)

    response = api_client.get(
        f"/api/v1/documents/{document.id}/permissions",
        headers=make_auth_headers(manager),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_permission_create_patch_delete(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    manager = make_user(role=UserRole.MANAGER)
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)

    created = api_client.post(
        f"/api/v1/documents/{document.id}/permissions",
        headers=headers,
        json={"user_id": str(manager.id), "permission": "VIEW"},
    )
    permission_id = created.json()["data"]["id"]
    listed = api_client.get(f"/api/v1/documents/{document.id}/permissions", headers=headers)
    patched = api_client.patch(
        f"/api/v1/documents/{document.id}/permissions/{permission_id}",
        headers=headers,
        json={"permission": "MANAGE"},
    )
    deleted = api_client.delete(
        f"/api/v1/documents/{document.id}/permissions/{permission_id}",
        headers=headers,
    )

    assert created.status_code == 201
    assert listed.status_code == 200
    assert listed.json()["data"][0]["id"] == permission_id
    assert patched.status_code == 200
    assert patched.json()["data"]["permission"] == DocumentPermissionLevel.MANAGE
    assert deleted.status_code == 204
    assert deleted.content == b""


@pytest.mark.parametrize("level", ["EDIT", "MANAGE"])
def test_staff_may_only_be_given_view(
    level: str,
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)
    url = f"/api/v1/documents/{document.id}/permissions"

    created = api_client.post(
        url, headers=headers, json={"user_id": str(staff.id), "permission": level}
    )
    assert api_client.get(url, headers=headers).json()["data"] == []
    view = api_client.post(
        url, headers=headers, json={"user_id": str(staff.id), "permission": "VIEW"}
    )
    updated = api_client.patch(
        f"{url}/{view.json()['data']['id']}", headers=headers, json={"permission": level}
    )

    for refused in (created, updated):
        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "DOCUMENT_PERMISSION_STAFF_VIEW_ONLY"
    assert view.status_code == 201
    listed = api_client.get(url, headers=headers).json()["data"]
    assert [grant["permission"] for grant in listed] == ["VIEW"]


@pytest.mark.parametrize("level", ["EDIT", "MANAGE"])
def test_managers_and_departments_may_still_be_given_more_than_view(
    level: str,
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_department: Callable[..., Department],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    manager = make_user(role=UserRole.MANAGER)
    department = make_department()
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)
    url = f"/api/v1/documents/{document.id}/permissions"

    for grantee in ({"user_id": str(manager.id)}, {"department_id": str(department.id)}):
        created = api_client.post(url, headers=headers, json={**grantee, "permission": level})
        updated = api_client.patch(
            f"{url}/{created.json()['data']['id']}", headers=headers, json={"permission": level}
        )

        assert created.status_code == 201
        assert updated.status_code == 200
        assert updated.json()["data"]["permission"] == level


def test_a_staff_grant_from_before_the_rule_is_kept_and_can_be_lowered(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)
    url = f"/api/v1/documents/{document.id}/permissions"

    async def old_grant() -> None:
        async with async_session_factory_for_tests() as session:
            session.add(
                DocumentPermission(
                    document_id=document.id,
                    user_id=staff.id,
                    permission=DocumentPermissionLevel.MANAGE,
                    created_by=admin.id,
                )
            )
            await session.commit()

    run_async(old_grant())

    [grant] = api_client.get(url, headers=headers).json()["data"]
    lowered = api_client.patch(f"{url}/{grant['id']}", headers=headers, json={"permission": "VIEW"})

    assert grant["permission"] == "MANAGE"
    assert lowered.status_code == 200
    assert lowered.json()["data"]["permission"] == "VIEW"


def test_duplicate_permission_returns_409(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)
    payload = {"user_id": str(staff.id), "permission": "VIEW"}

    first = api_client.post(
        f"/api/v1/documents/{document.id}/permissions",
        headers=headers,
        json=payload,
    )
    duplicate = api_client.post(
        f"/api/v1/documents/{document.id}/permissions",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "DOCUMENT_PERMISSION_ALREADY_EXISTS"


def test_permission_update_cannot_change_grantee(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    document = make_document(async_session_factory_for_tests, uploader=admin)
    headers = make_auth_headers(admin)
    created = api_client.post(
        f"/api/v1/documents/{document.id}/permissions",
        headers=headers,
        json={"user_id": str(staff.id), "permission": "VIEW"},
    )

    response = api_client.patch(
        f"/api/v1/documents/{document.id}/permissions/{created.json()['data']['id']}",
        headers=headers,
        json={"permission": "EDIT", "user_id": str(admin.id)},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_document_preview_is_inline_with_the_download_access_rules(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    """BR-2: 200 inline for a viewer, 404 for anyone else, 410 when the file is gone."""
    uploader = make_user(role=UserRole.STAFF)
    other = make_user(role=UserRole.STAFF)
    document = create_storage_document(
        async_session_factory_for_tests, documents_storage, uploader=uploader
    )
    missing = make_document(async_session_factory_for_tests, uploader=uploader)
    url = f"/api/v1/documents/{document.id}/preview"

    response = api_client.get(url, headers=make_auth_headers(uploader))
    hidden = api_client.get(url, headers=make_auth_headers(other))
    gone = api_client.get(
        f"/api/v1/documents/{missing.id}/preview", headers=make_auth_headers(uploader)
    )

    assert response.status_code == 200
    assert response.content == PDF_BYTES
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.headers["content-disposition"].startswith("inline;")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-store"
    assert hidden.status_code == 404
    assert hidden.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert gone.status_code == 410
    assert gone.json()["error"]["code"] == "DOCUMENT_FILE_UNAVAILABLE"
    assert api_client.get(url).status_code == 401


def test_view_download_and_delete_are_three_audit_events(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    """US-16: who opened, downloaded or deleted a document. A refused request writes nothing."""
    admin = make_user(role=UserRole.ADMIN)
    reader = make_user(role=UserRole.STAFF)
    other = make_user(role=UserRole.STAFF)
    document = create_storage_document(
        async_session_factory_for_tests, documents_storage, uploader=reader
    )
    missing = make_document(async_session_factory_for_tests, uploader=reader)
    url = f"/api/v1/documents/{document.id}"

    def events(target: Document, **filters: str) -> list[tuple[str, str, str, dict[str, Any]]]:
        response = api_client.get(
            "/api/v1/audit-logs",
            params={"target_id": str(target.id), **filters},
            headers=make_auth_headers(admin),
        )
        assert response.status_code == 200, response.text
        return sorted(
            (item["event_type"], item["outcome"], item["actor_user_id"], item["metadata"])
            for item in response.json()["items"]
        )

    assert api_client.get(f"{url}/preview", headers=make_auth_headers(reader)).status_code == 200
    viewed = ("DOCUMENT_VIEWED", "SUCCESS", str(reader.id), {})
    assert events(document) == [viewed]

    assert api_client.get(f"{url}/download", headers=make_auth_headers(reader)).status_code == 200
    downloaded = ("DOCUMENT_DOWNLOADED", "SUCCESS", str(reader.id), {})
    assert events(document) == [downloaded, viewed]

    for path in ("preview", "download"):
        hidden = api_client.get(f"{url}/{path}", headers=make_auth_headers(other))
        gone = api_client.get(
            f"/api/v1/documents/{missing.id}/{path}", headers=make_auth_headers(reader)
        )
        assert (hidden.status_code, gone.status_code) == (404, 410)
    assert events(document) == [downloaded, viewed]
    assert events(missing) == []

    assert api_client.delete(url, headers=make_auth_headers(admin)).status_code == 204
    deleted = ("DOCUMENT_DELETED", "SUCCESS", str(admin.id), {"status_before": "UPLOADED"})
    assert events(document) == [deleted, downloaded, viewed]
    assert events(document, event_type="DOCUMENT_VIEWED") == [viewed]
    assert events(document, event_type="DOCUMENT_DOWNLOADED") == [downloaded]


def test_search_by_document_code_stays_inside_the_access_filter(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    """BR-1 item 4: a code matches by prefix or substring, any case; never outside access."""
    admin = make_user(role=UserRole.ADMIN)
    staff = make_user(role=UserRole.STAFF)
    shared = make_document(async_session_factory_for_tests, uploader=admin, title="Shared",
                           access_scope=DocumentAccessScope.ORGANIZATION,
                           document_code="ND-HR-007")  # fmt: skip
    hidden = make_document(async_session_factory_for_tests, uploader=admin, title="Hidden",
                           document_code="ND-HR-008")  # fmt: skip

    def ids(user: User, search: str) -> list[str]:
        response = api_client.get(
            "/api/v1/documents", params={"search": search}, headers=make_auth_headers(user)
        )
        assert response.status_code == 200
        return [item["id"] for item in response.json()["data"]]

    assert ids(staff, "nd-hr") == [str(shared.id)]
    assert ids(staff, "HR-008") == []
    assert ids(admin, "hr-008") == [str(hidden.id)]
    assert set(ids(admin, "ND-HR")) == {str(shared.id), str(hidden.id)}


def test_names_reach_admin_only_and_uploaded_by_me_every_viewer(
    api_client: TestClient,
    documents_storage: LocalFileStorage,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_department: Callable[..., Any],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    """BR-4 option (a): Staff and Manager never get another user's or a Department's name,
    not even the key; Admin gets both; uploaded_by_me for every viewer."""
    department = make_department(name=f"Phong ban an {uuid.uuid4().hex[:6]}")
    uploader_name = f"Nguoi tai len an {uuid.uuid4().hex[:6]}"
    manager = make_user(role=UserRole.MANAGER, department_id=department.id, full_name=uploader_name)
    staff = make_user(role=UserRole.STAFF, department_id=department.id)
    admin = make_user(role=UserRole.ADMIN)
    document = make_document(async_session_factory_for_tests, uploader=manager,
                             access_scope=DocumentAccessScope.DEPARTMENT,
                             department_id=department.id)  # fmt: skip
    url = f"/api/v1/documents/{document.id}"

    def bodies(user: User) -> list[tuple[dict[str, Any], str]]:
        headers = make_auth_headers(user)
        listed = api_client.get("/api/v1/documents", headers=headers)
        detail = api_client.get(url, headers=headers)
        items = [i for i in listed.json()["data"] if i["id"] == str(document.id)]
        return [(items[0], listed.text), (detail.json()["data"], detail.text)]

    patched = api_client.patch(url, json={"title": "Renamed"}, headers=make_auth_headers(manager))
    assert patched.status_code == 200
    non_admin = [(body, text, False) for body, text in bodies(staff)]
    non_admin += [(body, text, True) for body, text in bodies(manager)]
    non_admin.append((patched.json()["data"], patched.text, True))
    for body, text, mine in non_admin:
        assert "uploaded_by_name" not in body and "department_name" not in body
        assert uploader_name not in text and department.name not in text
        assert body["uploaded_by_me"] is mine
    for body, _ in bodies(admin):
        assert body["uploaded_by_name"] == uploader_name
        assert body["department_name"] == department.name
        assert body["uploaded_by_me"] is False
