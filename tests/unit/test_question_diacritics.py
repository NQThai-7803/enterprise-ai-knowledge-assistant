"""T07: a question typed without diacritics takes them from the chunks it finds.
Invented documents and questions only."""

from __future__ import annotations

import asyncio
import unicodedata

import pytest

from app.chat.models import GroundingStatus
from app.core.config import Settings
from app.retrieval.diacritics import restore_diacritics
from app.retrieval.question_analysis import fold_text
from tests.unit.test_grounded_answer_service import (
    SIMPLE_FLAGS,
    FakeRetrievalService,
    SequentialFakeLLMProvider,
    chat_session,
    make_service,
    retrieval_result,
    settings,
    user,
)
from tests.unit.test_invented_numbers_blocked import _hit
from tests.unit.test_simple_answer_mode import StrictCitationValidation, _generation

LIBRARY = (
    "Quy định thư viện. Nhân viên được mượn tối đa 4 cuốn sách mỗi lần, trả sách trong 14 ngày. "
    "Sách quá hạn bị tính phí 2.000 đồng mỗi ngày. Thủ thư giữ thẻ thư viện của người mượn."
)
BARE = "Nhan vien duoc muon toi da bao nhieu cuon sach?"
MARKED = "Nhân viên được mượn tối đa bao nhiêu cuốn sách?"


def test_the_marks_come_from_the_chunks() -> None:
    assert restore_diacritics(BARE, [LIBRARY]) == MARKED
    # case, numbers and punctuation stay
    assert (
        restore_diacritics("THU THU giu the thu vien, 14 ngay?", [LIBRARY])
        == "THỦ THƯ giữ thẻ thư viện, 14 ngày?"
    )


@pytest.mark.parametrize(
    "question",
    [
        MARKED,  # typed with diacritics
        unicodedata.normalize("NFD", MARKED),  # and in decomposed form: not rewritten either
        "Nhân viên duoc muon bao nhieu cuon sach?",  # with some of them
        "How many books can an employee borrow at a time?",  # English
        "Library card renewal policy",
        "",
        "???",
    ],
)
def test_other_questions_are_left_alone(question: str) -> None:
    assert restore_diacritics(question, [LIBRARY]) == question


@pytest.mark.parametrize("question", [BARE, "muon sach o thu vien zz9 co can the khong", "sach"])
def test_only_marks_are_added(question: str) -> None:
    for texts in ([], [LIBRARY], [LIBRARY, "English text only, 14 days."]):
        assert fold_text(restore_diacritics(question, texts)) == question.casefold()


def test_a_word_seen_nowhere_stays_bare() -> None:
    assert "gheo" in restore_diacritics("Nhan vien duoc gheo thu thu khong?", [LIBRARY])


def asked(question: str, *, flag: bool) -> tuple[FakeRetrievalService, SequentialFakeLLMProvider]:
    retrieval = FakeRetrievalService(retrieval_result(_hit(LIBRARY, 1)))
    llm = SequentialFakeLLMProvider(_generation("Được mượn tối đa 4 cuốn sách [SOURCE_1]."))
    service, *_ = make_service(
        retrieval=retrieval,
        llm=llm,
        citation_validation=StrictCitationValidation(),
        settings_obj=settings(
            rag_answer_mode="simple",
            **{name: Settings.model_fields[name].default for name in SIMPLE_FLAGS},
            rag_restore_question_diacritics_enabled=flag,
        ),
    )
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=question
        )
    )
    assert result.grounding_status is GroundingStatus.ANSWERED
    assert result.user_message.content == question  # the stored question is as typed
    return retrieval, llm


def test_the_answer_path_asks_again_with_the_marks() -> None:
    retrieval, llm = asked(BARE, flag=True)
    assert retrieval.queries == [BARE, MARKED]
    assert MARKED in llm.messages[-1].content

    for question, flag in ((BARE, False), (MARKED, True)):
        retrieval, _ = asked(question, flag=flag)
        assert retrieval.queries == [question]


def test_the_flag_is_off_by_default() -> None:
    assert Settings(_env_file=None).rag_restore_question_diacritics_enabled is False
