"""Generation layer: RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED, off by default. The gaps found
without the LLM, and the one retry. Invented questions and sources only."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from app.chat.answer_completeness import completeness_gaps, takes_retry
from app.chat.models import GroundingStatus
from app.core.config import Settings
from app.llm.errors import LLMError, LLMFailureCode
from app.observability.metrics import GLOBAL_METRICS
from tests.unit.test_grounded_answer_service import (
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


def _source(text: str, n: int = 1) -> SimpleNamespace:
    return SimpleNamespace(marker=f"[SOURCE_{n}]", text=text)


def _gaps(question: str, answer: str, *texts: str) -> tuple[str, ...]:
    sources = [_source(text, n) for n, text in enumerate(texts, 1)]
    return completeness_gaps(question=question, answer=answer, sources=sources)


def test_the_flag_is_off_by_default() -> None:
    assert not Settings.model_fields["rag_simple_completeness_retry_enabled"].default


# The verdict of a question that only asks yes or no.
CARPOOL = "Nhân viên thời vụ có được đăng ký xe đưa đón không?"


def test_a_yes_no_answer_without_a_verdict_gets_a_hint() -> None:
    answer = "Xe đưa đón chỉ dành cho nhân viên chính thức [SOURCE_1]."
    assert any("yes or no" in h for h in _gaps(CARPOOL, answer, "Xe đưa đón dành cho ..."))


def test_an_answer_that_opens_with_the_verdict_has_none() -> None:
    answer = "Không, xe đưa đón chỉ dành cho nhân viên chính thức [SOURCE_1]."
    assert not _gaps(CARPOOL, answer, "Xe đưa đón dành cho nhân viên chính thức.")


def test_a_question_that_also_asks_how_many_needs_no_verdict_first() -> None:
    question = "Ca đêm có được phụ cấp không, và được nghỉ bù mấy ngày?"
    answer = "Ca đêm được nghỉ bù 01 ngày [SOURCE_1]."
    assert not any("yes or no" in h for h in _gaps(question, answer, "Nghỉ bù 01 ngày."))


# A number asked for and none given.
def test_a_number_asked_for_and_none_given_gets_a_hint() -> None:
    question = "Phí gửi xe ô tô mỗi tháng là bao nhiêu?"
    answer = "Phí gửi xe ô tô do Ban quản lý tòa nhà công bố [SOURCE_1]."
    assert any("number or a time" in h for h in _gaps(question, answer, "Ban quản lý ..."))


def test_a_number_given_or_named_as_unverified_needs_no_hint() -> None:
    question = "Phí gửi xe ô tô mỗi tháng là bao nhiêu?"
    given = "Phí gửi xe ô tô là 1.200.000 đồng mỗi tháng [SOURCE_1]."
    named = "Chưa xác minh được từ tài liệu bạn được phép truy cập: phí gửi xe ô tô."
    assert not _gaps(question, given, "Phí gửi xe ô tô là 1.200.000 đồng mỗi tháng.")
    assert not any("number" in h for h in _gaps(question, named, "Quy định chung."))


def test_may_the_machine_is_not_a_question_of_how_many() -> None:
    question = "Xe máy gửi ở tầng hầm nào?"
    answer = "Xe máy gửi ở tầng hầm B [SOURCE_1]."
    assert not _gaps(question, answer, "Xe máy gửi ở tầng hầm B.")


# A part named as unverified that a source seems to hold.
def test_an_unverified_part_a_source_holds_gets_a_hint() -> None:
    question = "Mấy giờ bắt đầu làm việc, và có giờ cốt lõi phải có mặt không?"
    answer = (
        "Giờ bắt đầu linh hoạt từ 08:00 đến 09:00 [SOURCE_1].\n"
        "Chưa xác minh được từ tài liệu bạn được phép truy cập: giờ cốt lõi phải có mặt."
    )
    source = "Khung bắt đầu linh hoạt 08:00 – 09:00\nGiờ cốt lõi 09:30 – 11:30"
    hints = _gaps(question, answer, source)
    assert any("not in the sources" in h and "[SOURCE_1]" in h for h in hints)


def test_an_unverified_part_no_source_mentions_needs_no_hint() -> None:
    question = "Mấy giờ bắt đầu làm việc, và căng tin mở cửa lúc nào?"
    answer = (
        "Giờ bắt đầu linh hoạt từ 08:00 đến 09:00 [SOURCE_1].\n"
        "Chưa xác minh được từ tài liệu bạn được phép truy cập: căng tin mở cửa."
    )
    assert not _gaps(question, answer, "Khung bắt đầu linh hoạt 08:00 – 09:00")


# Values of the same kind left out of the sentence a stated value comes from.
SUSPENSION = "Thời hạn tạm hoãn không quá 10 ngày; trường hợp đặc biệt không quá 30 ngày."


def test_a_value_left_out_of_the_same_sentence_gets_a_hint() -> None:
    question = "Tạm hoãn tối đa bao lâu?"
    answer = "Tạm hoãn tối đa 30 ngày trong trường hợp đặc biệt [SOURCE_1]."
    hints = _gaps(question, answer, SUSPENSION)
    assert any("10 ngày" in h and "[SOURCE_1]" in h for h in hints)
    both = "Tạm hoãn không quá 10 ngày; trường hợp đặc biệt không quá 30 ngày [SOURCE_1]."
    assert not _gaps(question, both, SUSPENSION)


def test_a_bound_without_a_unit_left_out_gets_a_hint() -> None:
    question = "Bài thi đạt khi được bao nhiêu điểm?"
    answer = "Bài thi đạt khi điểm trung bình từ 4,0 trở lên [SOURCE_1]."
    source = "Bài thi đạt khi điểm trung bình từ 4,0 trở lên và không mục nào dưới 3."
    assert any("dưới 3" in h for h in _gaps(question, answer, source))


def test_values_in_other_sentences_are_not_hinted() -> None:
    question = "Tạm hoãn tối đa bao lâu?"
    answer = "Tạm hoãn tối đa 30 ngày [SOURCE_1]."
    source = "Tạm hoãn tối đa 30 ngày.\nHồ sơ nộp trước 05 ngày."
    assert not _gaps(question, answer, source)


def test_a_retry_keeps_every_first_number_and_adds_only_quoted_ones() -> None:
    first, sources = "Tối đa 30 ngày [SOURCE_1].", [_source(SUSPENSION)]
    complete = "Không quá 10 ngày; đặc biệt 30 ngày [SOURCE_2]."  # markers' digits ignored
    assert takes_retry(first=first, retry=complete, sources=sources)
    assert not takes_retry(first=first, retry="Không quá 10 ngày [SOURCE_1].", sources=sources)
    invented = "Không quá 15 ngày; đặc biệt 30 ngày [SOURCE_1]."
    assert not takes_retry(first=first, retry=invented, sources=sources)


# The retry in the simple path.
QUESTION = "Tạm hoãn tối đa bao lâu?"
FIRST = "Tạm hoãn tối đa 30 ngày trong trường hợp đặc biệt [SOURCE_1]."
COMPLETE = "Tạm hoãn không quá 10 ngày; trường hợp đặc biệt không quá 30 ngày [SOURCE_1]."


def _run(*contents, on: bool = True):
    """The answer text, the fake LLM and the branch counts; a content may be an LLM error."""
    GLOBAL_METRICS.reset()
    llm = SequentialFakeLLMProvider(
        *(c if isinstance(c, Exception) else _generation(c) for c in contents)
    )
    service, *_ = make_service(
        retrieval=FakeRetrievalService(retrieval_result(hit(SUSPENSION))),
        llm=llm,
        citation_validation=StrictCitationValidation(),
        settings_obj=settings(rag_answer_mode="simple", rag_simple_completeness_retry_enabled=on),
    )
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=QUESTION
        )
    )
    return result, llm, GLOBAL_METRICS.answer_branch_counts()


def test_off_the_first_accepted_answer_is_final() -> None:
    result, llm, counts = _run(FIRST, COMPLETE, on=False)
    assert llm.calls == 1 and "10 ngày" not in result.assistant_message.content
    assert counts["simple_completeness_retry"] == 0


def test_on_a_complete_retry_that_passes_replaces_the_answer() -> None:
    result, llm, counts = _run(FIRST, COMPLETE)
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert (
        "10 ngày" in result.assistant_message.content
        and "30 ngày" in result.assistant_message.content
    )
    assert counts["simple_completeness_retry"] == 1 and counts["simple_completeness_used"] == 1


@pytest.mark.parametrize(
    "retry",
    [
        "Tạm hoãn không quá 10 ngày [SOURCE_1].",  # drops the first answer's 30
        # 15 is in no source: the claim check lets it through (a bound read as met), this not
        "Tạm hoãn không quá 15 ngày; trường hợp đặc biệt 30 ngày [SOURCE_1].",
        "Tạm hoãn không quá 10 ngày; trường hợp đặc biệt không quá 30 ngày.",  # no marker
        LLMError(LLMFailureCode.LLM_PROVIDER_TIMEOUT),
    ],
)
def test_on_a_retry_that_fails_keeps_the_first_answer(retry) -> None:
    result, llm, counts = _run(FIRST, retry)
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert (
        "30 ngày" in result.assistant_message.content
        and "10 ngày" not in result.assistant_message.content
    )
    assert counts["simple_completeness_used"] == 0


def test_on_a_complete_first_answer_asks_nothing_more() -> None:
    _, llm, counts = _run(COMPLETE)
    assert llm.calls == 1 and counts["simple_completeness_retry"] == 0
