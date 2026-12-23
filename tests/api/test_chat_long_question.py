"""SEC06-F2: a question over RETRIEVAL_MAX_QUERY_CHARACTERS (4000) gets 422 VALIDATION_ERROR with
BR-10 details on both chat endpoints, nothing is stored, and the search is never called."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import User, UserRole
from tests.api.test_chat_streaming import (
    count_messages,
    create_session,
    install_service,
    run_async,
)

pytestmark = pytest.mark.integration

# Filler then the question at its end, as in the testers' reproduction (about 4,100 characters).
LONG = "lorem ipsum " * 340 + "Nhan vien duoc nghi phep bao nhieu ngay?"


@pytest.mark.parametrize("endpoint", ["messages", "messages/stream"])
def test_a_question_longer_than_the_search_reads_is_a_422(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
    endpoint: str,
) -> None:
    assert 4000 < len(LONG) < 12000
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    retrieval, llm = install_service(api_client, async_session_factory_for_tests)

    response = api_client.post(
        f"/api/v1/chat/sessions/{chat.id}/{endpoint}",
        headers=make_auth_headers(owner),
        json={"content": LONG},
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"] == [
        {"field": "content", "code": "TOO_LONG", "message": error["message"]}
    ]
    assert "4000" in error["message"]
    assert retrieval.calls == 0 and llm.calls == 0
    assert run_async(count_messages(async_session_factory_for_tests, chat_session=chat)) == 0


def test_a_question_at_the_limit_is_answered(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    retrieval, _ = install_service(api_client, async_session_factory_for_tests)
    question = ("lorem ipsum " * 400)[: 4000 - 40] + " Nhan vien duoc nghi phep bao nhieu ngay?"

    response = api_client.post(
        f"/api/v1/chat/sessions/{chat.id}/messages",
        headers=make_auth_headers(owner),
        json={"content": question[:4000]},
    )

    assert response.status_code == 201
    assert retrieval.calls >= 1
