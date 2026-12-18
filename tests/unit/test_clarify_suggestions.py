"""T10 (DEC-064): sections offered after a refusal. Invented documents and questions only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from uuid import UUID

from app.chat.clarify_suggestions import clarify_suggestions
from app.chat.models import GroundingStatus
from app.core.config import Settings
from app.retrieval.models import HybridRetrievalResult
from app.schemas.chat import shown_suggestions
from tests.unit.test_grounded_answer_service import (
    SIMPLE_FLAGS,
    FakeRetrievalService,
    SequentialFakeLLMProvider,
    chat_session,
    hit,
    make_service,
    settings,
    user,
)
from tests.unit.test_simple_answer_mode import StrictCitationValidation, _generation

LIBRARY, PARKING, CANTEEN = (UUID(int=n) for n in (201, 202, 203))
QUESTION = "Thẻ thư viện?"


def chunk(document: UUID, title: str, text: str, index: int = 0):  # noqa: ANN201
    return replace(
        hit(text), chunk_id=UUID(int=1000 + index), document_id=document, document_title=title
    )


HITS = (
    chunk(LIBRARY, "Nội quy thư viện", "Điều 4. Gia hạn thẻ\nThẻ được gia hạn mỗi năm.", 1),
    chunk(LIBRARY, "Nội quy thư viện", "Điều 4. Gia hạn thẻ\nMang theo ảnh thẻ.", 2),
    chunk(LIBRARY, "Nội quy thư viện", "Điều 2. Phạm vi áp dụng\nMọi nhân viên.", 3),
    chunk(PARKING, "Quy định gửi xe", "2.1 Phạm vi áp dụng\nNhân viên có xe.", 4),
    chunk(CANTEEN, "Quy định căng tin", "Mục 1. Phạm vi áp dụng\nToàn công ty.", 5),
    chunk(PARKING, "Quy định gửi xe", "3. Thẻ gửi xe\nMỗi người một thẻ.", 6),
    chunk(CANTEEN, "Quy định căng tin", "Giờ mở cửa từ 7 giờ.", 7),  # no heading
    chunk(LIBRARY, "Nội quy thư viện", "Điều 5. Mất thẻ\nBáo thủ thư trong ngày.", 8),
)


def test_one_option_per_document_and_section_in_retrieval_order() -> None:
    options = clarify_suggestions(HITS, question=QUESTION)

    assert [(o["label"], o["document_title"]) for o in options] == [
        ("Gia hạn thẻ", "Nội quy thư viện"),  # once, though two chunks have it
        ("Thẻ gửi xe", "Quy định gửi xe"),  # "Phạm vi áp dụng" is in 3 documents: dropped
        ("Mất thẻ", "Nội quy thư viện"),
    ]
    assert options[0]["question"] == "Thẻ thư viện: Gia hạn thẻ"
    assert options[0]["document_id"] == str(LIBRARY)


def test_at_most_four_and_none_below_two() -> None:
    many = tuple(
        chunk(UUID(int=300 + n), f"Tài liệu {n}", f"Điều {n}. Mục số {n}\nNội dung.", n)
        for n in range(1, 8)
    )
    assert len(clarify_suggestions(many, question=QUESTION)) == 4
    assert clarify_suggestions(many[:1], question=QUESTION) == ()
    assert clarify_suggestions(HITS[6:7], question=QUESTION) == ()  # no heading at all


def test_only_the_first_twenty_chunks_are_read_and_a_label_is_cut() -> None:
    filler = tuple(chunk(UUID(int=400), "Sổ tay", "Không có đề mục.", n) for n in range(20))
    late = (
        chunk(LIBRARY, "Nội quy thư viện", "Điều 4. Gia hạn thẻ\n.", 30),
        chunk(PARKING, "Quy định gửi xe", "3. Thẻ gửi xe\n.", 31),
    )
    assert clarify_suggestions(filler + late, question=QUESTION) == ()
    long = chunk(PARKING, "Quy định gửi xe", "4. " + "Rất dài " * 9 + "\n.", 32)
    label = clarify_suggestions((HITS[0], long), question=QUESTION)[1]["label"]
    assert len(label) <= 80


def outcome(answer: str, *, enabled: bool):  # noqa: ANN201
    service, _, _, _, _, messages, _ = make_service(
        retrieval=FakeRetrievalService(
            HybridRetrievalResult(
                hits=HITS,
                hit_count=len(HITS),
                requested_top_k=len(HITS),
                semantic_candidate_count=len(HITS),
                keyword_candidate_count=0,
                fused_candidate_count=len(HITS),
                rrf_k=60,
                semantic_weight=1.0,
                keyword_weight=1.0,
            )
        ),
        llm=SequentialFakeLLMProvider(*(_generation(answer) for _ in range(4))),
        citation_validation=StrictCitationValidation(),
        settings_obj=settings(
            rag_answer_mode="simple",
            **{flag: Settings.model_fields[flag].default for flag in SIMPLE_FLAGS},
            rag_clarify_suggestions_enabled=enabled,
        ),
    )
    result = asyncio.run(
        service.answer_question(
            current_user=user(), session_id=chat_session().id, question=QUESTION
        )
    )
    return result, messages.calls[-1]


def test_a_refusal_offers_sections_with_the_flag() -> None:
    sentinel = Settings(_env_file=None).llm_no_answer_sentinel
    result, stored = outcome(sentinel, enabled=True)

    assert result.grounding_status == GroundingStatus.NO_ANSWER  # reports count as before
    assert [s["label"] for s in stored["suggestions"]] == ["Gia hạn thẻ", "Thẻ gửi xe", "Mất thẻ"]
    assert result.assistant_message.suggestions == stored["suggestions"]
    assert outcome(sentinel, enabled=False)[1]["suggestions"] is None


def test_an_answer_offers_none() -> None:
    _, stored = outcome("Thẻ được gia hạn mỗi năm [SOURCE_1].", enabled=True)
    assert stored["grounding_status"] == "ANSWERED"
    assert stored["suggestions"] is None


def test_on_reload_an_option_the_viewer_may_no_longer_read_is_dropped() -> None:
    stored = list(clarify_suggestions(HITS, question=QUESTION))

    shown = shown_suggestions(stored, {LIBRARY: "Nội quy thư viện (bản 2)", PARKING: "Gửi xe"})
    assert [(s.label, s.document_title) for s in shown] == [
        ("Gia hạn thẻ", "Nội quy thư viện (bản 2)"),  # the current title
        ("Thẻ gửi xe", "Gửi xe"),
        ("Mất thẻ", "Nội quy thư viện (bản 2)"),
    ]
    assert shown_suggestions(stored, {LIBRARY: "Nội quy thư viện"}) is not None  # 2 left
    assert shown_suggestions(stored, {PARKING: "Gửi xe"}) is None  # 1 left: none
    assert shown_suggestions(stored, {}) is None
    assert "document_id" not in shown[0].model_dump()


def test_the_flag_is_off_by_default() -> None:
    assert Settings(_env_file=None).rag_clarify_suggestions_enabled is False
