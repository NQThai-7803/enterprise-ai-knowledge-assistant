"""BR-17: the events of one answer, kept in a Redis Stream so a client can leave and resume.

The key is ``chat:msg:{message_id}``. Each entry holds an SSE event name and its JSON data; the
Redis entry id (increasing) is the SSE ``id``, so ``Last-Event-ID`` resumes after it exactly.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, Protocol
from uuid import UUID

from fastapi.encoders import jsonable_encoder

STATUS_EVENT = "status"
SNAPSHOT_EVENT = "snapshot"
TERMINAL_EVENTS = frozenset({"message.completed", "stream.error", "stream.cancelled"})


class StreamRedis(Protocol):
    async def xadd(self, name: str, fields: Mapping[str, str]) -> str: ...

    async def xread(
        self, streams: Mapping[str, str], count: int | None = None, block: int | None = None
    ) -> list[Any]: ...

    async def expire(self, name: str, time: int) -> bool: ...

    async def exists(self, *names: str) -> int: ...

    async def xrevrange(self, name: str, count: int | None = None) -> list[Any]: ...


def stream_key(message_id: UUID | str) -> str:
    return f"chat:msg:{message_id}"


async def append_event(
    redis: StreamRedis,
    message_id: UUID | str,
    event: str,
    data: Mapping[str, Any],
    *,
    ttl_seconds: int,
) -> str:
    key = stream_key(message_id)
    payload = json.dumps(jsonable_encoder(data), ensure_ascii=False, separators=(",", ":"))
    entry_id = await redis.xadd(key, {"event": event, "data": payload})
    await redis.expire(key, ttl_seconds)
    return str(entry_id)


async def read_events(
    redis: StreamRedis,
    message_id: UUID | str,
    *,
    after: str,
    block_ms: int,
) -> list[tuple[str, str, dict[str, Any]]]:
    """Entries after ``after`` as (id, event, data); waits up to ``block_ms`` for the first."""
    response = await redis.xread({stream_key(message_id): after}, count=100, block=block_ms)
    entries = []
    for _key, items in response or ():
        for entry_id, fields in items:
            entries.append((str(entry_id), fields["event"], json.loads(fields["data"])))
    return entries
