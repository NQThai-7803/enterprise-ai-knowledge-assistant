"""SEC06-F2: a question longer than the document search reads is a 422 with BR-10 details, never
a 503, and a retrieval failure is logged at WARNING without the question."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.core.exceptions import ChatQuestionTooLongError, ChatRetrievalFailedError
from app.retrieval.errors import RetrievalError, RetrievalFailureCode
from app.services.grounded_answer_service import GroundedAnswerService, check_question_length

SETTINGS = Settings(_env_file=None)


def test_the_limit_is_the_retrieval_query_limit() -> None:
    limit = SETTINGS.retrieval_max_query_characters
    assert limit == 4000 < SETTINGS.chat_message_max_characters

    check_question_length("x" * limit, settings=SETTINGS)
    with pytest.raises(ChatQuestionTooLongError) as raised:
        check_question_length("x" * (limit + 1), settings=SETTINGS)

    error = raised.value
    assert (error.status_code, error.code) == (422, "VALIDATION_ERROR")
    assert error.details == [{"field": "content", "code": "TOO_LONG", "message": error.message}]
    assert "4000" in error.message


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (RetrievalError(RetrievalFailureCode.RETRIEVAL_QUERY_TOO_LONG), ChatQuestionTooLongError),
        (RetrievalError(RetrievalFailureCode.KEYWORD_RETRIEVAL_FAILED), ChatRetrievalFailedError),
        (RuntimeError("SECRET QUESTION TEXT"), ChatRetrievalFailedError),
    ],
)
def test_retrieval_failures_are_logged_and_mapped(
    caplog: pytest.LogCaptureFixture, failure: Exception, expected: type
) -> None:
    service = SimpleNamespace(settings=SETTINGS)
    with caplog.at_level(logging.WARNING):
        mapped = GroundedAnswerService._retrieval_failure(service, failure)  # type: ignore[arg-type]

    assert isinstance(mapped, expected)
    record = next(r for r in caplog.records if r.getMessage() == "Chat retrieval failed.")
    assert record.levelno == logging.WARNING
    assert record.error_type == failure.__class__.__name__
    code = getattr(failure, "code", None)
    assert record.retrieval_failure_code == (code.value if code else None)
    assert "SECRET QUESTION TEXT" not in caplog.text
