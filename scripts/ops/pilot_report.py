"""Operations report of the pilot (2026-12-17 to 23): counts, rates and latency for a date range,
read from the database. It never outputs a question, an answer, a feedback reason or a full
address; the only users it names are the accounts with failed logins.

  docker compose run --rm --no-deps -v ./scripts:/app/scripts:ro api \\
      python scripts/ops/pilot_report.py --from 2026-12-17 --to 2026-12-23

(add the same -f/--env-file options as the running stack). Days are whole days at --utc-offset
hours (default 7, Vietnam), --to included.

- questions: USER messages created in the range.
- answers: ASSISTANT messages created in the range, by outcome:
  - COMPLETED: ANSWERED, PARTIAL (answered, with a part it could not verify) or NO_ANSWER;
  - FAILED and CANCELLED: by error code (CHAT_GENERATION_TIMEOUT, ..._EXPIRED, ...);
  - PENDING and STREAMING: still running when the report ran.
  A synchronous request that fails stores no message, so it is not counted; the UI streams.
- latency: p50 and p95 of response_time_ms of the completed answers.
- feedback: ratings last set in the range.
- 403 and 404: not in the database. Pipe the API's access log in with --access-log -:

  docker compose logs --timestamps --no-log-prefix api | docker compose run --rm -T --no-deps \\
      -v ./scripts:/app/scripts:ro api python scripts/ops/pilot_report.py --from ... --access-log -

  Each 403 or 404 line inside the range counts once per method and route, with ids as {id}.
  The log goes back only to the API container's creation.
- --log-dir <dir>: the pilot's log directory (deploy/pilot/compose.pilot.yaml) instead: the 403
  and 404 from its api.log*, and from its frontend-*.log (nginx, one JSON line per request):
- unusual access (DEC-050): the requests that came without a bearer token, by user agent, route,
  status and client address with its last two parts hidden (203.0.x.x, 2405:4803:x), and the
  failed logins by account, from the audit log (an address that is no account: unknown_account).
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, ChatMessage, ChatMessageRole, Feedback, User

DENIED = ("403", "404")


def day_range(first: date, last: date, utc_offset_hours: float) -> tuple[datetime, datetime]:
    """[start of first, start of the day after last) at that UTC offset."""
    zone = timezone(timedelta(hours=utc_offset_hours))
    return datetime.combine(first, time(), zone), datetime.combine(
        last + timedelta(1), time(), zone
    )


def _rates(counts: dict[str, int], keys: Iterable[str]) -> dict[str, float | None]:
    total = sum(counts.get(k, 0) for k in keys)
    return {k: round(100 * counts.get(k, 0) / total, 1) if total else None for k in keys}


async def collect(session: AsyncSession, start: datetime, end: datetime) -> dict[str, Any]:
    def created(model: Any) -> Any:
        return and_(model.created_at >= start, model.created_at < end)

    questions = await session.scalar(
        select(func.count()).where(ChatMessage.role == ChatMessageRole.USER, created(ChatMessage))
    )
    answered = ChatMessage.grounding_status == "ANSWERED"
    outcome = case(
        (ChatMessage.status != "COMPLETED", ChatMessage.status),
        (and_(answered, ChatMessage.segments.contains([{"kind": "unverified"}])), "PARTIAL"),
        (answered, "ANSWERED"),
        (ChatMessage.grounding_status == "NO_ANSWER", "NO_ANSWER"),
        else_="UNKNOWN",  # answers stored before grounding_status existed
    )
    is_answer = and_(ChatMessage.role == ChatMessageRole.ASSISTANT, created(ChatMessage))
    rows = await session.execute(
        select(outcome, ChatMessage.error_code, func.count())
        .where(is_answer)
        .group_by(outcome, ChatMessage.error_code)
    )
    by_outcome: Counter[str] = Counter()
    errors: dict[str, Counter[str]] = {}
    for kind, code, count in rows:
        by_outcome[kind] += count
        if kind in ("FAILED", "CANCELLED"):
            errors.setdefault(kind, Counter())[code or "NONE"] += count
    p50, p95, timed = (
        await session.execute(
            select(
                func.percentile_cont(0.5).within_group(ChatMessage.response_time_ms),
                func.percentile_cont(0.95).within_group(ChatMessage.response_time_ms),
                func.count(ChatMessage.response_time_ms),
            ).where(is_answer, ChatMessage.status == "COMPLETED")
        )
    ).one()
    ratings = dict(
        (rating.value, count)
        for rating, count in await session.execute(
            select(Feedback.rating, func.count())
            .where(Feedback.updated_at >= start, Feedback.updated_at < end)
            .group_by(Feedback.rating)
        )
    )
    failed = list(
        await session.execute(
            select(User.email, func.count())
            .select_from(AuditLog)
            .outerjoin(User, and_(AuditLog.entity_type == "USER", AuditLog.entity_id == User.id))
            .where(AuditLog.action == "AUTH_LOGIN_FAILED", created(AuditLog))
            .group_by(User.email)
        )
    )
    return {
        "failed_logins": {
            "total": sum(count for _, count in failed),
            "by_account": dict(sorted(((e, c) for e, c in failed if e), key=lambda i: -i[1])),
            "unknown_account": sum(count for email, count in failed if email is None),
        },
        "questions": questions,
        "answers": {
            "total": sum(by_outcome.values()),
            "by_outcome": dict(sorted(by_outcome.items())),
            "completed_rates_percent": _rates(by_outcome, ("ANSWERED", "PARTIAL", "NO_ANSWER")),
            "failures_by_error_code": {k: dict(v.most_common()) for k, v in sorted(errors.items())},
        },
        "latency_ms": {
            "completed_answers_timed": timed,
            "p50": None if p50 is None else round(p50),
            "p95": None if p95 is None else round(p95),
        },
        "feedback": {
            "total": sum(ratings.values()),
            "by_rating": ratings,
            "rates_percent": _rates(ratings, ("HELPFUL", "NOT_HELPFUL")),
        },
    }


# uvicorn's access log, after docker's timestamp: ... "GET /path?query HTTP/1.1" 404 Not Found
_ACCESS = re.compile(r'^(\S+) .*"([A-Z]+) ([^ "?]+)[^"]*" (\d{3})\b')
_TIMESTAMP = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)")
_ID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|\d+")
_SAFE_SEGMENT = re.compile(r"[A-Za-z0-9_.-]{1,40}")


def _when(stamp: str) -> datetime | None:
    match = _TIMESTAMP.fullmatch(stamp)
    if match is None:
        return None
    fraction = (match[2] or "0")[:6].ljust(6, "0")
    offset = "+00:00" if match[3] == "Z" else match[3]
    return datetime.fromisoformat(f"{match[1]}.{fraction}{offset}")


def _route(path: str) -> str:
    """The path with ids as {id}; a segment a client could fill with text is {x}."""
    segments = []
    for segment in path.split("/")[1:]:
        if _ID.fullmatch(segment):
            segment = "{id}"
        elif not _SAFE_SEGMENT.fullmatch(segment):
            segment = "{x}"
        segments.append(segment)
    return "/" + "/".join(segments)


def denied_requests(lines: Iterable[str], start: datetime, end: datetime) -> dict[str, Any]:
    counts: dict[str, Counter[str]] = {status: Counter() for status in DENIED}
    for line in lines:
        match = _ACCESS.match(line)
        if match is None or match[4] not in counts:
            continue
        when = _when(match[1])
        if when is not None and start <= when < end:
            counts[match[4]][f"{match[2]} {_route(match[3])}"] += 1
    return {
        status: {"total": sum(c.values()), "by_route": dict(c.most_common())}
        for status, c in counts.items()
    }


def mask_address(address: str) -> str:
    """The first two parts of an address only: 203.0.x.x, 2405:4803:x."""
    try:
        ip = ipaddress.ip_address(address.split(",")[0].strip())
    except ValueError:
        return "?"
    if ip.version == 4:
        return ".".join(str(ip).split(".")[:2]) + ".x.x"
    return ":".join(ip.exploded.split(":")[:2]) + ":x"


def unusual_access(lines: Iterable[str], start: datetime, end: datetime, top: int = 20) -> dict:
    """nginx's JSON lines inside the range that came without a bearer token."""
    counters: dict[str, Counter[str]] = {
        key: Counter() for key in ("by_user_agent", "by_route", "by_status", "by_client_masked")
    }
    total = 0
    for line in lines:
        try:
            entry = json.loads(line)
            when = _when(entry["time"])
        except (ValueError, KeyError, TypeError):
            continue
        if when is None or not start <= when < end or entry.get("auth") != "none":
            continue
        total += 1
        counters["by_user_agent"][str(entry.get("ua") or "-")[:120]] += 1
        counters["by_route"][f"{entry.get('method')} {_route(str(entry.get('path') or '/'))}"] += 1
        counters["by_status"][str(entry.get("status"))] += 1
        counters["by_client_masked"][
            mask_address(entry.get("client") or entry.get("peer") or "")
        ] += 1
    return {"requests": total} | {key: dict(c.most_common(top)) for key, c in counters.items()}


def log_lines(directory: Path, pattern: str) -> Iterator[str]:
    """Every line of the files of the directory that match, the rotated ones included."""
    for path in sorted(directory.glob(pattern)):
        with path.open(encoding="utf-8", errors="replace") as log:
            yield from log


async def _report(args: argparse.Namespace) -> dict[str, Any]:
    from app.db.session import async_session_factory, dispose_database_engine

    start, end = day_range(args.first, args.last, args.utc_offset)
    try:
        async with async_session_factory() as session:
            report = await collect(session, start, end)
    finally:
        await dispose_database_engine()
    denied: Any = "not read: pass the API access log with --access-log or --log-dir"
    without_login: Any = "not read: pass the pilot's log directory with --log-dir"
    if args.log_dir:
        denied = denied_requests(log_lines(args.log_dir, "api.log*"), start, end)
        without_login = unusual_access(log_lines(args.log_dir, "frontend-*.log"), start, end)
    elif args.access_log == "-":
        denied = denied_requests(sys.stdin, start, end)
    elif args.access_log:
        with open(args.access_log, encoding="utf-8", errors="replace") as log:
            denied = denied_requests(log, start, end)
    window = {"from": start.isoformat(), "to_exclusive": end.isoformat()}
    unusual = {"without_login": without_login, "failed_logins": report.pop("failed_logins")}
    return {"range": window, **report, "denied_requests": denied, "unusual_access": unusual}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="last", type=date.fromisoformat)
    parser.add_argument("--utc-offset", type=float, default=7.0)
    parser.add_argument("--access-log", help="a file, or - for stdin")
    parser.add_argument("--log-dir", type=Path, help="the pilot's log directory")
    args = parser.parse_args(argv)
    args.last = args.last or args.first
    if args.last < args.first:
        parser.error("--to is before --from")
    sys.stdout.write(json.dumps(asyncio.run(_report(args)), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
