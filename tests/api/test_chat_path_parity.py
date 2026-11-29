"""BR-17 parity (ADR 0006): the eval measures the synchronous path, users go through the job.

Both paths call the same pipeline (``GroundedAnswerService.answer_question`` and
``answer_pending_message`` share ``conversation_context_builder.build``,
``_prepare_answer_draft``, ``_draft_segments`` and ``citation_repository.create_many``). This test
asks the same question as the same user both ways, with real permission-filtered retrieval, the
real validators and a fake LLM whose output depends only on its prompt, and compares what the
user gets and what is stored: status, prompt, segments, citations and their evidence spans.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.api.conftest import auth_headers
from tests.api.test_chat_messages import create_session
from tests.api.test_chat_permission_isolation import (
    QUESTION,
    SECRET_VALUE,
    install_shared_service,
    seed,
)

pytestmark = pytest.mark.integration


def completed_event(text: str) -> dict[str, Any]:
    for frame in reversed([f for f in text.split("\n\n") if f.strip()]):
        lines = frame.splitlines()
        if "event: message.completed" in lines:
            return json.loads(next(line for line in lines if line.startswith("data: "))[6:])
    raise AssertionError("no message.completed event")


def stored_answer(api_client: TestClient, user, session_id) -> dict[str, Any]:  # noqa: ANN001
    response = api_client.get(f"/api/v1/chat/sessions/{session_id}", headers=auth_headers(user))
    messages = response.json()["data"]["messages"]
    assert [(m["role"], m["status"]) for m in messages] == [
        ("USER", "COMPLETED"),
        ("ASSISTANT", "COMPLETED"),
    ]
    return messages[1]


def comparable(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(citations, key=lambda c: c["citation_order"])


@pytest.mark.parametrize("asker", ["manager", "staff"])
def test_the_job_and_the_synchronous_path_give_the_same_answer(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    asker: str,
) -> None:
    """The Manager may read the document that holds the value; Staff may not."""
    manager, staff, _secret = asyncio.run(seed(async_session_factory_for_tests, f"parity-{asker}"))
    user = manager if asker == "manager" else staff
    llm = install_shared_service(api_client, async_session_factory_for_tests)
    sync_chat = create_session(async_session_factory_for_tests, owner=user)
    job_chat = create_session(async_session_factory_for_tests, owner=user)

    synchronous = api_client.post(
        f"/api/v1/chat/sessions/{sync_chat.id}/messages",
        headers=auth_headers(user),
        json={"content": QUESTION},
    )
    streamed = api_client.post(
        f"/api/v1/chat/sessions/{job_chat.id}/messages/stream",
        headers=auth_headers(user),
        json={"content": QUESTION},
    )

    assert synchronous.status_code == 201 and streamed.status_code == 200
    sync_answer = synchronous.json()["data"]
    job_answer = completed_event(streamed.text)
    # Same user, same permission scope, empty memory: the model saw the same prompt.
    assert len(llm.prompts) == 2 and llm.prompts[0] == llm.prompts[1]

    assert sync_answer["grounding_status"] == job_answer["grounding_status"]
    assert sync_answer["assistant_message"]["content"] == job_answer["content"]
    assert sync_answer["assistant_message"]["segments"] == job_answer["segments"]
    assert comparable(sync_answer["assistant_message"]["citations"]) == comparable(
        job_answer["citations"]
    )

    stored_sync = stored_answer(api_client, user, sync_chat.id)
    stored_job = stored_answer(api_client, user, job_chat.id)
    for key in ("grounding_status", "content", "segments"):
        assert stored_sync[key] == stored_job[key], key
    assert comparable(stored_sync["citations"]) == comparable(stored_job["citations"])

    if asker == "manager":
        assert job_answer["grounding_status"] == "ANSWERED"
        assert SECRET_VALUE in job_answer["content"]
        assert job_answer["segments"] and job_answer["citations"]
        # The evidence spans are compared above; make sure there are some to compare.
        assert any(c["evidence_spans"] for c in stored_job["citations"])
    else:
        assert SECRET_VALUE not in json.dumps(job_answer, ensure_ascii=False)
