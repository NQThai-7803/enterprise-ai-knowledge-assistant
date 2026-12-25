"""A document's access_scope changed through PATCH /documents/{id}, then asked again.

The existing tests revoke a direct grant; these change the scope itself. Losing access must
hide the document from both retrieval branches, from citation revalidation and from the
citations of old answers at once. Gaining access must work at once, with the same chunks and
vectors (no reprocessing).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    ChatMessage,
    ChatMessageRole,
    ChatSession,
    Department,
    DocumentAccessScope,
    DocumentChunk,
    DocumentStatus,
    MessageCitation,
    User,
    UserRole,
)
from app.repositories.citation_source_repository import get_permitted_ready_chunks_by_ids
from app.retrieval.keyword_repository import search_permitted_chunks_by_keyword
from tests.integration.retrieval_helpers import (
    create_chunk,
    create_document,
    disable_postgres_jit,
    row_chunk_ids,
    search_rows,
)

pytestmark = pytest.mark.integration
KEYWORD = "scopechangekeyword"
MARKER = "SCOPE_CHANGE_CONFIDENTIAL_MARKER"
TITLE = "Scope Change Policy"


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


async def reach(
    factory: async_sessionmaker[AsyncSession], user: User, chunk_id: object
) -> dict[str, bool]:
    """Whether the user gets the chunk from each layer that hands a chunk to an answer."""
    async with factory() as session:
        semantic = await search_rows(session, user=user, top_k=50)
    async with factory() as session:
        await disable_postgres_jit(session)
        keyword = await search_permitted_chunks_by_keyword(
            session, query=KEYWORD, current_user=user, top_k=50, min_keyword_rank=0.0
        )
    async with factory() as session:
        revalidated = await get_permitted_ready_chunks_by_ids(
            session, chunk_ids=(chunk_id,), current_user=user
        )
    return {
        "semantic": chunk_id in row_chunk_ids(semantic),
        "keyword": chunk_id in row_chunk_ids(keyword),
        "citation_revalidation": chunk_id in [row.chunk_id for row in revalidated],
    }


async def chunk_state(factory: async_sessionmaker[AsyncSession], document_id: object) -> list:
    async with factory() as session:
        rows = await session.execute(
            select(DocumentChunk.id, DocumentChunk.content_sha256, DocumentChunk.embedding)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
        return [(row[0], row[1], [float(v) for v in row[2]]) for row in rows.all()]


async def seed_document(
    factory: async_sessionmaker[AsyncSession],
    key: str,
    *,
    uploader: User,
    access_scope: DocumentAccessScope,
    department_id: object = None,
) -> tuple[object, object]:
    async with factory() as session:
        document = await create_document(
            session,
            key,
            uploader=uploader,
            title=TITLE,
            access_scope=access_scope,
            department_id=department_id,
        )
        chunk = await create_chunk(
            session, key, document=document, text=f"{KEYWORD} {MARKER} excerpt.", page_numbers=(2,)
        )
        return document.id, chunk.id


async def seed_cited_answer(
    factory: async_sessionmaker[AsyncSession], *, owner: User, document_id: object, chunk_id: object
) -> object:
    """An answer the owner got while the document was visible, citing its chunk."""
    async with factory() as session:
        now = datetime.now(UTC)
        chat = ChatSession(user_id=owner.id, title="Before", created_at=now, updated_at=now)
        session.add(chat)
        await session.flush()
        message = ChatMessage(
            session_id=chat.id,
            role=ChatMessageRole.ASSISTANT,
            content="Old answer [1]",
            created_at=now,
        )
        session.add(message)
        await session.flush()
        session.add(
            MessageCitation(
                message_id=message.id,
                document_id=document_id,
                chunk_id=chunk_id,
                page_number=2,
                excerpt=f"{MARKER} excerpt.",
                relevance_score=0.9,
                citation_order=1,
            )
        )
        await session.commit()
        return chat.id


def patch_scope(
    client: TestClient, headers: dict[str, str], document_id: object, payload: dict[str, str]
) -> dict[str, Any]:
    response = client.patch(f"/api/v1/documents/{document_id}", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.mark.parametrize("target", ["private", "other_department"])
def test_losing_access_by_scope_hides_chunks_and_old_citations_at_once(
    target: str,
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_department: Callable[..., Department],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    factory = async_session_factory_for_tests
    uploader_department = make_department()
    viewer_department = make_department()
    admin = make_user(role=UserRole.ADMIN, department_id=uploader_department.id)
    viewer = make_user(role=UserRole.STAFF, department_id=viewer_department.id)
    document_id, chunk_id = run_async(
        seed_document(
            factory,
            f"scope-lose-{target}",
            uploader=admin,
            access_scope=DocumentAccessScope.ORGANIZATION,
        )
    )
    chat_id = run_async(
        seed_cited_answer(factory, owner=viewer, document_id=document_id, chunk_id=chunk_id)
    )
    assert run_async(reach(factory, viewer, chunk_id)) == {
        "semantic": True,
        "keyword": True,
        "citation_revalidation": True,
    }
    before = api_client.get(f"/api/v1/chat/sessions/{chat_id}", headers=make_auth_headers(viewer))
    assert before.status_code == 200
    assert len(before.json()["data"]["messages"][0]["citations"]) == 1

    payload = (
        {"access_scope": "PRIVATE"}
        if target == "private"
        else {"access_scope": "DEPARTMENT", "department_id": str(uploader_department.id)}
    )
    updated = patch_scope(api_client, make_auth_headers(admin), document_id, payload)
    assert updated["access_scope"] == payload["access_scope"]
    assert updated["status"] == DocumentStatus.READY.value

    assert run_async(reach(factory, viewer, chunk_id)) == {
        "semantic": False,
        "keyword": False,
        "citation_revalidation": False,
    }
    after = api_client.get(f"/api/v1/chat/sessions/{chat_id}", headers=make_auth_headers(viewer))
    assert after.status_code == 200
    message = after.json()["data"]["messages"][0]
    assert message["content"] == "Old answer [1]"
    assert message["citations"] == []
    assert MARKER not in after.text
    assert TITLE not in after.text
    # The uploader keeps it: the change narrows who sees it, it does not lose the document.
    assert run_async(reach(factory, admin, chunk_id))["semantic"] is True


@pytest.mark.parametrize("change", ["private_to_organization", "department_to_department"])
def test_gaining_access_by_scope_works_at_once_with_the_same_chunks(
    change: str,
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_department: Callable[..., Department],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    factory = async_session_factory_for_tests
    uploader_department = make_department()
    newcomer_department = make_department()
    admin = make_user(role=UserRole.ADMIN, department_id=uploader_department.id)
    newcomer = make_user(role=UserRole.STAFF, department_id=newcomer_department.id)
    if change == "private_to_organization":
        start, start_department = DocumentAccessScope.PRIVATE, None
        payload = {"access_scope": "ORGANIZATION"}
    else:
        start, start_department = DocumentAccessScope.DEPARTMENT, uploader_department.id
        payload = {"access_scope": "DEPARTMENT", "department_id": str(newcomer_department.id)}
    document_id, chunk_id = run_async(
        seed_document(
            factory,
            f"scope-gain-{change}",
            uploader=admin,
            access_scope=start,
            department_id=start_department,
        )
    )
    assert run_async(reach(factory, newcomer, chunk_id)) == {
        "semantic": False,
        "keyword": False,
        "citation_revalidation": False,
    }
    chunks_before = run_async(chunk_state(factory, document_id))

    updated = patch_scope(api_client, make_auth_headers(admin), document_id, payload)
    assert updated["status"] == DocumentStatus.READY.value

    assert run_async(reach(factory, newcomer, chunk_id)) == {
        "semantic": True,
        "keyword": True,
        "citation_revalidation": True,
    }
    assert run_async(chunk_state(factory, document_id)) == chunks_before
