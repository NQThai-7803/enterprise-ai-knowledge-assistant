from __future__ import annotations

from typing import Any

from celery import Celery, Task

from app.core.config import get_settings

settings = get_settings()

PUBLISH_TIMEOUT_SECONDS = 2

celery_app = Celery(
    "enterprise_ai",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.document_tasks", "app.workers.chat_tasks"],
)

celery_app.conf.update(
    task_default_queue=settings.celery_task_default_queue,
    task_routes={
        "documents.process_document": {"queue": settings.celery_document_queue},
        "chat.generate_answer": {"queue": settings.celery_chat_queue},
    },
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=settings.celery_task_track_started,
    task_acks_late=settings.celery_task_acks_late,
    task_reject_on_worker_lost=settings.celery_task_reject_on_worker_lost,
    worker_prefetch_multiplier=settings.celery_worker_prefetch_multiplier,
    broker_connection_retry_on_startup=settings.celery_broker_connection_retry_on_startup,
    task_soft_time_limit=settings.celery_task_soft_time_limit_seconds,
    task_time_limit=settings.celery_task_time_limit_seconds,
    result_expires=settings.celery_result_expires_seconds,
)


def publish(task: Task, **options: Any) -> None:
    """Queue ``task``, or raise within seconds when Redis is down or does not answer.

    Celery's own publish has no limit: its pooled connection retries, its sockets never time out,
    and it subscribes to the task's result, which no caller here reads.
    """
    timeouts = {
        "socket_connect_timeout": PUBLISH_TIMEOUT_SECONDS,
        "socket_timeout": PUBLISH_TIMEOUT_SECONDS,
        "max_retries": 0,
    }
    with celery_app.connection_for_write(transport_options=timeouts) as connection:
        task.apply_async(connection=connection, retry=False, ignore_result=True, **options)
