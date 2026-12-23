"""L17 (RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED): every number of the answer must be in a cited
source; one repeated from the question must meet every bound of its unit the sources state.
Invented questions and sources only; the whole simple path is in test_invented_numbers_blocked.
"""

from __future__ import annotations

import pytest

from app.retrieval.question_analysis import fold_text
from app.services import claim_evidence_validation_service as validation

TRAVEL = (
    "Quy định công tác phí. Nhân viên đi công tác được tạm ứng tối đa 5.000.000 đồng mỗi "
    "chuyến. Hồ sơ thanh toán phải nộp trong 10 ngày làm việc sau khi về."
)
APPROVAL = (
    "Quy định phê duyệt chuyến đi. Chuyến công tác nước ngoài cần 2 cấp phê duyệt. "
    "Vé máy bay phải đặt trước ít nhất 7 ngày. Giờ làm việc bắt đầu lúc 8 giờ 30."
)
EVIDENCE = f"{TRAVEL}\n{APPROVAL}"


def test_the_flag_is_on_by_default_after_rental_4() -> None:
    from app.core.config import Settings

    assert Settings(_env_file=None).rag_claim_numbers_in_evidence_enabled is True


def _fold(text: str) -> str:
    return validation._normalize_broken_number_groups(fold_text(text))


def missing(answer: str, question: str | None = None) -> bool:
    return validation._number_missing_from_evidence(
        question=question, answer=_fold(answer), evidence=_fold(EVIDENCE)
    )


@pytest.mark.parametrize(
    "answer",
    [
        # each number from another cited source
        "Được tạm ứng tối đa 5.000.000 đồng; vé máy bay đặt trước ít nhất 7 ngày.",
        "Hồ sơ nộp trong 10 ngày làm việc [SOURCE_1] và cần 2 cấp phê duyệt [2].",
        "Vé máy bay phải đặt trước ít nhất 07 ngày.",  # the same value
        "1. Nộp hồ sơ trong 10 ngày làm việc. 2) Xin 2 cấp phê duyệt.",  # list numbers
        "Giờ làm việc bắt đầu lúc 08:30.",  # a clock time is left to its own rules
        "Hồ sơ nộp trong 10 ngày làm việc, kể cả dịp 30/4.",  # so is a date
    ],
)
def test_numbers_the_sources_give_pass(answer: str) -> None:
    assert not missing(answer)


@pytest.mark.parametrize(
    "answer",
    [
        "Hồ sơ nộp trong 10 ngày làm việc; vé máy bay đặt trước ít nhất 12 ngày.",
        "Được tạm ứng tối đa 8.000.000 đồng; hồ sơ nộp trong 10 ngày làm việc.",
        "Cần 3 cấp phê duyệt và đặt vé trước 7 ngày.",
        "Được hoàn 80% chi phí, nộp hồ sơ trong 10 ngày làm việc.",
    ],
)
def test_a_number_no_source_gives_is_missing(answer: str) -> None:
    assert missing(answer)


def test_a_question_number_breaking_a_bound_in_another_sentence_is_missing() -> None:
    question = "Nếu tạm ứng 9.000.000 đồng thì hồ sơ thanh toán phải nộp trong bao lâu?"
    answer = "Tạm ứng 9.000.000 đồng thì hồ sơ phải nộp trong 10 ngày làm việc."
    assert missing(answer, question)


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        (  # meets the bound
            "Nếu tạm ứng 3.000.000 đồng thì hồ sơ thanh toán phải nộp trong bao lâu?",
            "Tạm ứng 3.000.000 đồng thì hồ sơ phải nộp trong 10 ngày làm việc.",
        ),
        (  # no bound of its unit in the sources
            "Đi công tác 4 ngày thì hồ sơ thanh toán phải nộp trong bao lâu?",
            "Đi công tác 4 ngày thì hồ sơ phải nộp trong 10 ngày làm việc sau khi về.",
        ),
    ],
)
def test_a_question_number_within_the_bounds_passes(question: str, answer: str) -> None:
    assert not missing(answer, question)


def test_a_question_number_is_not_one_the_answer_invents() -> None:
    question = "Hồ sơ thanh toán công tác phí phải nộp trong bao lâu?"
    assert missing("Đi công tác 4 ngày thì hồ sơ phải nộp trong 10 ngày làm việc.", question)


def test_bands_are_alternatives() -> None:
    evidence = _fold(
        "Chính sách giảm giá. Giảm giá cho khách đến 20%: trưởng nhóm bán hàng quyết định. "
        "Giảm giá cho khách trên 20%: giám đốc kinh doanh quyết định."
    )
    question = "Muốn giảm giá cho khách 25% thì ai quyết định?"
    for answer, expected in (
        ("Giảm giá cho khách 25% do giám đốc kinh doanh quyết định.", False),  # second band
        ("Giảm giá cho khách 25% do giám đốc kinh doanh quyết định trong 3 ngày.", True),
    ):
        assert (
            validation._number_missing_from_evidence(
                question=question, answer=_fold(answer), evidence=evidence
            )
            is expected
        ), answer
