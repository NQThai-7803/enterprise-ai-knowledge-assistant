"""Việc 9: the validator fixes measured offline on saved drafts, each behind its flag (on by
default since DEC-058): RAG_POLARITY_TOPIC_SENTENCES_ENABLED, RAG_GROUNDING_WORD_PAIRS_ENABLED,
RAG_NUMBERS_QUESTION_PREMISE_ENABLED and RAG_QUESTION_PERSON_CUES_ENABLED.
Invented questions and sources only."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.retrieval import question_analysis
from app.retrieval.question_analysis import analyze_question, fold_text
from app.services import claim_evidence_validation_service as validation

FLAGS = (
    "rag_polarity_topic_sentences_enabled",
    "rag_grounding_word_pairs_enabled",
    "rag_numbers_question_premise_enabled",
    "rag_question_person_cues_enabled",
)


def _use(monkeypatch: pytest.MonkeyPatch, **flags: bool) -> None:
    settings = Settings(_env_file=None, **flags)
    monkeypatch.setattr(validation, "get_settings", lambda: settings)
    monkeypatch.setattr(question_analysis, "get_settings", lambda: settings)


def test_the_flags_are_on_by_default() -> None:  # DEC-058
    assert all(Settings.model_fields[flag].default is True for flag in FLAGS)


# Polarity: a cue counts only in a sentence on the claim's topic.
WIDE_CHUNK = (
    "Phiếu đề xuất mua thiết bị phải được gửi trước ngày 10 hằng tháng.\n"
    "Công ty không yêu cầu nhân viên đặt cọc khi mượn máy chiếu."
)


def _polarity(monkeypatch: pytest.MonkeyPatch, answer: str, evidence: str, on: bool) -> bool:
    _use(monkeypatch, rag_polarity_topic_sentences_enabled=on)
    return validation._polarity_is_contradicted(fold_text(answer), fold_text(evidence))


def test_a_cue_about_another_topic_no_longer_contradicts(monkeypatch) -> None:
    answer = "Phiếu đề xuất mua thiết bị phải được gửi trước ngày 10 hằng tháng."
    assert _polarity(monkeypatch, answer, WIDE_CHUNK, on=False)
    assert not _polarity(monkeypatch, answer, WIDE_CHUNK, on=True)


def test_a_cue_on_the_claims_topic_still_contradicts(monkeypatch) -> None:
    evidence = (
        "Không bắt buộc gửi phiếu đề xuất mua thiết bị qua email.\nMáy chiếu mượn tại lễ tân."
    )
    answer = "Nhân viên phải gửi phiếu đề xuất mua thiết bị qua email."
    assert _polarity(monkeypatch, answer, evidence, on=True)


def test_a_pair_of_cue_words_alone_is_no_topic(monkeypatch) -> None:
    # "không được" is shared, but nothing the claim is about.
    evidence = "Khách không được vào khu kho.\nNhân viên được dùng phòng họp tầng 3."
    answer = "Nhân viên không được dùng phòng họp tầng 3."
    assert _polarity(monkeypatch, answer, evidence, on=True)
    topic = validation._topic_sentences(answer=fold_text(answer), evidence=fold_text(evidence))
    assert topic == fold_text("Nhân viên được dùng phòng họp tầng 3.")


def test_a_negation_on_the_claims_topic_sharing_one_content_pair_still_contradicts(
    monkeypatch,
) -> None:
    # The least overlap that keeps a sentence on the topic: one content word pair, "hoa don".
    evidence = (
        "Không bắt buộc kèm hóa đơn với khoản chi dưới 200.000 đồng.\n"
        "Phòng kế toán làm việc từ thứ Hai."
    )
    answer = "Nhân viên phải nộp hóa đơn trước thứ Sáu."
    shared = validation._content_word_pairs(fold_text(answer)) & validation._content_word_pairs(
        fold_text(evidence.split("\n")[0])
    )
    assert shared == {("hoa", "don")}
    assert _polarity(monkeypatch, answer, evidence, on=True)


# Grounded signal: two word pairs of the claim in its evidence.
FORM = "Mẫu đăng ký phương tiện\n1. Biển số xe: ..........\n2. Số giờ gửi (giờ): ........"


def _grounded(monkeypatch: pytest.MonkeyPatch, answer: str, on: bool) -> bool:
    _use(monkeypatch, rag_grounding_word_pairs_enabled=on)
    return validation._answer_has_grounded_signal(
        answer=fold_text(answer), evidence=fold_text(FORM)
    )


def test_short_syllables_found_as_word_pairs_are_grounded(monkeypatch) -> None:
    answer = "Mẫu có ô số giờ gửi, ghi theo giờ."
    assert not _grounded(monkeypatch, answer, on=False)
    assert _grounded(monkeypatch, answer, on=True)


def test_word_pairs_do_not_ground_a_claim_that_negates_its_source(monkeypatch) -> None:
    assert not _grounded(monkeypatch, "Mẫu không có ô số giờ gửi.", on=True)


# Numbers: a number the claim repeats from the question passes only on the condition it meets.
def _status(monkeypatch: pytest.MonkeyPatch, question: str, answer: str, evidence: str):
    _use(monkeypatch, rag_numbers_question_premise_enabled=True)
    with validation.number_normalization():
        return validation._validate_answer_against_evidence(
            answer=answer, evidence=evidence, question=question
        )


ASKED = "Hợp đồng vượt hạn mức 30% thì phải trình đâu?"
TO_BOARD = "Hợp đồng vượt hạn mức 30% phải trình Hội đồng thẩm định."
CONTRADICTED = validation.ClaimEvidenceStatus.CONTRADICTED


def test_a_premise_that_meets_the_stated_condition_passes_the_number_check(monkeypatch) -> None:
    evidence = "Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định."
    assert _status(monkeypatch, ASKED, TO_BOARD, evidence) != CONTRADICTED
    _use(monkeypatch, rag_numbers_question_premise_enabled=False)
    with validation.number_normalization():
        off = validation._validate_answer_against_evidence(
            answer=TO_BOARD, evidence=evidence, question=ASKED
        )
    assert off == CONTRADICTED


@pytest.mark.parametrize(
    "condition",
    [
        "bằng 20%",  # an exact value the premise is not
        "tối đa 20%",  # a ceiling the premise is above
        "từ 10% đến 20%",  # a range the premise is outside
        "20%",  # no bound word at all
    ],
)
def test_a_false_premise_repeated_by_the_answer_is_blocked(monkeypatch, condition: str) -> None:
    evidence = f"Hợp đồng vượt hạn mức {condition}: trình Hội đồng thẩm định."
    assert _status(monkeypatch, ASKED, TO_BOARD, evidence) == CONTRADICTED


def test_the_premise_is_checked_against_the_row_the_claim_rests_on(monkeypatch) -> None:
    rows = (
        "Vượt hạn mức đến 20%: trình Trưởng phòng tài chính.\n"
        "Vượt hạn mức trên 20%: trình Hội đồng thẩm định."
    )
    wrong_row = "Hợp đồng vượt hạn mức 30% phải trình Trưởng phòng tài chính."
    assert _status(monkeypatch, ASKED, wrong_row, rows) == CONTRADICTED
    assert _status(monkeypatch, ASKED, TO_BOARD, rows) != CONTRADICTED


def test_a_yes_no_question_keeps_its_premise_checked(monkeypatch) -> None:
    evidence = "Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định."
    question = "Hợp đồng vượt hạn mức 30% có phải trình Hội đồng thẩm định không?"
    answer = "Có, hợp đồng vượt hạn mức 30% phải trình Hội đồng thẩm định."
    assert _status(monkeypatch, question, answer, evidence) == CONTRADICTED


def test_a_number_not_from_the_question_stays_checked() -> None:
    evidence = fold_text("Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định.")
    own = fold_text("Hợp đồng phải trình Hội đồng thẩm định trong 25% thời hạn.")
    kept = validation._without_question_premises(question=ASKED, answer=own, evidence=evidence)
    assert "25%" in kept


# Person questions: "AI" the acronym against the question word "ai", and a cue before "?".
@pytest.mark.parametrize(
    ("question", "off", "on"),
    [
        ("Trung tâm AI có bao nhiêu nhân viên?", True, False),  # the acronym
        ("Trung tâm AI do ai phụ trách?", True, True),  # the acronym and the real "ai"
        ("Ai là giám đốc Trung tâm AI?", True, True),
        ("Ai là trưởng phòng kế toán?", True, True),
        ("AI LÀ TRƯỞNG PHÒNG KẾ TOÁN?", True, True),  # all capitals: "AI" is the question word
        ("Đề xuất mua laptop cần ai phê duyệt?", True, False),  # the approver cue before "?"
        # "Ai phê duyệt ...?" asks for the approving role (workflow actor), not a name, with or
        # without the flag and with or without "AI" in a unit's name.
        ("Ai phê duyệt ngân sách của Trung tâm AI?", False, False),
        ("Ai phê duyệt ngân sách của Trung tâm Dữ liệu?", False, False),
    ],
)
def test_person_cues(monkeypatch, question: str, off: bool, on: bool) -> None:
    _use(monkeypatch, rag_question_person_cues_enabled=False)
    assert analyze_question(question).asks_for_person is off
    _use(monkeypatch, rag_question_person_cues_enabled=True)
    assert analyze_question(question).asks_for_person is on
