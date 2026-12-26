"""BR-17 in API tests: the streaming endpoint's job runs on the test client's event loop.

``install_inline_chat_jobs`` swaps the chat generation service for one whose enqueue starts
``ChatGenerationJob.run`` as a task on the loop that handles the request (the TestClient keeps
one loop for its lifetime), with the answer service the test installed. ``start=False`` keeps
the answers PENDING, as with a worker that has not picked them up yet.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from uuid import UUID

from anyio import from_thread
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.dependencies import get_chat_generation_service
from app.core.config import Settings
from app.services.chat_generation_service import ChatGenerationJob, ChatGenerationService
from app.services.grounded_answer_service import GroundedAnswerService


@dataclass
class InlineChatJobs:
    job: ChatGenerationJob
    service: ChatGenerationService
    started: list[UUID] = field(default_factory=list)
    queued: list[UUID] = field(default_factory=list)
    tasks: list[asyncio.Task[str | None]] = field(default_factory=list)

    def redis(self) -> Redis:
        return self.service.redis_factory()  # type: ignore[return-value]


def install_inline_chat_jobs(
    api_client: TestClient,
    session_factory: async_sessionmaker[AsyncSession],
    answer_service: GroundedAnswerService,
    *,
    settings: Settings | None = None,
    start: bool = True,
) -> InlineChatJobs:
    resolved = settings or answer_service.settings

    def redis_factory() -> Redis:
        return Redis.from_url(resolved.redis_url, decode_responses=True)

    job = ChatGenerationJob(
        settings=resolved,
        session_provider=session_factory,
        redis_factory=redis_factory,
        answer_service_factory=lambda: answer_service,
        poll_seconds=0.02,
    )
    jobs: InlineChatJobs

    def start_job(message_id: UUID) -> None:
        jobs.started.append(message_id)
        jobs.tasks.append(asyncio.get_running_loop().create_task(job.run(message_id)))

    def enqueue(message_id: UUID) -> bool:
        if start:
            from_thread.run_sync(start_job, message_id)  # the service enqueues in a thread
        else:
            jobs.queued.append(message_id)
        return True

    service = ChatGenerationService(
        settings=resolved,
        session_provider=session_factory,
        redis_factory=redis_factory,
        enqueue=enqueue,
    )
    jobs = InlineChatJobs(job=job, service=service)
    api_client.app.dependency_overrides[get_chat_generation_service] = lambda: service
    return jobs
