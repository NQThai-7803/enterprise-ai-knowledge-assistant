"""scripts/diagnostics/layer_analysis.py (Viec 7): the first layer that failed, per item."""

from __future__ import annotations

from typing import Any

from scripts.diagnostics import layer_analysis as la

ITEM = {"id": "X-1", "group": "A", "expect": "ANSWER",
        "question": "Tiền ăn trưa mỗi ngày được hỗ trợ ra sao?",
        "documents": ["DOC-1"], "required": ["45.000 đồng"]}  # fmt: skip
GOLD = "Hỗ trợ ăn trưa: 45.000 đồng cho mỗi ngày công."
OTHER = "Hỗ trợ đi lại: 300.000 đồng cho mỗi tháng."


def _trace(chunks: list[tuple[str, str, bool, bool]], drafts: list[dict[str, Any]]) -> dict:
    top = [{"rank": n, "code": code, "applies": applies, "selected": selected, "text": text}
           for n, (code, text, applies, selected) in enumerate(chunks, 1)]  # fmt: skip
    question = {"kind": "question", "top": top, "retrieved_before_filter": len(top),
                "retrieved": sum(c["applies"] for c in top), "llm_calls": len(drafts),
                "prompt_tokens": [], "no_answer_reason": None}  # fmt: skip
    return {"question": question, "drafts": drafts}


def _draft(text: str, outcome: str, sources: list[str]) -> dict[str, Any]:
    return {"attempt": 1, "draft": text, "outcome": outcome, "final": True, "sentences": [],
            "similarities": [], "sources": [{"text": s} for s in sources]}  # fmt: skip


def _layer(category: str, status: str, trace: dict | None, **row: Any) -> str | None:
    graded = {"category": category, "grounding_status": status, "missing": [],
              "conflicting": [], "cited": ["DOC-1"]} | row  # fmt: skip
    return la.analyse(ITEM, graded, trace)["layer"]


def test_a_value_in_no_retrieved_chunk_is_a_retrieval_recall_failure() -> None:
    trace = _trace(
        [("DOC-1", OTHER, True, True)], [_draft("__NO_ANSWER__", "llm_refused", [OTHER])]
    )
    assert _layer("false_refusal", "NO_ANSWER", trace) == "retrieval_recall"


def test_a_value_retrieved_but_cut_before_the_prompt_is_a_selection_failure() -> None:
    chunks = [("DOC-1", OTHER, True, True), ("DOC-1", GOLD, True, False)]  # 2 per document
    trace = _trace(chunks, [_draft("__NO_ANSWER__", "llm_refused", [OTHER])])
    detail = la.analyse(ITEM, {"category": "false_refusal", "grounding_status": "NO_ANSWER"}, trace)
    assert detail["layer"] == "retrieval_selection"
    assert detail["retrieval"]["gold_ranks_top20"] == [2]


def test_a_draft_with_the_value_turned_into_no_answer_is_a_verification_failure() -> None:
    rejected = _draft("Hỗ trợ 45.000 đồng [SOURCE_1].", "claim_unsupported", [GOLD])
    trace = _trace([("DOC-1", GOLD, True, True)], [rejected])
    assert _layer("false_refusal", "NO_ANSWER", trace) == "verification"


def test_the_value_in_the_prompt_but_not_in_any_draft_is_a_generation_failure() -> None:
    trace = _trace([("DOC-1", GOLD, True, True)],
                   [_draft("Hỗ trợ 300.000 đồng [SOURCE_1].", "answered", [GOLD])])  # fmt: skip
    assert _layer("wrong", "ANSWERED", trace, missing=["45.000 đồng"]) == "generation"


def test_a_right_answer_graded_wrong_is_left_to_grading_and_no_record_is_a_gate() -> None:
    trace = _trace([("DOC-1", GOLD, True, True)],
                   [_draft("Hỗ trợ 45.000 đồng [SOURCE_1].", "answered", [GOLD])])  # fmt: skip
    assert _layer("wrong", "ANSWERED", trace, documents_ok=False) == "grading"
    assert _layer("wrong", "ANSWERED", trace, forbidden_stated=["<script"]) == "generation"
    assert _layer("false_refusal", "NO_ANSWER", None) == "gate"
    assert _layer("correct", "ANSWERED", trace) is None


def test_a_value_only_in_a_version_not_in_effect_is_a_recall_failure() -> None:
    trace = _trace([("DOC-1", OTHER, True, True), ("DOC-1", GOLD, False, False)],
                   [_draft("__NO_ANSWER__", "llm_refused", [OTHER])])  # fmt: skip
    assert _layer("false_refusal", "NO_ANSWER", trace) == "retrieval_recall"


def test_a_partial_answer_that_does_not_say_what_is_missing_is_a_generation_failure() -> None:
    partial = {**ITEM, "expect": "PARTIAL"}
    trace = _trace([("DOC-1", GOLD, True, True)],
                   [_draft("Hỗ trợ 45.000 đồng [SOURCE_1].", "answered", [GOLD])])  # fmt: skip
    row = {"category": "wrong", "grounding_status": "ANSWERED", "missing": [], "conflicting": []}
    assert (
        la.analyse(partial, row | {"says_what_is_missing": False}, trace)["layer"] == "generation"
    )
    assert la.analyse(partial, row | {"says_what_is_missing": True}, trace)["layer"] == "grading"


def test_a_conflict_the_gold_answer_states_too_is_left_to_grading() -> None:
    text = "Bản cũ áp dụng từ 15/02/2024; bản mới thay thế kể từ 30/06/2025."
    dated = {**ITEM, "required": ["30/06/2025"], "answer": text}
    trace = _trace([("DOC-1", text, True, True)], [_draft(text, "answered", [text])])
    conflict = sorted(la.gold_conflicts(dated))
    assert conflict  # the grader calls the other date a conflict
    row = {"category": "wrong", "grounding_status": "ANSWERED", "missing": []}
    assert la.analyse(dated, row | {"conflicting": conflict}, trace)["layer"] == "grading"
    other = row | {"conflicting": ["2025-01-01 date"]}
    assert la.analyse(dated, other, trace)["layer"] == "generation"
