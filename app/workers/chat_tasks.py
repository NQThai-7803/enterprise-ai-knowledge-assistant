"""BR-17 (ADR 0006): the chat worker runs answers of the streaming endpoint on the ``chat`` queue.

Each worker process keeps one event loop for all its tasks, because the database engine and the
LLM clients are bound to the loop that opened them. At start the worker fails the answers its
previous run left STREAMING, and PENDING ones that expired.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from celery.signals import worker_ready
from redis.asyncio import Redis

from app.core.config import get_settings
from app.db.session import async_session_factory
from app.llm.manager import LLMProviderManager
from app.retrieval.factory import create_hybrid_retrieval_service
from app.services.answer_service_factory import create_grounded_answer_service
from app.services.chat_generation_service import ChatGenerationJob, sweep_running_answers
from app.web_search.manager import WebSearchProviderManager
from app.workers.celery_app import celery_app, publish
from app.workers.worker_database import worker_session

logger = logging.getLogger(__name__)

_LOOP: asyncio.AbstractEventLoop | None = None
_PROCESS_STATE: dict[str, Any] = {}


def _redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def _run_in_process_loop(coroutine: Any) -> Any:
    global _LOOP
    if _LOOP is None or _LOOP.is_closed():
        _LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_LOOP)
    return _LOOP.run_until_complete(coroutine)


def _job() -> ChatGenerationJob:
    settings = get_settings()
    if not _PROCESS_STATE:  # built once per worker process: the retrieval models load here
        _PROCESS_STATE["llm"] = LLMProviderManager(settings)
        _PROCESS_STATE["web"] = WebSearchProviderManager(settings)
        _PROCESS_STATE["hybrid"] = create_hybrid_retrieval_service(settings)
    return ChatGenerationJob(
        settings=settings,
        session_provider=async_session_factory,
        redis_factory=_redis,
        answer_service_factory=lambda: create_grounded_answer_service(
            settings=settings,
            llm_provider_manager=_PROCESS_STATE["llm"],
            web_search_provider_manager=_PROCESS_STATE["web"],
            hybrid_retrieval_service=_PROCESS_STATE["hybrid"],
        ),
    )


@celery_app.task(name="chat.generate_answer", ignore_result=True)
def generate_answer(message_id: str) -> str | None:
    try:
        parsed = UUID(message_id)
    except (TypeError, ValueError):
        return None
    return _run_in_process_loop(_job().run(parsed))


def enqueue_chat_generation(message_id: UUID) -> None:
    publish(generate_answer, args=(str(message_id),), queue=get_settings().celery_chat_queue)


def try_enqueue_chat_generation(message_id: UUID) -> bool:
    try:
        enqueue_chat_generation(message_id)
    except Exception as exc:  # noqa: BLE001 - enqueue failure must not leak broker details.
        logger.warning(
            "Chat generation enqueue failed.",
            extra={"message_id": str(message_id), "error_type": exc.__class__.__name__},
        )
        return False
    return True


def consumes_chat_queue() -> bool:
    selected = celery_app.amqp.queues.consume_from or {}
    return get_settings().celery_chat_queue in selected


@worker_ready.connect
def sweep_on_worker_ready(**_kwargs: object) -> None:
    # Only the worker started with ``--queues=chat`` owns the chat answers (ADR 0006).
    if not consumes_chat_queue():
        return
    counts = asyncio.run(
        sweep_running_answers(
            settings=get_settings(), session_provider=worker_session, redis_factory=_redis
        )
    )
    logger.info("Chat worker start-up sweep done.", extra={"failed": counts})
