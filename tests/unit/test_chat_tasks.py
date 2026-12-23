"""BR-17 (ADR 0006): the chat task's queue, and which worker sweeps the chat answers at start."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.workers import chat_tasks
from app.workers.celery_app import celery_app


def test_chat_task_is_routed_to_its_own_queue() -> None:
    settings = get_settings()

    assert celery_app.conf.task_routes["chat.generate_answer"]["queue"] == "chat"
    assert settings.celery_chat_queue == "chat" != settings.celery_document_queue
    assert chat_tasks.generate_answer.name == "chat.generate_answer"


def test_enqueue_sends_the_message_id_to_the_chat_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[tuple[str, ...], str]] = []
    monkeypatch.setattr(
        chat_tasks.generate_answer,
        "apply_async",
        lambda args, queue: sent.append((args, queue)),
    )
    message_id = uuid4()

    assert chat_tasks.try_enqueue_chat_generation(message_id) is True
    assert sent == [((str(message_id),), "chat")]


def test_a_broker_failure_is_reported_as_not_enqueued(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(args, queue):  # noqa: ANN001, ANN202
        raise ConnectionError("broker down")

    monkeypatch.setattr(chat_tasks.generate_answer, "apply_async", refuse)

    assert chat_tasks.try_enqueue_chat_generation(uuid4()) is False


@pytest.mark.parametrize(
    ("queues", "sweeps"),
    [(["chat"], True), (["default", "documents"], False), (["default"], False)],
)
def test_only_the_chat_worker_sweeps_at_start(
    monkeypatch: pytest.MonkeyPatch, queues: list[str], sweeps: bool
) -> None:
    # What ``--queues`` selects; with no option a worker consumes the default queue only.
    selected = SimpleNamespace(consume_from={name: object() for name in queues})
    monkeypatch.setattr(
        chat_tasks, "celery_app", SimpleNamespace(amqp=SimpleNamespace(queues=selected))
    )
    ran: list[bool] = []

    async def sweep(**kwargs: object) -> dict[str, int]:
        ran.append(True)
        return {}

    monkeypatch.setattr(chat_tasks, "sweep_running_answers", sweep)

    chat_tasks.sweep_on_worker_ready()

    assert chat_tasks.consumes_chat_queue() is sweeps
    assert ran == ([True] if sweeps else [])


def test_an_invalid_message_id_does_nothing() -> None:
    assert chat_tasks.generate_answer.run("not-a-uuid") is None
