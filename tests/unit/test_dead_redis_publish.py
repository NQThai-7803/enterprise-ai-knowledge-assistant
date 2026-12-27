"""The two publishes the API makes, against a Redis that is dead.

Each runs in a process of its own: Celery keeps its connections for the life of a process, and a
publish that hangs has to be killed.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing
from itertools import product

import pytest

MAX_SECONDS = 4.0  # the broker's sockets give up after 2 s
KILL_AFTER_SECONDS = 40  # with the imports
PUBLISH = """
import sys, time
from uuid import uuid4
from app.workers.chat_tasks import try_enqueue_chat_generation
from app.workers.document_tasks import try_enqueue_document_processing
enqueue = {"document": try_enqueue_document_processing, "chat": try_enqueue_chat_generation}
started = time.monotonic()
queued = enqueue[sys.argv[1]](uuid4())
print("RESULT", queued, time.monotonic() - started)
"""
CASES = list(product(["document", "chat"], ["refused", "silent"]))


@pytest.fixture(scope="module")
def publishes() -> Iterator[dict[tuple[str, str], subprocess.Popen[str]]]:
    """All at once: most of the time goes to the imports."""
    with closing(socket.socket()) as refused, closing(socket.socket()) as silent:
        refused.bind(("127.0.0.1", 0))
        silent.bind(("127.0.0.1", 0))
        silent.listen()  # the kernel accepts; nobody reads
        ports = {"refused": refused.getsockname()[1], "silent": silent.getsockname()[1]}
        running = {}
        for what, state in CASES:
            url = f"redis://:broker-secret@127.0.0.1:{ports[state]}"
            running[what, state] = subprocess.Popen(
                [sys.executable, "-c", PUBLISH, what],
                env=os.environ
                | {
                    "REDIS_URL": f"{url}/0",
                    "CELERY_BROKER_URL": f"{url}/1",
                    "CELERY_RESULT_BACKEND": f"{url}/2",
                },
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
            )
        yield running
        for process in running.values():
            process.kill()
            process.communicate()


@pytest.mark.parametrize(("what", "state"), CASES)
def test_a_dead_redis_refuses_a_publish_in_seconds(
    publishes: dict[tuple[str, str], subprocess.Popen[str]], what: str, state: str
) -> None:
    try:
        output, _ = publishes[what, state].communicate(timeout=KILL_AFTER_SECONDS)
    except subprocess.TimeoutExpired:
        pytest.fail("The publish hangs.")

    [result] = [line for line in output.splitlines() if line.startswith("RESULT")] or [output]
    _, queued, seconds = result.split()
    assert queued == "False"
    assert float(seconds) < MAX_SECONDS
    assert "broker-secret" not in output
