"""RAG_PARTIAL_ANSWERS_ENABLED (DEC-047 item 1): uncited sentences, own-source contradictions,
the stated-part retry and the segment label. Invented questions and sources only."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID

import pytest

from app.chat.models import GroundingStatus
from app.observability.metrics import GLOBAL_METRICS
from app.services.grounded_answer_service import (
    _simple_cite_or_drop,
    _simple_states_a_part,
    answer_segments,
)
from tests.unit.test_grounded_answer_service import hit
from tests.unit.test_simple_answer_mode import GOOD, _ask

ON = {"rag_partial_answers_enabled": True}


@pytest.fixture(autouse=True)
def _clean_counters() -> Any:
    GLOBAL_METRICS.reset()
    yield
    GLOBAL_METRICS.reset()


def _counts() -> dict[str, int]:
    return {k: v for k, v in GLOBAL_METRICS.answer_branch_counts().items() if v}


def test_an_uncited_sentence_takes_the_next_marker_of_its_paragraph_or_goes() -> None:
    claims = ("Kho mo luc 7 gio.", "Kho dong luc 17 gio [SOURCE_2].", "Bai xe o tang ham.")
    text = "Kho mo luc 7 gio. Kho dong luc 17 gio [SOURCE_2].\n\nBai xe o tang ham."

    cited, kept = _simple_cite_or_drop(text, claims)

    assert kept == ("Kho mo luc 7 gio [SOURCE_2].", "Kho dong luc 17 gio [SOURCE_2].")
    assert cited == "Kho mo luc 7 gio [SOURCE_2]. Kho dong luc 17 gio [SOURCE_2]."


def test_a_line_of_markers_cites_the_sentences_before_it() -> None:
    claims = ("Muc mot la 5 ngay.", "Muc hai la 3 ngay.", "[SOURCE_4]")
    text = "Muc mot la 5 ngay.\nMuc hai la 3 ngay.\n[SOURCE_4]"

    _, kept = _simple_cite_or_drop(text, claims)

    assert kept[:2] == ("Muc mot la 5 ngay [SOURCE_4].", "Muc hai la 3 ngay [SOURCE_4].")


@pytest.mark.parametrize(
    ("draft", "states"),
    [
        ("Chưa xác minh được: mức tối thiểu; tài liệu chỉ nêu mức tối đa là 2.500 kg.", True),
        ("Tài liệu quy định về kiểm tra dây cáp nhưng không nêu số lần.", True),
        ("Chưa xác minh được từ tài liệu bạn được phép truy cập: giá vé gửi xe.", False),
        ("Tài liệu không đề cập đến việc hỗ trợ học phí.", False),
    ],
)
def test_an_absence_that_says_what_the_sources_state(draft: str, states: bool) -> None:
    assert _simple_states_a_part(draft) is states


def test_absences_that_state_a_part_are_retried_once_only_with_the_flag() -> None:
    absence = (
        "Chưa xác minh được từ tài liệu bạn được phép truy cập: tải trọng tối thiểu; "
        "tài liệu chỉ nêu tải trọng tối đa của xe tải."
    )
    off, off_llm = _ask(absence, GOOD)
    on, on_llm = _ask(absence, GOOD, **ON)

    assert off.grounding_status == GroundingStatus.NO_ANSWER and off_llm.calls == 1
    assert on.grounding_status == GroundingStatus.ANSWERED and on_llm.calls == 2
    assert "it gives no answer, yet it says what the sources do state" in (
        on_llm.message_history[1][1].content
    )
    assert _counts()["simple_stated_part_retry"] == 1


def test_a_plain_absence_is_still_final_with_the_flag() -> None:
    result, llm = _ask("Tài liệu không đề cập tải trọng của xe tải.", GOOD, **ON)
    assert result.grounding_status == GroundingStatus.NO_ANSWER and llm.calls == 1


def test_an_uncited_paragraph_is_dropped_from_the_answer() -> None:
    draft = f"{GOOD}\n\nXe tai duoc rua moi ngay."
    result, _ = _ask(draft, **ON)

    assert result.grounding_status == GroundingStatus.ANSWERED
    assert "rua moi ngay" not in result.assistant_message.content
    assert _counts()["simple_claim_uncited"] == 1


def _source(doc: int, text: str) -> Any:
    return replace(hit(text), chunk_id=UUID(int=100 + doc), document_id=UUID(int=doc))


def test_a_claim_its_own_source_contradicts_is_dropped_when_the_answer_passed() -> None:
    hits = (
        _source(1, "Quy dinh xe tai. Tai trong toi da cua xe tai la 2.500 kg."),
        _source(2, "Quy dinh day cap. Day cap duoc kiem tra 4 lan moi quy."),
    )
    draft = (
        "Tai trong toi da cua xe tai la 2.500 kg [SOURCE_1]. "
        "Day cap duoc kiem tra 4 lan moi quy [SOURCE_2]. "
        "Xe tai duoc kiem tra 4 lan moi quy [SOURCE_1]."
    )
    off, _ = _ask(draft, hits=hits)
    GLOBAL_METRICS.reset()
    on, _ = _ask(draft, hits=hits, **ON)

    assert off.grounding_status == on.grounding_status == GroundingStatus.ANSWERED
    assert "Xe tai duoc kiem tra" in off.assistant_message.content
    assert "Xe tai duoc kiem tra" not in on.assistant_message.content
    assert "Day cap duoc kiem tra 4 lan" in on.assistant_message.content
    assert _counts()["simple_claim_own_sources"] == 1


def test_only_a_cited_sentence_is_verified_with_the_flag() -> None:
    content = "Kho mo luc 7 gio. [1] Bai xe o tang ham."

    plain = answer_segments(content, question="Kho mo luc may gio?", citation_ids=[1])
    flagged = answer_segments(
        content, question="Kho mo luc may gio?", citation_ids=[1], cited_only=True
    )

    assert [s["kind"] for s in plain] == ["verified", "verified"]
    assert [s["kind"] for s in flagged] == ["verified", "unverified"]
