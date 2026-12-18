"""BR-17 (ADR 0006): answers run as a job, apart from the SSE connection.

Real PostgreSQL and Redis; the answer pipeline runs with fake retrieval and a fake LLM. The
events are compared by structure (names, ids, segments), never by model text.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.chat.event_stream import stream_key
from app.core.config import Settings
from app.models import (
    AuditLog,
    ChatMessage,
    ChatSession,
    Department,
    Document,
    DocumentAccessScope,
    User,
    UserRole,
)
from app.retrieval.models import HybridRetrievalResult
from app.services.chat_generation_service import sweep_running_answers
from app.services.grounded_answer_service import GroundedAnswerService
from tests.api.chat_jobs import InlineChatJobs, install_inline_chat_jobs
from tests.api.test_chat_streaming import (
    FakeCitationRepository,
    FakeCitationValidationService,
    FakeCounter,
    FakeLLMProvider,
    FakeRetrievalService,
    create_session,
    default_citation,
    hit,
    llm_answer,
    make_settings,
    retrieval_result,
    run_async,
)
from tests.integration.retrieval_helpers import create_document

pytestmark = [pytest.mark.integration, pytest.mark.streaming_chat_integration]

QUESTION = "Nhan vien duoc nghi phep bao nhieu ngay?"


class GatedLLM(FakeLLMProvider):
    """Answers only once ``open`` is called; records that the job cancelled it."""

    def __init__(self) -> None:
        super().__init__(llm_answer())
        self.entered = asyncio.Event()
        self.gate = asyncio.Event()
        self.cancelled = False

    def open(self) -> None:
        self.gate.set()

    async def generate(self, *, messages, temperature: float, max_output_tokens: int):  # noqa: ANN001
        self.calls += 1
        self.entered.set()
        try:
            await self.gate.wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return self.result


class RecordingRetrieval(FakeRetrievalService):
    def __init__(self) -> None:
        super().__init__(retrieval_result(hit()))
        self.users: list[User] = []

    async def retrieve(self, *, query: str, current_user: User, top_k: int | None = None):
        self.users.append(current_user)
        return await super().retrieve(query=query, current_user=current_user, top_k=top_k)


class Reader:
    """A client connection: connected for ``events`` polls, then gone."""

    def __init__(self, events: int | None = None) -> None:
        self.left = events

    async def is_disconnected(self) -> bool:
        await asyncio.sleep(0)
        if self.left is None:
            return False
        self.left -= 1
        return self.left < 0


def install(
    api_client: TestClient,
    session_factory: async_sessionmaker[AsyncSession],
    *,
    llm: FakeLLMProvider | None = None,
    retrieval: FakeRetrievalService | None = None,
    start: bool = True,
    settings: Settings | None = None,
) -> InlineChatJobs:
    service = GroundedAnswerService(
        settings=settings or make_settings(llm_stream_heartbeat_seconds=0.05),
        session_provider=session_factory,
        hybrid_retrieval_service=retrieval or FakeRetrievalService(retrieval_result(hit())),
        llm_provider_factory=lambda: llm or FakeLLMProvider(llm_answer()),
        token_counter=FakeCounter(),
        citation_repository=FakeCitationRepository(),
        citation_validation_service=FakeCitationValidationService(citations=(default_citation(),)),
    )
    return install_inline_chat_jobs(api_client, session_factory, service, start=start)


def parse_sse(text: str) -> list[tuple[str | None, str, dict[str, Any]]]:
    events = []
    for frame in [frame for frame in text.split("\n\n") if frame.strip()]:
        event_id, name, data = None, "", None
        for line in frame.splitlines():
            if line.startswith("id: "):
                event_id = line.removeprefix("id: ")
            elif line.startswith("event: "):
                name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data = json.loads(line.removeprefix("data: "))
        events.append((event_id, name, data))
    return events


async def collect(relay) -> list[tuple[str | None, str, dict[str, Any]]]:  # noqa: ANN001
    return parse_sse(b"".join([frame async for frame in relay]).decode("utf-8"))


async def stored(
    session_factory: async_sessionmaker[AsyncSession], message_id: uuid.UUID
) -> ChatMessage:
    async with session_factory() as session:
        message = await session.get(ChatMessage, message_id)
        assert message is not None
        return message


async def audit_actions(session_factory: async_sessionmaker[AsyncSession], action: str) -> list:
    async with session_factory() as session:
        return list(await session.scalars(select(AuditLog).where(AuditLog.action == action)))


def structure(segments: list[dict[str, Any]] | None) -> list[tuple]:
    return [
        (s["kind"], tuple(s["citation_ids"]), s.get("break_after", "none")) for s in segments or []
    ]


def test_client_leaving_mid_stream_does_not_stop_the_answer(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    left_chat = create_session(async_session_factory_for_tests, owner=owner)
    stayed_chat = create_session(async_session_factory_for_tests, owner=owner)
    llm = GatedLLM()
    jobs = install(api_client, async_session_factory_for_tests, llm=llm)

    async def scenario() -> tuple[list, list, uuid.UUID]:
        left = await jobs.service.submit(
            current_user=owner, session_id=left_chat.id, question=QUESTION
        )
        # The client reads the first event and leaves while the model is still working.
        partial = await collect(
            jobs.service.relay(
                request=Reader(events=1),
                current_user=owner,
                message_id=left.assistant_message_id,
                after=None,
                include_status=False,
            )
        )
        await asyncio.wait_for(llm.entered.wait(), timeout=10)
        llm.open()
        await asyncio.gather(*jobs.tasks)
        stayed = await jobs.service.submit(
            current_user=owner, session_id=stayed_chat.id, question=QUESTION
        )
        full = await collect(
            jobs.service.relay(
                request=Reader(),
                current_user=owner,
                message_id=stayed.assistant_message_id,
                after=None,
                include_status=True,
            )
        )
        await asyncio.gather(*jobs.tasks)
        return partial, full, left.assistant_message_id

    partial, full, left_id = run_async(scenario())

    assert [name for _, name, _ in partial] == ["stream.started"]
    left_answer = run_async(stored(async_session_factory_for_tests, left_id))
    assert left_answer.status == "COMPLETED"
    completed = full[-1][2]
    assert full[-1][1] == "message.completed"
    assert left_answer.grounding_status == completed["grounding_status"]
    assert structure(left_answer.segments) == structure(completed["segments"])
    assert structure(left_answer.segments)  # an answered one, with segments


def test_resuming_after_an_event_id_loses_and_repeats_nothing(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    install(api_client, async_session_factory_for_tests)
    headers = make_auth_headers(owner)

    response = api_client.post(
        f"/api/v1/chat/sessions/{chat.id}/messages/stream?include_status=true",
        headers=headers,
        json={"content": QUESTION},
    )
    events = [e for e in parse_sse(response.text) if e[1] != "heartbeat"]
    names = [name for _, name, _ in events]
    assert names == [
        "stream.started",
        "status",
        "status",
        "message.delta",
        "citations.ready",
        "status",
        "message.completed",
    ]
    assert [data["status"] for _, name, data in events if name == "status"] == [
        "PENDING",
        "STREAMING",
        "COMPLETED",
    ]
    ids = [event_id for event_id, _, _ in events]
    assert all(ids) and len(set(ids)) == len(ids)
    message_id = events[0][2]["message_id"]

    by_header = api_client.get(
        f"/api/v1/chat/messages/{message_id}/events",
        headers={**headers, "Last-Event-ID": ids[1]},
    )
    by_query = api_client.get(
        f"/api/v1/chat/messages/{message_id}/events?after={ids[3]}", headers=headers
    )

    assert by_header.status_code == by_query.status_code == 200
    assert [e[:2] for e in parse_sse(by_header.text)] == [e[:2] for e in events[2:]]
    assert [e[:2] for e in parse_sse(by_query.text)] == [e[:2] for e in events[4:]]
    assert parse_sse(by_query.text)[-1][2] == events[-1][2]


def test_expired_events_give_a_snapshot_from_the_database(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    jobs = install(api_client, async_session_factory_for_tests)
    headers = make_auth_headers(owner)
    response = api_client.post(
        f"/api/v1/chat/sessions/{chat.id}/messages/stream",
        headers=headers,
        json={"content": QUESTION},
    )
    message_id = parse_sse(response.text)[0][2]["message_id"]

    async def expire() -> None:
        async with jobs.redis() as redis:
            await redis.delete(stream_key(message_id))  # what the TTL does after an hour

    run_async(expire())
    resumed = api_client.get(f"/api/v1/chat/messages/{message_id}/events", headers=headers)

    events = parse_sse(resumed.text)
    assert [name for _, name, _ in events] == ["snapshot"]
    snapshot = events[0][2]
    answer = run_async(stored(async_session_factory_for_tests, uuid.UUID(message_id)))
    assert snapshot["session_id"] == str(chat.id)
    assert snapshot["message"]["id"] == message_id
    assert snapshot["message"]["status"] == "COMPLETED"
    assert snapshot["message"]["content"] == answer.content
    assert structure(snapshot["message"]["segments"]) == structure(answer.segments)


def test_other_users_get_404_for_events_cancel_and_the_session(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    jobs = install(api_client, async_session_factory_for_tests, start=False)
    submitted = run_async(
        jobs.service.submit(current_user=owner, session_id=chat.id, question=QUESTION)
    )
    message_id = submitted.assistant_message_id

    for other in (make_user(role=UserRole.STAFF), make_user(role=UserRole.ADMIN)):
        headers = make_auth_headers(other)
        events = api_client.get(f"/api/v1/chat/messages/{message_id}/events", headers=headers)
        cancel = api_client.post(f"/api/v1/chat/messages/{message_id}/cancel", headers=headers)
        session = api_client.get(f"/api/v1/chat/sessions/{chat.id}", headers=headers)
        assert (events.status_code, cancel.status_code, session.status_code) == (404, 404, 404)
        assert events.json()["error"]["code"] == "CHAT_MESSAGE_NOT_FOUND"
        assert cancel.json()["error"]["code"] == "CHAT_MESSAGE_NOT_FOUND"
        assert session.json()["error"]["code"] == "CHAT_SESSION_NOT_FOUND"
        active = api_client.get("/api/v1/chat/active", headers=headers)
        assert active.json()["data"] == []
    # An unknown id answers the same.
    unknown = api_client.get(
        f"/api/v1/chat/messages/{uuid.uuid4()}/events", headers=make_auth_headers(owner)
    )
    assert unknown.status_code == 404
    assert run_async(stored(async_session_factory_for_tests, message_id)).status == "PENDING"


def test_a_second_question_while_one_runs_is_409(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    first_chat = create_session(async_session_factory_for_tests, owner=owner)
    second_chat = create_session(async_session_factory_for_tests, owner=owner)
    jobs = install(api_client, async_session_factory_for_tests, start=False)
    submitted = run_async(
        jobs.service.submit(current_user=owner, session_id=first_chat.id, question=QUESTION)
    )
    headers = make_auth_headers(owner)

    second = api_client.post(
        f"/api/v1/chat/sessions/{second_chat.id}/messages/stream",
        headers=headers,
        json={"content": QUESTION},
    )
    active = api_client.get("/api/v1/chat/active", headers=headers)
    detail = api_client.get(f"/api/v1/chat/sessions/{first_chat.id}", headers=headers)

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CHAT_GENERATION_IN_PROGRESS"
    assert second.json()["error"]["message"]
    assert active.json()["data"] == [
        {
            "message_id": str(submitted.assistant_message_id),
            "session_id": str(first_chat.id),
            "status": "PENDING",
            "created_at": active.json()["data"][0]["created_at"],
        }
    ]
    messages = detail.json()["data"]["messages"]
    assert [(m["role"], m["status"], m["content"] == "") for m in messages] == [
        ("USER", "PENDING", False),
        ("ASSISTANT", "PENDING", True),
    ]

    async def count(session_id: uuid.UUID) -> int:
        async with async_session_factory_for_tests() as session:
            statement = select(func.count()).select_from(ChatMessage)
            return await session.scalar(statement.where(ChatMessage.session_id == session_id))

    assert run_async(count(second_chat.id)) == 0


def test_cancel_stops_the_worker_at_its_next_safe_point(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    llm = GatedLLM()
    jobs = install(api_client, async_session_factory_for_tests, llm=llm)

    async def scenario() -> tuple[str, str | None, list]:
        submitted = await jobs.service.submit(
            current_user=owner, session_id=chat.id, question=QUESTION
        )
        await asyncio.wait_for(llm.entered.wait(), timeout=10)
        cancelled = await jobs.service.cancel(
            current_user=owner, message_id=submitted.assistant_message_id
        )
        final = await asyncio.wait_for(jobs.tasks[0], timeout=10)
        events = await collect(
            jobs.service.relay(
                request=Reader(),
                current_user=owner,
                message_id=submitted.assistant_message_id,
                after=None,
                include_status=True,
            )
        )
        return cancelled.status, final, events

    status, final, events = run_async(scenario())

    assert status == final == "CANCELLED"
    assert llm.cancelled is True
    assert [name for _, name, _ in events][-2:] == ["status", "stream.cancelled"]
    assert "message.completed" not in [name for _, name, _ in events]
    message_id = events[0][2]["message_id"]
    answer = run_async(stored(async_session_factory_for_tests, uuid.UUID(message_id)))
    assert (answer.status, answer.content) == ("CANCELLED", "")
    # Idempotent: a second cancel changes nothing and records nothing.
    again = api_client.post(
        f"/api/v1/chat/messages/{message_id}/cancel", headers=make_auth_headers(owner)
    )
    assert again.status_code == 200
    assert again.json()["data"]["status"] == "CANCELLED"
    audits = run_async(audit_actions(async_session_factory_for_tests, "CHAT_GENERATION_CANCELLED"))
    assert [(a.user_id, str(a.entity_id)) for a in audits] == [(owner.id, message_id)]


def test_a_worker_that_died_mid_answer_fails_it_when_it_restarts(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    llm = GatedLLM()
    jobs = install(api_client, async_session_factory_for_tests, llm=llm)

    async def scenario() -> tuple[uuid.UUID, dict[str, int], list, str | None]:
        submitted = await jobs.service.submit(
            current_user=owner, session_id=chat.id, question=QUESTION
        )
        await asyncio.wait_for(llm.entered.wait(), timeout=10)
        jobs.tasks[0].cancel()  # the worker process dies: nothing runs on after this
        await asyncio.gather(jobs.tasks[0], return_exceptions=True)
        counts = await sweep_running_answers(
            settings=jobs.service.settings,
            session_provider=async_session_factory_for_tests,
            redis_factory=jobs.service.redis_factory,
        )
        events = await collect(
            jobs.service.relay(
                request=Reader(),
                current_user=owner,
                message_id=submitted.assistant_message_id,
                after=None,
                include_status=True,
            )
        )
        rerun = await jobs.job.run(submitted.assistant_message_id)  # a redelivered task
        return submitted.assistant_message_id, counts, events, rerun

    message_id, counts, events, rerun = run_async(scenario())

    assert counts == {"CHAT_GENERATION_INTERRUPTED": 1}
    answer = run_async(stored(async_session_factory_for_tests, message_id))
    assert (answer.status, answer.error_code) == ("FAILED", "CHAT_GENERATION_INTERRUPTED")
    assert events[-1][1] == "stream.error"
    assert events[-1][2]["code"] == "CHAT_GENERATION_INTERRUPTED"
    assert rerun is None and llm.calls == 1
    audits = run_async(audit_actions(async_session_factory_for_tests, "CHAT_GENERATION_FAILED"))
    assert [(a.user_id, a.error_code) for a in audits] == [
        (owner.id, "CHAT_GENERATION_INTERRUPTED")
    ]


def test_the_job_reads_permissions_when_it_starts_and_fails_a_locked_account(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_department: Callable[..., Department],
) -> None:
    moved = make_user(role=UserRole.STAFF)
    locked = make_user(role=UserRole.STAFF)
    new_department = make_department()
    moved_chat = create_session(async_session_factory_for_tests, owner=moved)
    locked_chat = create_session(async_session_factory_for_tests, owner=locked)
    retrieval = RecordingRetrieval()
    jobs = install(api_client, async_session_factory_for_tests, retrieval=retrieval, start=False)

    async def scenario() -> tuple[str | None, str | None]:
        moved_answer = await jobs.service.submit(
            current_user=moved, session_id=moved_chat.id, question=QUESTION
        )
        locked_answer = await jobs.service.submit(
            current_user=locked, session_id=locked_chat.id, question=QUESTION
        )
        # Between the question and the job: one account changes department and role, the
        # other is locked.
        async with async_session_factory_for_tests() as session:
            await session.execute(
                update(User)
                .where(User.id == moved.id)
                .values(department_id=new_department.id, role=UserRole.MANAGER)
            )
            await session.execute(update(User).where(User.id == locked.id).values(is_active=False))
            await session.commit()
        return (
            await jobs.job.run(moved_answer.assistant_message_id),
            await jobs.job.run(locked_answer.assistant_message_id),
        )

    moved_status, locked_status = run_async(scenario())

    assert moved_status == "COMPLETED"
    assert {(u.id, u.department_id, u.role) for u in retrieval.users} == {
        (moved.id, new_department.id, UserRole.MANAGER)
    }
    assert locked_status == "FAILED"

    async def locked_answer() -> ChatMessage:
        async with async_session_factory_for_tests() as session:
            return await session.scalar(
                select(ChatMessage)
                .join(ChatSession, ChatSession.id == ChatMessage.session_id)
                .where(ChatSession.user_id == locked.id, ChatMessage.role == "ASSISTANT")
            )

    answer = run_async(locked_answer())
    assert (answer.status, answer.error_code) == ("FAILED", "CHAT_USER_INACTIVE")


def test_suggestions_are_in_message_completed_and_the_snapshot_as_in_the_history(
    api_client: TestClient,
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
    make_user: Callable[..., User],
    make_auth_headers: Callable[[User], dict[str, str]],
) -> None:
    """T10: a refusal's options, with the same fields everywhere; the snapshot, like the history,
    checks each option's document again. Invented documents."""
    owner = make_user(role=UserRole.STAFF)
    other = make_user(role=UserRole.ADMIN)

    async def seed() -> tuple[Document, Document]:
        async with async_session_factory_for_tests() as session:
            return (
                await create_document(
                    session, "t10-library", uploader=other, title="Nội quy thư viện",
                    access_scope=DocumentAccessScope.ORGANIZATION,
                ),
                await create_document(
                    session, "t10-parking", uploader=other, title="Quy định gửi xe",
                    access_scope=DocumentAccessScope.ORGANIZATION,
                ),
            )  # fmt: skip

    library, parking = run_async(seed())
    hits = tuple(
        replace(
            hit(text), chunk_id=uuid.UUID(int=900 + n), document_id=d.id, document_title=d.title
        )
        for n, (d, text) in enumerate(
            (
                (library, "Điều 4. Gia hạn thẻ\nThẻ được gia hạn mỗi năm."),
                (parking, "3. Thẻ gửi xe\nMỗi người một thẻ."),
                (library, "Điều 5. Mất thẻ\nBáo thủ thư trong ngày."),
            )
        )
    )
    settings = make_settings(
        llm_stream_heartbeat_seconds=0.05,
        rag_answer_mode="simple",
        rag_clarify_suggestions_enabled=True,
    )
    jobs = install(
        api_client,
        async_session_factory_for_tests,
        settings=settings,
        llm=FakeLLMProvider(llm_answer(settings.llm_no_answer_sentinel)),
        retrieval=FakeRetrievalService(
            HybridRetrievalResult(
                hits=hits, hit_count=3, requested_top_k=3, semantic_candidate_count=3,
                keyword_candidate_count=0, fused_candidate_count=3, rrf_k=60,
                semantic_weight=1.0, keyword_weight=1.0,
            )
        ),
    )  # fmt: skip
    chat = create_session(async_session_factory_for_tests, owner=owner)
    headers = make_auth_headers(owner)
    message_id = parse_sse(
        api_client.post(
            f"/api/v1/chat/sessions/{chat.id}/messages/stream",
            headers=headers,
            json={"content": "Thẻ thư viện?"},
        ).text
    )[0][2]["message_id"]
    events_url = f"/api/v1/chat/messages/{message_id}/events"

    expected = [
        {"label": label, "document_title": title, "question": f"Thẻ thư viện: {label}"}
        for label, title in (
            ("Gia hạn thẻ", "Nội quy thư viện"),
            ("Thẻ gửi xe", "Quy định gửi xe"),
            ("Mất thẻ", "Nội quy thư viện"),
        )
    ]
    completed = next(
        data
        for _, name, data in parse_sse(api_client.get(events_url, headers=headers).text)
        if name == "message.completed"
    )
    assert completed["grounding_status"] == "NO_ANSWER"
    assert completed["suggestions"] == expected
    history = api_client.get(f"/api/v1/chat/sessions/{chat.id}", headers=headers).json()
    answer = next(m for m in history["data"]["messages"] if m["role"] == "ASSISTANT")
    assert answer["suggestions"] == expected

    async def expire() -> None:
        async with jobs.redis() as redis:
            await redis.delete(stream_key(message_id))

    def snapshot_suggestions() -> object:
        events = parse_sse(api_client.get(events_url, headers=headers).text)
        assert [name for _, name, _ in events] == ["snapshot"]
        return events[0][2]["message"]["suggestions"]

    run_async(expire())
    assert snapshot_suggestions() == expected

    async def make_parking_private() -> None:
        async with async_session_factory_for_tests() as session:
            document = await session.get(Document, parking.id)
            document.access_scope = DocumentAccessScope.PRIVATE
            await session.commit()

    run_async(make_parking_private())
    assert snapshot_suggestions() == [expected[0], expected[2]]
