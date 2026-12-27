"""BR-17 (ADR 0006): answers of the streaming endpoint run as a job, apart from the connection.

The API stores the question and an empty answer row as PENDING, commits, enqueues the job and
relays the answer's events from its Redis Stream. A client that leaves only stops reading; the
job (``ChatGenerationJob``, on the ``chat`` Celery queue) still finishes and stores the answer.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID, uuid4

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.audit.events import AuditEventType, AuditTargetType
from app.chat.event_stream import (
    SNAPSHOT_EVENT,
    STATUS_EVENT,
    TERMINAL_EVENTS,
    StreamRedis,
    append_event,
    read_events,
    stream_key,
)
from app.chat.sse import encode_sse
from app.core.config import Settings
from app.core.exceptions import (
    ApplicationError,
    ChatGenerationInProgressError,
    ChatMessageNotFoundError,
    ChatSessionNotFoundError,
)
from app.models import ChatMessage, ChatMessageRole, ChatMessageStatus, ChatSession, User
from app.models.enums import RUNNING_CHAT_MESSAGE_STATUSES
from app.repositories import (
    chat_message_repository,
    chat_session_repository,
    document_repository,
    message_citation_repository,
)
from app.schemas.chat import (
    ActiveChatMessage,
    ChatAnswerResponse,
    ChatMessageRead,
    ChatMessageStatusRead,
    suggestion_document_ids,
)
from app.services.audit_service import AuditContext, AuditService
from app.services.chat_message_service import normalize_message_content
from app.services.chat_stream_service import (
    completed_payload,
    safe_error_payload,
    selected_model,
)
from app.services.enqueue import enqueue_in_thread
from app.services.grounded_answer_service import GroundedAnswerService, check_question_length

logger = logging.getLogger(__name__)

CHAT_GENERATION_CANCELLED = "CHAT_GENERATION_CANCELLED"
CHAT_GENERATION_EXPIRED = "CHAT_GENERATION_EXPIRED"
CHAT_GENERATION_FAILED = "CHAT_GENERATION_FAILED"
CHAT_GENERATION_INTERRUPTED = "CHAT_GENERATION_INTERRUPTED"
CHAT_GENERATION_TIMEOUT = "CHAT_GENERATION_TIMEOUT"
CHAT_GENERATION_ENQUEUE_FAILED = "CHAT_GENERATION_ENQUEUE_FAILED"
CHAT_USER_INACTIVE = "CHAT_USER_INACTIVE"

FAILURE_MESSAGES = {
    CHAT_GENERATION_EXPIRED: "The answer did not start in time.",
    CHAT_GENERATION_FAILED: "The answer could not be generated.",
    CHAT_GENERATION_INTERRUPTED: "The answer was interrupted.",
    CHAT_GENERATION_TIMEOUT: "The answer took too long and was stopped.",
    CHAT_GENERATION_ENQUEUE_FAILED: "The answer could not be queued.",
    CHAT_USER_INACTIVE: "The account is not active.",
}
# A STREAMING answer whose worker vanished without restarting is failed this long after its
# timeout, so its owner is not refused new questions for ever.
STALE_STREAMING_GRACE_SECONDS = 60
# An answer's status is committed before its last events are written: a reader that sees the
# end in the database waits this long for them before it falls back to the snapshot.
END_EVENTS_GRACE_SECONDS = 5.0
# A request waits this long for a Redis that does not answer, then goes on without the events.
EVENTS_TIMEOUT_SECONDS = 3.0
_REDIS_IS_DEAD = (RedisError, OSError)  # a TimeoutError is an OSError
_RUNNING = frozenset(status.value for status in RUNNING_CHAT_MESSAGE_STATUSES)
# The job keeps waiting on these: COMPLETED is its own last step committing, just before it ends.
_CONTINUE = frozenset({ChatMessageStatus.STREAMING.value, ChatMessageStatus.COMPLETED.value})


class RedisClient(StreamRedis, Protocol):
    async def __aenter__(self) -> RedisClient: ...

    async def __aexit__(self, *args: object) -> None: ...


RedisFactory = Callable[[], RedisClient]
SessionProvider = async_sessionmaker[AsyncSession]


@dataclass(frozen=True, slots=True)
class SubmittedMessage:
    session_id: UUID
    user_message_id: UUID
    assistant_message_id: UUID


class DisconnectAware(Protocol):
    async def is_disconnected(self) -> bool: ...


def _now() -> datetime:
    return datetime.now(UTC)


def _is_stale(message: ChatMessage, *, now: datetime, timeout_seconds: float) -> bool:
    if message.status == ChatMessageStatus.PENDING.value:
        return message.created_at < now - timedelta(seconds=timeout_seconds)
    started = message.started_at or message.created_at
    grace = timeout_seconds + STALE_STREAMING_GRACE_SECONDS
    return started < now - timedelta(seconds=grace)


def _stale_code(message: ChatMessage) -> str:
    if message.status == ChatMessageStatus.PENDING.value:
        return CHAT_GENERATION_EXPIRED
    return CHAT_GENERATION_INTERRUPTED


def _status_payload(
    message_id: UUID, status: str, error_code: str | None = None
) -> dict[str, object]:
    payload: dict[str, object] = {"message_id": str(message_id), "status": status}
    if error_code is not None:
        payload["error_code"] = error_code
    return payload


async def _mark_failed(
    session: AsyncSession,
    *,
    settings: Settings,
    answer: ChatMessage,
    code: str,
) -> None:
    """FAILED on an answer and its question, audited with the owner as actor (BR-11)."""
    answer.status = ChatMessageStatus.FAILED.value
    answer.error_code = code
    if answer.reply_to_message_id is not None:
        question = await session.get(ChatMessage, answer.reply_to_message_id)
        if question is not None:
            question.status = ChatMessageStatus.FAILED.value
    owner_id = await session.scalar(
        select(ChatSession.user_id).where(ChatSession.id == answer.session_id)
    )
    await AuditService(session, settings=settings).record_failure(
        event_type=AuditEventType.CHAT_GENERATION_FAILED,
        actor_user_id=owner_id,
        error_code=code,
        target_type=AuditTargetType.CHAT_MESSAGE,
        target_id=answer.id,
    )


async def _emit_failed(
    redis: StreamRedis,
    *,
    settings: Settings,
    message_id: UUID,
    code: str,
    message: str | None = None,
) -> None:
    ttl = settings.chat_event_stream_ttl_seconds
    status = ChatMessageStatus.FAILED.value
    await append_event(
        redis, message_id, STATUS_EVENT, _status_payload(message_id, status, code), ttl_seconds=ttl
    )
    error = safe_error_payload(code=code, message=message or FAILURE_MESSAGES[code])
    await append_event(redis, message_id, "stream.error", error, ttl_seconds=ttl)


class ChatGenerationService:
    """The API side: submit, relay events, cancel, list running answers, snapshots."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_provider: SessionProvider,
        redis_factory: RedisFactory,
        enqueue: Callable[[UUID], bool],
    ) -> None:
        self.settings = settings
        self.session_provider = session_provider
        self.redis_factory = redis_factory
        self.enqueue = enqueue

    @property
    def _running_ttl(self) -> int:
        # Long enough to wait in the queue and run; cut to the TTL when the answer ends.
        timeout = int(self.settings.chat_generation_timeout_seconds)
        return (
            2 * timeout
            + STALE_STREAMING_GRACE_SECONDS
            + self.settings.chat_event_stream_ttl_seconds
        )

    async def submit(
        self,
        *,
        current_user: User,
        session_id: UUID,
        question: str,
        audit_context: AuditContext | None = None,
    ) -> SubmittedMessage:
        question = normalize_message_content(
            question, max_characters=self.settings.chat_message_max_characters
        )
        check_question_length(question, settings=self.settings)  # SEC06-F2: 422, nothing stored
        async with self.session_provider() as session:
            try:
                # One running answer per user: decided under the user's row lock.
                await session.execute(
                    select(User.id).where(User.id == current_user.id).with_for_update()
                )
                chat_session = await chat_session_repository.get_owned_by_id_for_update(
                    session, session_id=session_id, owner_user_id=current_user.id
                )
                if chat_session is None:
                    raise ChatSessionNotFoundError()
                expired, running = await self._expire_stale(session, owner_user_id=current_user.id)
                if running:
                    await session.commit()
                    await self._emit_expired(expired)
                    raise ChatGenerationInProgressError()
                created_at = _now()
                user_message = await chat_message_repository.create(
                    session,
                    chat_session=chat_session,
                    role=ChatMessageRole.USER,
                    content=question,
                    retrieval_query=None,
                    response_time_ms=None,
                    prompt_tokens=None,
                    completion_tokens=None,
                    created_at=created_at,
                )
                user_message.status = ChatMessageStatus.PENDING.value
                await session.flush()
                answer = await chat_message_repository.create(
                    session,
                    chat_session=chat_session,
                    role=ChatMessageRole.ASSISTANT,
                    content="",
                    retrieval_query=None,
                    response_time_ms=None,
                    prompt_tokens=None,
                    completion_tokens=None,
                    created_at=created_at + timedelta(microseconds=1),
                )
                answer.status = ChatMessageStatus.PENDING.value
                answer.reply_to_message_id = user_message.id
                await chat_session_repository.touch_updated_at(chat_session, updated_at=created_at)
                await session.flush()
                await AuditService(session, settings=self.settings).record_success(
                    actor_user_id=current_user.id,
                    event_type=AuditEventType.CHAT_QUESTION_SUBMITTED,
                    target_type=AuditTargetType.CHAT_MESSAGE,
                    target_id=user_message.id,
                    context=audit_context,
                )
                await session.commit()
            except ChatGenerationInProgressError:
                raise
            except Exception:
                await session.rollback()
                raise
        await self._emit_expired(expired)
        submitted = SubmittedMessage(
            session_id=session_id,
            user_message_id=user_message.id,
            assistant_message_id=answer.id,
        )
        started = queued = False
        try:
            async with asyncio.timeout(EVENTS_TIMEOUT_SECONDS), self.redis_factory() as redis:
                await append_event(
                    redis,
                    answer.id,
                    "stream.started",
                    {
                        "request_id": uuid4().hex,
                        "session_id": str(session_id),
                        "message_id": str(answer.id),
                        "user_message_id": str(user_message.id),
                        "provider": self.settings.llm_provider,
                        "model": selected_model(self.settings),
                        "strategy": "buffer_after_validation",
                    },
                    ttl_seconds=self._running_ttl,
                )
                await append_event(
                    redis,
                    answer.id,
                    STATUS_EVENT,
                    _status_payload(answer.id, ChatMessageStatus.PENDING.value),
                    ttl_seconds=self._running_ttl,
                )
            started = True
            queued = await enqueue_in_thread(self.enqueue, answer.id)
        except _REDIS_IS_DEAD as exc:
            logger.warning(
                "Chat generation was not queued.",
                extra={"message_id": str(answer.id), "error_type": exc.__class__.__name__},
            )
        if not queued:
            await self._fail_if_running(answer.id, CHAT_GENERATION_ENQUEUE_FAILED, emit=started)
        return submitted

    async def ensure_owned(self, *, current_user: User, message_id: UUID) -> None:
        async with self.session_provider() as session:
            answer = await chat_message_repository.get_owned_assistant_message(
                session, message_id=message_id, owner_user_id=current_user.id
            )
        if answer is None:
            raise ChatMessageNotFoundError()

    async def relay(
        self,
        *,
        request: DisconnectAware,
        current_user: User,
        message_id: UUID,
        after: str | None,
        include_status: bool,
    ) -> AsyncIterator[bytes]:
        """SSE of the answer's events after ``after``; a ``snapshot`` once they are gone."""
        block_ms = int(self.settings.llm_stream_heartbeat_seconds * 1000)
        last = after or "0-0"
        loop = asyncio.get_running_loop()
        end_deadline: float | None = None
        async with self.redis_factory() as redis:
            while True:
                if await request.is_disconnected():
                    return
                if not await self._has_events(redis, message_id):
                    yield await self._snapshot_event(
                        current_user=current_user, message_id=message_id
                    )
                    return
                wait_ms = block_ms
                if end_deadline is not None:
                    wait_ms = max(1, min(block_ms, int((end_deadline - loop.time()) * 1000)))
                entries = await read_events(redis, message_id, after=last, block_ms=wait_ms)
                if not entries:
                    status = await self._refresh_status(message_id)
                    if status in _RUNNING:
                        yield encode_sse(event="heartbeat", data={})
                        continue
                    # Ended: the client already read the last event, or the job is writing
                    # its last events right after the commit; wait a little for those.
                    if end_deadline is None and not await _read_to_the_end(redis, message_id, last):
                        end_deadline = loop.time() + END_EVENTS_GRACE_SECONDS
                        continue
                    if end_deadline is not None and loop.time() < end_deadline:
                        continue
                    yield await self._snapshot_event(
                        current_user=current_user, message_id=message_id
                    )
                    return
                for entry_id, event, data in entries:
                    last = entry_id
                    if event == STATUS_EVENT and not include_status:
                        continue
                    yield encode_sse(event=event, data=data, event_id=entry_id)
                    if event in TERMINAL_EVENTS:
                        return

    async def cancel(
        self,
        *,
        current_user: User,
        message_id: UUID,
        audit_context: AuditContext | None = None,
    ) -> ChatMessageStatusRead:
        async with self.session_provider() as session:
            answer = await chat_message_repository.get_owned_assistant_message(
                session, message_id=message_id, owner_user_id=current_user.id, for_update=True
            )
            if answer is None:
                raise ChatMessageNotFoundError()
            result = ChatMessageStatusRead(
                message_id=answer.id,
                session_id=answer.session_id,
                status=answer.status,
                error_code=answer.error_code,
            )
            if answer.status not in _RUNNING:
                return result  # idempotent: an answer that ended stays as it is
            answer.status = ChatMessageStatus.CANCELLED.value
            if answer.reply_to_message_id is not None:
                question = await session.get(ChatMessage, answer.reply_to_message_id)
                if question is not None:
                    question.status = ChatMessageStatus.CANCELLED.value
            await AuditService(session, settings=self.settings).record_success(
                actor_user_id=current_user.id,
                event_type=AuditEventType.CHAT_GENERATION_CANCELLED,
                target_type=AuditTargetType.CHAT_MESSAGE,
                target_id=answer.id,
                context=audit_context,
            )
            await session.commit()
        ttl = self.settings.chat_event_stream_ttl_seconds
        async with self.redis_factory() as redis:
            status = ChatMessageStatus.CANCELLED.value
            await append_event(
                redis,
                message_id,
                STATUS_EVENT,
                _status_payload(message_id, status),
                ttl_seconds=ttl,
            )
            await append_event(
                redis,
                message_id,
                "stream.cancelled",
                safe_error_payload(
                    code=CHAT_GENERATION_CANCELLED, message="The answer was cancelled."
                ),
                ttl_seconds=ttl,
            )
        return result.model_copy(update={"status": ChatMessageStatus.CANCELLED.value})

    async def list_active(self, *, current_user: User) -> list[ActiveChatMessage]:
        async with self.session_provider() as session:
            expired, running = await self._expire_stale(session, owner_user_id=current_user.id)
            await session.commit()
        await self._emit_expired(expired)
        return [
            ActiveChatMessage(
                message_id=answer.id,
                session_id=answer.session_id,
                status=answer.status,
                created_at=answer.created_at,
            )
            for answer in running
        ]

    async def snapshot(self, *, current_user: User, message_id: UUID) -> dict[str, Any]:
        async with self.session_provider() as session:
            answer = await chat_message_repository.get_owned_assistant_message(
                session, message_id=message_id, owner_user_id=current_user.id
            )
            if answer is None:
                raise ChatMessageNotFoundError()
            citations = await message_citation_repository.list_by_message_ids(
                session, message_ids=(answer.id,), current_user=current_user
            )
            readable_titles = await document_repository.accessible_titles_by_id(
                session,
                document_ids=suggestion_document_ids(answer.suggestions),
                current_user=current_user,
            )
        message = ChatMessageRead.from_message(
            answer, citations=citations, readable_titles=readable_titles
        )
        return {"session_id": str(answer.session_id), "message": message.model_dump(mode="json")}

    async def _has_events(self, redis: StreamRedis, message_id: UUID) -> bool:
        """Also False when Redis is dead: the database still knows how the answer ended."""
        try:
            async with asyncio.timeout(EVENTS_TIMEOUT_SECONDS):
                return bool(await redis.exists(stream_key(message_id)))
        except _REDIS_IS_DEAD:
            return False

    async def _snapshot_event(self, *, current_user: User, message_id: UUID) -> bytes:
        data = await self.snapshot(current_user=current_user, message_id=message_id)
        return encode_sse(event=SNAPSHOT_EVENT, data=data)

    async def _refresh_status(self, message_id: UUID) -> str | None:
        """The answer's status, after failing it if it went stale (its worker vanished)."""
        async with self.session_provider() as session:
            answer = await session.get(ChatMessage, message_id)
        if answer is None:
            return None
        timeout = self.settings.chat_generation_timeout_seconds
        if answer.status in _RUNNING and _is_stale(answer, now=_now(), timeout_seconds=timeout):
            await self._fail_if_running(message_id, _stale_code(answer))
            return ChatMessageStatus.FAILED.value
        return answer.status

    async def _expire_stale(
        self, session: AsyncSession, *, owner_user_id: UUID
    ) -> tuple[list[tuple[UUID, str]], list[ChatMessage]]:
        now = _now()
        timeout = self.settings.chat_generation_timeout_seconds
        expired, running = [], []
        for answer in await chat_message_repository.list_running_owned_answers(
            session, owner_user_id=owner_user_id
        ):
            if not _is_stale(answer, now=now, timeout_seconds=timeout):
                running.append(answer)
                continue
            code = _stale_code(answer)
            await _mark_failed(session, settings=self.settings, answer=answer, code=code)
            expired.append((answer.id, code))
        return expired, running

    async def _emit_expired(self, expired: list[tuple[UUID, str]]) -> None:
        if not expired:
            return
        try:
            async with asyncio.timeout(EVENTS_TIMEOUT_SECONDS), self.redis_factory() as redis:
                for message_id, code in expired:
                    await _emit_failed(
                        redis, settings=self.settings, message_id=message_id, code=code
                    )
        except _REDIS_IS_DEAD as exc:  # the database has it: a reader gets the snapshot
            logger.warning(
                "Could not write the end of an answer to its events.",
                extra={"error_type": exc.__class__.__name__},
            )

    async def _fail_if_running(self, message_id: UUID, code: str, *, emit: bool = True) -> None:
        async with self.session_provider() as session:
            answer = await session.get(
                ChatMessage, message_id, with_for_update=True, populate_existing=True
            )
            if answer is None or answer.status not in _RUNNING:
                return
            await _mark_failed(session, settings=self.settings, answer=answer, code=code)
            await session.commit()
        if emit:
            await self._emit_expired([(message_id, code)])


@dataclass(frozen=True, slots=True)
class _StartedJob:
    user: User
    session_id: UUID
    user_message_id: UUID
    question: str


class ChatGenerationJob:
    """The worker side: run one answer, stop at the next safe point when it is cancelled."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_provider: SessionProvider,
        redis_factory: RedisFactory,
        answer_service_factory: Callable[[], GroundedAnswerService],
        poll_seconds: float = 1.0,
    ) -> None:
        self.settings = settings
        self.session_provider = session_provider
        self.redis_factory = redis_factory
        self.answer_service_factory = answer_service_factory
        self.poll_seconds = poll_seconds

    async def run(self, message_id: UUID) -> str | None:
        """The answer's final status, or None when it was not PENDING (already handled)."""
        started = await self._start(message_id)
        if not isinstance(started, _StartedJob):
            return started
        ttl = self._running_ttl
        async with self.redis_factory() as redis:
            await append_event(
                redis,
                message_id,
                STATUS_EVENT,
                _status_payload(message_id, ChatMessageStatus.STREAMING.value),
                ttl_seconds=ttl,
            )
        service = self.answer_service_factory()
        task = asyncio.create_task(
            service.answer_pending_message(
                current_user=started.user,
                session_id=started.session_id,
                user_message_id=started.user_message_id,
                assistant_message_id=message_id,
                question=started.question,
            )
        )
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.settings.chat_generation_timeout_seconds
        try:
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    await _cancel(task)
                    return await self._fail(message_id, CHAT_GENERATION_TIMEOUT)
                done, _ = await asyncio.wait({task}, timeout=min(self.poll_seconds, remaining))
                if done:
                    break
                status = await self._status(message_id)
                if status not in _CONTINUE:
                    # Cancelled, failed or deleted meanwhile: stop at the pipeline's next await.
                    # It writes only in its last step, which re-checks the status under a lock.
                    await _cancel(task)
                    return status
            result = task.result()
        except asyncio.CancelledError:
            await _cancel(task)
            raise
        except ApplicationError as exc:
            return await self._fail(message_id, exc.code, message=exc.message)
        except Exception as exc:  # noqa: BLE001 - the job must end in a stored status.
            logger.error(
                "Chat generation failed.",
                extra={"message_id": str(message_id), "error_type": exc.__class__.__name__},
            )
            return await self._fail(message_id, CHAT_GENERATION_FAILED)
        if result is None:
            return await self._status(message_id)
        await self._emit_completed(message_id, result)
        return ChatMessageStatus.COMPLETED.value

    @property
    def _running_ttl(self) -> int:
        timeout = int(self.settings.chat_generation_timeout_seconds)
        return timeout + STALE_STREAMING_GRACE_SECONDS + self.settings.chat_event_stream_ttl_seconds

    async def _start(self, message_id: UUID) -> _StartedJob | str | None:
        """STREAMING and the job's inputs; FAILED when it cannot start; None when not PENDING."""
        failed: str | None = None
        async with self.session_provider() as session:
            answer = await session.get(ChatMessage, message_id, with_for_update=True)
            if (
                answer is None
                or answer.role != ChatMessageRole.ASSISTANT
                or answer.status != ChatMessageStatus.PENDING.value
                or answer.reply_to_message_id is None
            ):
                return None
            now = _now()
            question = await session.get(ChatMessage, answer.reply_to_message_id)
            owner_id = await session.scalar(
                select(ChatSession.user_id).where(ChatSession.id == answer.session_id)
            )
            # Permissions are those of the account now, read from the database.
            user = await session.get(User, owner_id) if owner_id is not None else None
            timeout = self.settings.chat_generation_timeout_seconds
            if _is_stale(answer, now=now, timeout_seconds=timeout):
                failed = CHAT_GENERATION_EXPIRED
            elif user is None or not user.is_active or question is None:
                failed = CHAT_USER_INACTIVE
            if failed is not None:
                await _mark_failed(session, settings=self.settings, answer=answer, code=failed)
                await session.commit()
            else:
                answer.status = ChatMessageStatus.STREAMING.value
                answer.started_at = now
                question.status = ChatMessageStatus.STREAMING.value
                await session.commit()
                return _StartedJob(
                    user=user,
                    session_id=answer.session_id,
                    user_message_id=question.id,
                    question=question.content,
                )
        async with self.redis_factory() as redis:
            await _emit_failed(redis, settings=self.settings, message_id=message_id, code=failed)
        return ChatMessageStatus.FAILED.value

    async def _status(self, message_id: UUID) -> str | None:
        async with self.session_provider() as session:
            return await session.scalar(
                select(ChatMessage.status).where(ChatMessage.id == message_id)
            )

    async def _fail(self, message_id: UUID, code: str, *, message: str | None = None) -> str | None:
        async with self.session_provider() as session:
            answer = await session.get(ChatMessage, message_id, with_for_update=True)
            if answer is None or answer.status not in _RUNNING:
                return answer.status if answer is not None else None
            await _mark_failed(session, settings=self.settings, answer=answer, code=code)
            await session.commit()
        async with self.redis_factory() as redis:
            await _emit_failed(
                redis, settings=self.settings, message_id=message_id, code=code, message=message
            )
        return ChatMessageStatus.FAILED.value

    async def _emit_completed(self, message_id: UUID, result: Any) -> None:
        response = ChatAnswerResponse.from_result(result)
        response_data = response.model_dump(mode="json")
        assistant = response_data["assistant_message"]
        ttl = self.settings.chat_event_stream_ttl_seconds
        async with self.redis_factory() as redis:
            await append_event(
                redis,
                message_id,
                "message.delta",
                {"sequence": 1, "content": assistant["content"]},
                ttl_seconds=ttl,
            )
            if assistant.get("citations"):
                await append_event(
                    redis,
                    message_id,
                    "citations.ready",
                    {"citations": assistant["citations"]},
                    ttl_seconds=ttl,
                )
            await append_event(
                redis,
                message_id,
                STATUS_EVENT,
                _status_payload(message_id, ChatMessageStatus.COMPLETED.value),
                ttl_seconds=ttl,
            )
            await append_event(
                redis,
                message_id,
                "message.completed",
                completed_payload(result, response_data, settings=self.settings),
                ttl_seconds=ttl,
            )


async def sweep_running_answers(
    *,
    settings: Settings,
    session_provider: SessionProvider,
    redis_factory: RedisFactory,
) -> dict[str, int]:
    """At chat worker start: STREAMING answers were cut off, old PENDING ones expired."""
    now = _now()
    failed: list[tuple[UUID, str]] = []
    async with session_provider() as session:
        for answer in await chat_message_repository.list_running_answers(session):
            if answer.status == ChatMessageStatus.STREAMING.value:
                code = CHAT_GENERATION_INTERRUPTED
            elif _is_stale(
                answer, now=now, timeout_seconds=settings.chat_generation_timeout_seconds
            ):
                code = CHAT_GENERATION_EXPIRED
            else:
                continue  # still queued; its task runs
            await _mark_failed(session, settings=settings, answer=answer, code=code)
            failed.append((answer.id, code))
        await session.commit()
    if failed:
        async with redis_factory() as redis:
            for message_id, code in failed:
                await _emit_failed(redis, settings=settings, message_id=message_id, code=code)
    counts: dict[str, int] = {}
    for _, code in failed:
        counts[code] = counts.get(code, 0) + 1
    return counts


async def _read_to_the_end(redis: Any, message_id: UUID, last: str) -> bool:
    """True when the stream's newest entry is a terminal event the reader is already past."""
    newest = await redis.xrevrange(stream_key(message_id), count=1)
    if not newest or newest[0][1].get("event") not in TERMINAL_EVENTS:
        return False
    return _entry_id(newest[0][0]) <= _entry_id(last)


def _entry_id(value: str) -> tuple[int, int]:
    milliseconds, _, sequence = str(value).partition("-")
    return int(milliseconds), int(sequence or 0)


async def _cancel(task: asyncio.Task[Any]) -> None:
    if task.done():
        if not task.cancelled():
            task.exception()  # retrieved, so it is not reported as never awaited
        return
    task.cancel()
    with suppress(asyncio.CancelledError, Exception):  # the job has already given up on it
        await task
