"""Việc 9: the validator fixes measured offline on saved drafts, each behind its flag (off by
default): RAG_POLARITY_TOPIC_SENTENCES_ENABLED, RAG_GROUNDING_WORD_PAIRS_ENABLED,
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


def test_the_flags_are_off_by_default() -> None:
    assert not any(Settings.model_fields[flag].default for flag in FLAGS)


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


# Numbers: a number repeated from the question is its condition when the evidence bounds it.
def test_a_premise_number_meeting_a_bound_is_not_a_claimed_value() -> None:
    question = "Hợp đồng vượt hạn mức 30% thì phải trình ai?"
    answer = fold_text("Hợp đồng vượt hạn mức 30% phải trình Hội đồng thẩm định.")
    evidence = fold_text("Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định.")
    stripped = validation._without_question_premises(
        question=question, answer=answer, evidence=evidence
    )
    assert "30" not in stripped
    assert not validation._numbers_are_contradicted(stripped, evidence)


def test_a_premise_number_outside_every_bound_or_not_from_the_question_stays() -> None:
    question = "Hợp đồng vượt hạn mức 30% thì phải trình ai?"
    below = fold_text("Hợp đồng dưới 20% hạn mức: trình Trưởng phòng.")
    answer = fold_text("Hợp đồng vượt hạn mức 30% phải trình Trưởng phòng.")
    assert "30%" in validation._without_question_premises(
        question=question, answer=answer, evidence=below
    )
    above = fold_text("Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định.")
    own = fold_text("Hợp đồng phải trình Hội đồng thẩm định trong 25% thời hạn.")
    assert "25%" in validation._without_question_premises(
        question=question, answer=own, evidence=above
    )


def _status(monkeypatch: pytest.MonkeyPatch, question: str, answer: str, on: bool):
    _use(monkeypatch, rag_numbers_question_premise_enabled=on)
    with validation.number_normalization():
        return validation._validate_answer_against_evidence(
            answer=answer,
            evidence="Hợp đồng vượt hạn mức trên 20%: trình Hội đồng thẩm định.",
            question=question,
        )


def test_only_a_question_that_is_not_yes_no_has_its_premise_skipped(monkeypatch) -> None:
    contradicted = validation.ClaimEvidenceStatus.CONTRADICTED
    where = (
        "Hợp đồng vượt hạn mức 30% thì phải trình đâu?",
        "Hợp đồng vượt hạn mức 30% phải trình Hội đồng thẩm định.",
    )
    assert _status(monkeypatch, *where, on=False) == contradicted
    assert _status(monkeypatch, *where, on=True) != contradicted
    yes_no = (
        "Hợp đồng vượt hạn mức 30% có phải trình Hội đồng thẩm định không?",
        "Có, hợp đồng vượt hạn mức 30% phải trình Hội đồng thẩm định.",
    )
    assert _status(monkeypatch, *yes_no, on=True) == contradicted


# Person questions: "AI" the acronym, and a workflow cue right before "?".
@pytest.mark.parametrize(
    ("question", "off", "on"),
    [
        ("Phòng Lab AI có bao nhiêu kỹ sư?", True, False),
        ("Đề xuất mua laptop cần ai phê duyệt?", True, False),
        ("AI LÀ TRƯỞNG PHÒNG KẾ TOÁN?", True, True),
        ("Ai là trưởng phòng kế toán?", True, True),
    ],
)
def test_person_cues(monkeypatch, question: str, off: bool, on: bool) -> None:
    _use(monkeypatch, rag_question_person_cues_enabled=False)
    assert analyze_question(question).asks_for_person is off
    _use(monkeypatch, rag_question_person_cues_enabled=True)
    assert analyze_question(question).asks_for_person is on
