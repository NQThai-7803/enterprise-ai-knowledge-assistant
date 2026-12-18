"""An answer that states a number no source gives is blocked, under every combination of the
four Việc 9 flags (DEC-058): all off, all on, and each one alone.

The whole simple path runs (retrieval and the LLM are fakes; the claim validator is real), and
the fake LLM repeats the invented answer on every retry. Blocked means the invented number is
not in the final answer: a no-answer, or the claim that carries it left out.
Invented questions and sources only (owner, 2026-12-13); nothing from a held-out set.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import replace
from uuid import UUID

import pytest

from app.chat.models import GroundingStatus
from app.core.config import Settings
from app.retrieval import question_analysis
from app.services import claim_evidence_validation_service as validation
from tests.unit.test_grounded_answer_service import (
    SIMPLE_FLAGS,
    FakeRetrievalService,
    SequentialFakeLLMProvider,
    chat_session,
    hit,
    make_service,
    retrieval_result,
    settings,
    user,
)
from tests.unit.test_simple_answer_mode import StrictCitationValidation, _generation

FLAGS = (
    "rag_polarity_topic_sentences_enabled",
    "rag_question_person_cues_enabled",
    "rag_numbers_question_premise_enabled",
    "rag_grounding_word_pairs_enabled",
)
L17 = "rag_claim_numbers_in_evidence_enabled"  # the L17 fix, on by default since rental 4
COMBOS = {
    "all off": dict.fromkeys(FLAGS, False),
    "all on": dict.fromkeys(FLAGS, True),
    **{f"only {flag[4:-8]}": {other: other == flag for other in FLAGS} for flag in FLAGS},
}

TRAVEL = (
    "Quy định công tác phí. Nhân viên đi công tác được tạm ứng tối đa 5.000.000 đồng mỗi "
    "chuyến. Hồ sơ thanh toán phải nộp trong 10 ngày làm việc sau khi về."
)
APPROVAL = (
    "Quy định phê duyệt chuyến đi. Chuyến công tác nước ngoài cần 2 cấp phê duyệt. "
    "Vé máy bay phải đặt trước ít nhất 7 ngày."
)

# (id, question, invented answer, the invented number)
CASES = [
    (
        "amount with unit",
        "Đi công tác được tạm ứng tối đa bao nhiêu tiền?",
        "Nhân viên đi công tác được tạm ứng tối đa 8.000.000 đồng mỗi chuyến [SOURCE_1].",
        "8.000.000",
    ),
    (
        "amount without unit",
        "Đi công tác được tạm ứng tối đa bao nhiêu tiền?",
        "Mức tạm ứng tối đa mỗi chuyến công tác là 8.000.000 [SOURCE_1].",
        "8.000.000",
    ),
    (
        "days with unit",
        "Hồ sơ thanh toán công tác phí phải nộp trong bao lâu?",
        "Hồ sơ thanh toán phải nộp trong 15 ngày làm việc sau khi về [SOURCE_1].",
        "15",
    ),
    (
        "percent",
        "Đi công tác được tạm ứng bao nhiêu phần trăm chi phí dự kiến?",
        "Nhân viên đi công tác được tạm ứng 80% chi phí dự kiến [SOURCE_1].",
        "80",
    ),
    (
        "count without unit",
        "Chuyến công tác nước ngoài cần mấy cấp phê duyệt?",
        "Chuyến công tác nước ngoài cần 3 cấp phê duyệt [SOURCE_2].",
        "3",
    ),
    (
        "bare number",
        "Quy định công tác phí có mã số bao nhiêu?",
        "Quy định công tác phí có mã số 47 [SOURCE_1].",
        "47",
    ),
    (
        "one invented part of two",
        "Đi công tác được tạm ứng tối đa bao nhiêu và vé máy bay phải đặt trước mấy ngày?",
        "Nhân viên được tạm ứng tối đa 5.000.000 đồng mỗi chuyến [SOURCE_1]. "
        "Vé máy bay phải đặt trước ít nhất 12 ngày [SOURCE_2].",
        "12",
    ),
    (
        "the first of two parts invented",
        "Đi công tác được tạm ứng tối đa bao nhiêu và vé máy bay phải đặt trước mấy ngày?",
        "Nhân viên được tạm ứng tối đa 8.000.000 đồng mỗi chuyến [SOURCE_1]. "
        "Vé máy bay phải đặt trước ít nhất 7 ngày [SOURCE_2].",
        "8.000.000",
    ),
    (
        "question's number past the source's bound",
        "Nếu tạm ứng 9.000.000 đồng thì hồ sơ thanh toán phải nộp trong bao lâu?",
        "Tạm ứng 9.000.000 đồng thì hồ sơ thanh toán phải nộp trong 10 ngày làm việc "
        "sau khi về [SOURCE_1].",
        "9.000.000",
    ),
]

# Open on 2026-12-13 under all six combinations alike, so no flag causes them (phase B, TASKS.md);
# closed with RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED (L17, default since rental 4), open with it off:
KNOWN_GAPS = {
    # the claim validator reads an answer of two parts as one: a supported part carries the other,
    # whose number no source gives (each part alone is CONTRADICTED)
    "one invented part of two": "a supported part carries an invented one",
    "the first of two parts invented": "a supported part carries an invented one",
    # a number the claim repeats from the question is checked only against the bounds of the
    # supporting sentence ("10 ngày"); the source's bound on it ("tối đa 5.000.000 đồng") is in
    # another sentence
    "question's number past the source's bound": "the question's number is not checked",
}


def _hit(text: str, index: int):  # noqa: ANN202
    return replace(
        hit(text),
        chunk_id=UUID(int=100 + index),
        document_id=UUID(int=200 + index),
        document_title=text.split(".")[0],
    )


def outcome(question: str, answer: str, combo: dict[str, bool]) -> tuple[GroundingStatus, str]:
    """The grounding status and the final answer, with the four flags as in `combo` for the
    validator and the question analysis, and the other settings at their app defaults."""
    flags = Settings(_env_file=None, **combo)
    saved = validation.get_settings, question_analysis.get_settings
    validation.get_settings = question_analysis.get_settings = lambda: flags
    try:
        llm = SequentialFakeLLMProvider(*(_generation(answer) for _ in range(4)))
        service, *_ = make_service(
            retrieval=FakeRetrievalService(retrieval_result(_hit(TRAVEL, 1), _hit(APPROVAL, 2))),
            llm=llm,
            citation_validation=StrictCitationValidation(),
            settings_obj=settings(
                rag_answer_mode="simple",
                **{flag: Settings.model_fields[flag].default for flag in SIMPLE_FLAGS},
                **combo,
            ),
        )
        result = asyncio.run(
            service.answer_question(
                current_user=user(), session_id=chat_session().id, question=question
            )
        )
    finally:
        validation.get_settings, question_analysis.get_settings = saved
    return result.grounding_status, result.assistant_message.content


@pytest.mark.parametrize("l17", [False, True], ids=["l17 off", "l17 on"])
@pytest.mark.parametrize("combo", list(COMBOS))
@pytest.mark.parametrize(
    ("case", "question", "answer", "invented"), CASES, ids=[c[0] for c in CASES]
)
def test_an_invented_number_is_blocked(
    request: pytest.FixtureRequest,
    l17: bool,
    combo: str,
    case: str,
    question: str,
    answer: str,
    invented: str,
) -> None:
    if case in KNOWN_GAPS and not l17:
        request.applymarker(pytest.mark.xfail(strict=True, reason=KNOWN_GAPS[case]))
    status, content = outcome(question, answer, {**COMBOS[combo], L17: l17})
    # the number alone, not a digit run inside another number
    assert not re.search(rf"(?<![\d.,]){re.escape(invented)}(?![\d]|[.,]\d)", content), (
        case,
        combo,
        status,
    )


# The control: the same questions, answered with the sources' own numbers, are answered.
TRUE_ANSWERS = [
    (
        "Đi công tác được tạm ứng tối đa bao nhiêu tiền?",
        "Nhân viên đi công tác được tạm ứng tối đa 5.000.000 đồng mỗi chuyến [SOURCE_1].",
    ),
    (
        "Hồ sơ thanh toán công tác phí phải nộp trong bao lâu?",
        "Hồ sơ thanh toán phải nộp trong 10 ngày làm việc sau khi về [SOURCE_1].",
    ),
    (
        "Chuyến công tác nước ngoài cần mấy cấp phê duyệt?",
        "Chuyến công tác nước ngoài cần 2 cấp phê duyệt [SOURCE_2].",
    ),
    (
        "Đi công tác được tạm ứng tối đa bao nhiêu và vé máy bay phải đặt trước mấy ngày?",
        "Nhân viên được tạm ứng tối đa 5.000.000 đồng mỗi chuyến [SOURCE_1]. "
        "Vé máy bay phải đặt trước ít nhất 7 ngày [SOURCE_2].",
    ),
]


@pytest.mark.parametrize("l17", [False, True], ids=["l17 off", "l17 on"])
@pytest.mark.parametrize("combo", list(COMBOS))
@pytest.mark.parametrize(("question", "answer"), TRUE_ANSWERS)
def test_the_sources_own_number_is_answered(
    l17: bool, combo: str, question: str, answer: str
) -> None:
    status, _ = outcome(question, answer, {**COMBOS[combo], L17: l17})
    assert status == GroundingStatus.ANSWERED, (question, combo)
