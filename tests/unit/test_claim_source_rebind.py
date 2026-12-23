"""T23: a claim cited to a source that does not hold it (a cover page) while another one does.
Invented documents and questions only (owner, 2026-12-18); nothing from the pilot."""

from __future__ import annotations

import asyncio

import pytest

from app.chat.models import GroundingStatus
from app.citations.registry import build_prompt_source_registry
from app.core.config import Settings
from app.services.claim_evidence_validation_service import (
    ClaimEvidenceStatus,
    ClaimEvidenceValidationService,
    claim_coverage,
    simple_validation,
)
from app.services.grounded_answer_service import _cited_to
from tests.unit.test_citation_mapping import item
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

COVER = (
    "Quy định mượn thiết bị trình chiếu. Mã tài liệu TN-01, phiên bản 1.0. Áp dụng cho toàn bộ "
    "nhân viên và nhà thầu của Công ty Thử Nghiệm. Tài liệu này quy định cách mượn, giữ gìn và "
    "trả thiết bị trình chiếu của công ty."
)
RULES = (
    "Người mượn thiết bị trình chiếu phải khóa tủ máy chiếu trước khi rời phòng họp. Thiết bị "
    "hỏng phải báo cho Tổ Hậu cần trong ngày."
)
PARKING = "Quy định gửi xe. Nhân viên gửi xe ở tầng hầm và xuất trình thẻ khi ra vào."
CLAIM = "Nhân viên mượn thiết bị trình chiếu phải khóa tủ máy chiếu trước khi rời phòng họp"
QUESTION = "Khi rời phòng họp thì người mượn máy chiếu phải làm gì?"


def sent_to_mapper(answer: str, *sources: str, rebind: bool) -> tuple[GroundingStatus, str]:
    """The grounding status, and the answer whose markers the citations are built from."""
    citations = StrictCitationValidation()
    service, *_ = make_service(
        retrieval=FakeRetrievalService(
            retrieval_result(*(_hit(text, index) for index, text in enumerate(sources, 1)))
        ),
        llm=SequentialFakeLLMProvider(*(_generation(answer) for _ in range(4))),
        citation_validation=citations,
        settings_obj=settings(
            rag_answer_mode="simple",
            **{flag: Settings.model_fields[flag].default for flag in SIMPLE_FLAGS},
            rag_claim_source_rebind_enabled=rebind,
        ),
    )
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=QUESTION
        )
    )
    return result.grounding_status, citations.answers[-1]


def status(answer: str, *labels: str) -> ClaimEvidenceStatus:
    """The claim validator's verdict, as the simple path calls it."""
    with simple_validation(relaxed_rules=Settings(_env_file=None).rag_simple_relaxed_rules_enabled):
        result = asyncio.run(
            ClaimEvidenceValidationService().validate(
                answer=answer,
                source_registry=build_prompt_source_registry(
                    context_items=(item(1, text=COVER), item(2, text=RULES)), max_sources=8
                ),
                cited_source_labels=labels,
                question=QUESTION,
            )
        )
    return result.status


def test_why_the_validator_accepts_a_cover_page() -> None:
    """Both causes: a few shared words are enough, and all cited sources are read as one."""
    assert status(CLAIM, "SOURCE_1") is ClaimEvidenceStatus.SUPPORTED
    assert status(CLAIM, "SOURCE_1", "SOURCE_2") is ClaimEvidenceStatus.SUPPORTED


def test_coverage_tells_the_cover_page_from_the_rule() -> None:
    assert claim_coverage(claim=CLAIM, source_text=COVER) < 0.5
    assert claim_coverage(claim=CLAIM, source_text=RULES) > 0.8
    assert claim_coverage(claim="", source_text=RULES) == 0.0
    assert claim_coverage(claim=CLAIM, source_text="") == 0.0


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        # the claim is on the cover page only by its citation
        (f"{CLAIM} [SOURCE_1].", f"{CLAIM} [SOURCE_2]."),
        # a right part does not carry the wrong citation of the other
        (
            f"Quy định áp dụng cho toàn bộ nhân viên và nhà thầu [SOURCE_1]. {CLAIM} [SOURCE_1].",
            f"Quy định áp dụng cho toàn bộ nhân viên và nhà thầu [SOURCE_1]. {CLAIM} [SOURCE_2].",
        ),
        # cited rightly: nothing moves
        (f"{CLAIM} [SOURCE_2].", f"{CLAIM} [SOURCE_2]."),
        (f"{CLAIM} [SOURCE_1] [SOURCE_2].", f"{CLAIM} [SOURCE_1] [SOURCE_2]."),
    ],
)
def test_a_claim_moves_to_the_source_that_holds_it(answer: str, expected: str) -> None:
    sources = (COVER, RULES)
    assert sent_to_mapper(answer, *sources, rebind=True) == (GroundingStatus.ANSWERED, expected)
    # off, the default: the citation is as the model wrote it
    assert sent_to_mapper(answer, *sources, rebind=False) == (GroundingStatus.ANSWERED, answer)


def test_a_claim_no_other_source_holds_keeps_its_citation() -> None:
    answer = f"{CLAIM} [SOURCE_1]."
    assert sent_to_mapper(answer, COVER, PARKING, rebind=True) == (GroundingStatus.ANSWERED, answer)


def test_a_source_that_contradicts_the_claim_is_not_cited_for_it() -> None:
    """The closest passage says otherwise: the claim is not moved onto it."""
    against = (
        "Người mượn thiết bị trình chiếu không phải khóa tủ máy chiếu trước khi rời phòng họp."
    )
    answer = f"{CLAIM} [SOURCE_1]."
    assert sent_to_mapper(answer, COVER, against, rebind=True)[1] == answer


def test_only_the_first_marker_is_kept() -> None:
    assert _cited_to("A [SOURCE_1], b [SOURCE_3].", "SOURCE_2") == "A [SOURCE_2], b."


def test_the_flag_is_on_by_default_after_the_owners_reading() -> None:
    assert Settings(_env_file=None).rag_claim_source_rebind_enabled is True


def test_the_replay_lists_each_moved_citation_by_label_and_page() -> None:
    """DEC-060: the owner reads every moved citation; the replay names it by labels and pages."""
    from scripts.diagnostics import replay_claims

    record = {
        "question": QUESTION,
        "draft": f"{CLAIM} [SOURCE_1].",
        "sources": [
            {"label": "SOURCE_1", "title": "TN-01", "pages": [1], "text": COVER},
            {"label": "SOURCE_2", "title": "TN-01", "pages": [3], "text": RULES},
            {"label": "SOURCE_3", "title": "Gui xe", "pages": [2], "text": PARKING},
        ],
    }
    moved = {
        flag: asyncio.run(
            replay_claims.check(
                record, Settings(_env_file=None, rag_claim_source_rebind_enabled=flag)
            )
        ).moved
        for flag in (False, True)
    }
    assert moved == {False: (), True: ("SOURCE_1 p.1 -> SOURCE_2 p.3, same document",)}
