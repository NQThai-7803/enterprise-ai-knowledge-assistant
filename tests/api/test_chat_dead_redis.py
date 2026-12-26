"""A question asked while Redis is dead ends with CHAT_GENERATION_ENQUEUE_FAILED, and soon.

Redis holds the answer's events and the queue. It may refuse the connection (its process is gone)
or accept it and never answer (a paused container). Real PostgreSQL; Redis where a test says so.
"""

from __future__ import annotations

import asyncio
import socket
import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import closing

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.models import User, UserRole
from app.services import enqueue as enqueue_module
from app.services.chat_generation_service import ChatGenerationService, SubmittedMessage
from tests.api.test_chat_background_jobs import QUESTION, Reader, collect, stored
from tests.api.test_chat_streaming import create_session, make_settings, run_async

pytestmark = [pytest.mark.integration, pytest.mark.streaming_chat_integration]

ENQUEUE_FAILED = "CHAT_GENERATION_ENQUEUE_FAILED"
GIVE_UP_SECONDS = 15  # far above what a request may take: only a test that hangs gets there
Factory = async_sessionmaker[AsyncSession]


@pytest.fixture(params=["refused", "silent"])
def dead_redis_url(request: pytest.FixtureRequest) -> Iterator[str]:
    with closing(socket.socket()) as server:
        server.bind(("127.0.0.1", 0))
        if request.param == "silent":
            server.listen()  # the kernel accepts; nobody reads
        yield f"redis://127.0.0.1:{server.getsockname()[1]}/0"


def make_service(
    factory: Factory, *, redis_url: str, enqueue: Callable[[uuid.UUID], bool]
) -> ChatGenerationService:
    return ChatGenerationService(
        settings=make_settings(llm_stream_heartbeat_seconds=0.05),
        session_provider=factory,
        redis_factory=lambda: Redis.from_url(redis_url, decode_responses=True),
        enqueue=enqueue,
    )


async def ask(
    service: ChatGenerationService, *, owner: User, session_id: uuid.UUID
) -> SubmittedMessage:
    return await asyncio.wait_for(
        service.submit(current_user=owner, session_id=session_id, question=QUESTION),
        timeout=GIVE_UP_SECONDS,
    )


async def read(service: ChatGenerationService, *, owner: User, message_id: uuid.UUID) -> list:
    relay = service.relay(
        request=Reader(),
        current_user=owner,
        message_id=message_id,
        after=None,
        include_status=True,
    )
    return await asyncio.wait_for(collect(relay), timeout=GIVE_UP_SECONDS)


def test_a_dead_redis_fails_the_answer_and_says_why(
    async_session_factory_for_tests: Factory,
    make_user: Callable[..., User],
    dead_redis_url: str,
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    queued: list[uuid.UUID] = []
    service = make_service(
        async_session_factory_for_tests,
        redis_url=dead_redis_url,
        enqueue=lambda message_id: queued.append(message_id) or True,
    )

    async def scenario() -> tuple[SubmittedMessage, list, list]:
        submitted = await ask(service, owner=owner, session_id=chat.id)
        events = await read(service, owner=owner, message_id=submitted.assistant_message_id)
        return submitted, events, await service.list_active(current_user=owner)

    submitted, events, active = run_async(scenario())

    assert queued == []  # an answer without its first events is not given to the worker
    [(_, name, data)] = events
    assert name == "snapshot"
    assert (data["message"]["status"], data["message"]["error_code"]) == ("FAILED", ENQUEUE_FAILED)
    for message_id in (submitted.user_message_id, submitted.assistant_message_id):
        message = run_async(stored(async_session_factory_for_tests, message_id))
        assert message.status == "FAILED"
    assert active == []  # the owner may ask again at once


def test_a_queue_that_refuses_the_job_fails_the_answer_through_its_events(
    async_session_factory_for_tests: Factory, make_user: Callable[..., User]
) -> None:
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    service = make_service(
        async_session_factory_for_tests,
        redis_url=get_settings().redis_url,
        enqueue=lambda message_id: False,
    )

    async def scenario() -> list:
        submitted = await ask(service, owner=owner, session_id=chat.id)
        return await read(service, owner=owner, message_id=submitted.assistant_message_id)

    events = run_async(scenario())

    assert [name for _, name, _ in events] == ["stream.started", "status", "status", "stream.error"]
    assert (events[2][2]["status"], events[2][2]["error_code"]) == ("FAILED", ENQUEUE_FAILED)
    assert events[3][2]["code"] == ENQUEUE_FAILED


def test_the_api_goes_on_while_a_question_is_queued(
    async_session_factory_for_tests: Factory, make_user: Callable[..., User]
) -> None:
    """Celery publishes synchronously: on the event loop, one slow publish stops every request."""
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    another_request_ran = threading.Event()
    service = make_service(
        async_session_factory_for_tests,
        redis_url=get_settings().redis_url,
        enqueue=lambda message_id: another_request_ran.wait(timeout=2),
    )

    async def scenario() -> uuid.UUID:
        asyncio.get_running_loop().call_later(0.1, another_request_ran.set)
        return (await ask(service, owner=owner, session_id=chat.id)).assistant_message_id

    answer = run_async(stored(async_session_factory_for_tests, run_async(scenario())))
    assert (answer.status, answer.error_code) == ("PENDING", None)


def test_a_publish_that_hangs_fails_the_answer_in_time(
    async_session_factory_for_tests: Factory,
    make_user: Callable[..., User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(enqueue_module, "ENQUEUE_TIMEOUT_SECONDS", 0.1)
    owner = make_user(role=UserRole.STAFF)
    chat = create_session(async_session_factory_for_tests, owner=owner)
    answered = threading.Event()
    service = make_service(
        async_session_factory_for_tests,
        redis_url=get_settings().redis_url,
        enqueue=lambda message_id: answered.wait(timeout=5) or True,
    )

    async def scenario() -> list:
        submitted = await ask(service, owner=owner, session_id=chat.id)
        answered.set()
        return await read(service, owner=owner, message_id=submitted.assistant_message_id)

    events = run_async(scenario())

    assert events[-1][1] == "stream.error"
    assert events[-1][2]["code"] == ENQUEUE_FAILED
