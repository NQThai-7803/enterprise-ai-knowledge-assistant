from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    AuditLog,
    ChatMessage,
    ChatMessageRole,
    ChatSession,
    Feedback,
    FeedbackRating,
    User,
    UserRole,
)
from scripts.ops.pilot_report import collect, day_range

pytestmark = pytest.mark.integration

SECRET = "pilot-secret-content"


async def seed_and_collect(factory: async_sessionmaker[AsyncSession]) -> dict[str, object]:
    start, end = day_range(date(2026, 12, 17), date(2026, 12, 18), 7)
    inside, outside = start + timedelta(hours=1), end + timedelta(minutes=1)
    async with factory() as session:
        user = User(
            email=f"pilot-{uuid.uuid4()}@example.com",
            full_name="Pilot User",
            hashed_password="not-used",
            role=UserRole.STAFF,
            is_active=True,
        )
        chat = ChatSession(user=user, title=SECRET)
        session.add_all([user, chat])

        def message(role: ChatMessageRole, when=inside, **fields: object) -> ChatMessage:
            row = ChatMessage(session=chat, role=role, content=SECRET, created_at=when, **fields)
            session.add(row)
            return row

        unverified = [{"kind": "verified", "text": SECRET}, {"kind": "unverified", "text": SECRET}]
        answers = [
            message(ChatMessageRole.ASSISTANT, grounding_status="ANSWERED", response_time_ms=1000),
            message(
                ChatMessageRole.ASSISTANT,
                grounding_status="ANSWERED",
                response_time_ms=2000,
                segments=unverified,
            ),
            message(ChatMessageRole.ASSISTANT, grounding_status="NO_ANSWER", response_time_ms=3000),
            message(
                ChatMessageRole.ASSISTANT, status="FAILED", error_code="CHAT_GENERATION_TIMEOUT"
            ),
            message(
                ChatMessageRole.ASSISTANT, status="FAILED", error_code="CHAT_GENERATION_TIMEOUT"
            ),
            message(ChatMessageRole.ASSISTANT, status="CANCELLED", error_code=None),
            message(ChatMessageRole.ASSISTANT, status="PENDING"),
        ]
        for _ in range(7):
            message(ChatMessageRole.USER)
        message(ChatMessageRole.USER, when=outside)
        message(ChatMessageRole.ASSISTANT, when=outside, grounding_status="ANSWERED")
        session.add_all(
            [
                Feedback(message=answers[0], user=user, rating=FeedbackRating.HELPFUL,
                         reason=SECRET, created_at=inside, updated_at=inside),
                Feedback(message=answers[2], user=user, rating=FeedbackRating.NOT_HELPFUL,
                         reason=SECRET, created_at=inside, updated_at=inside),
                Feedback(message=answers[1], user=user, rating=FeedbackRating.HELPFUL,
                         reason=SECRET, created_at=outside, updated_at=outside),
            ]
        )  # fmt: skip
        await session.flush()  # user.id is given at the insert
        failed = [("USER", user.id, inside), ("USER", user.id, inside), (None, None, inside),
                  ("USER", user.id, outside)]  # fmt: skip
        session.add_all(
            AuditLog(action="AUTH_LOGIN_FAILED", outcome="FAILURE", entity_type=kind,
                     entity_id=target, error_code="INVALID_CREDENTIALS", created_at=when)
            for kind, target, when in failed
        )  # fmt: skip
        await session.commit()
        return {"email": user.email, **await collect(session, start, end)}


def test_pilot_report_counts_outcomes_latency_and_feedback_in_range(
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
) -> None:
    report = asyncio.run(seed_and_collect(async_session_factory_for_tests))

    assert report["questions"] == 7
    assert report["answers"] == {
        "total": 7,
        "by_outcome": {
            "ANSWERED": 1,
            "CANCELLED": 1,
            "FAILED": 2,
            "NO_ANSWER": 1,
            "PARTIAL": 1,
            "PENDING": 1,
        },
        "completed_rates_percent": {"ANSWERED": 33.3, "PARTIAL": 33.3, "NO_ANSWER": 33.3},
        "failures_by_error_code": {
            "CANCELLED": {"NONE": 1},
            "FAILED": {"CHAT_GENERATION_TIMEOUT": 2},
        },
    }
    assert report["latency_ms"] == {"completed_answers_timed": 3, "p50": 2000, "p95": 2900}
    assert report["failed_logins"] == {
        "total": 3,
        "by_account": {report["email"]: 2},
        "unknown_account": 1,
    }
    assert report["feedback"] == {
        "total": 2,
        "by_rating": {"HELPFUL": 1, "NOT_HELPFUL": 1},
        "rates_percent": {"HELPFUL": 50.0, "NOT_HELPFUL": 50.0},
    }
    assert SECRET not in json.dumps(report)
