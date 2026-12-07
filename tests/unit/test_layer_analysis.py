"""scripts/diagnostics/layer_analysis.py (Viec 7): the first layer that failed, per item."""

from __future__ import annotations

from typing import Any

from scripts.diagnostics import layer_analysis as la

ITEM = {"id": "X-1", "group": "A", "expect": "ANSWER", "question": "Phí gửi xe máy là bao nhiêu?",
        "documents": ["DOC-1"], "required": ["5.000 đồng"]}  # fmt: skip
GOLD = "Phí gửi xe máy: 5.000 đồng mỗi lượt."
OTHER = "Phí gửi ô tô: 30.000 đồng mỗi lượt."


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
    chunks = [("DOC-1", OTHER, True, True), ("DOC-1", GOLD, False, False)]  # version filter
    trace = _trace(chunks, [_draft("__NO_ANSWER__", "llm_refused", [OTHER])])
    detail = la.analyse(ITEM, {"category": "false_refusal", "grounding_status": "NO_ANSWER"}, trace)
    assert detail["layer"] == "retrieval_selection"
    assert detail["retrieval"]["dropped_by_version_filter"] == [2]


def test_a_draft_with_the_value_turned_into_no_answer_is_a_verification_failure() -> None:
    rejected = _draft("Phí là 5.000 đồng [SOURCE_1].", "claim_unsupported", [GOLD])
    trace = _trace([("DOC-1", GOLD, True, True)], [rejected])
    assert _layer("false_refusal", "NO_ANSWER", trace) == "verification"


def test_the_value_in_the_prompt_but_not_in_any_draft_is_a_generation_failure() -> None:
    trace = _trace([("DOC-1", GOLD, True, True)],
                   [_draft("Phí là 30.000 đồng [SOURCE_1].", "answered", [GOLD])])  # fmt: skip
    assert _layer("wrong", "ANSWERED", trace, missing=["5.000 đồng"]) == "generation"


def test_a_right_answer_graded_wrong_is_left_to_grading_and_no_record_is_a_gate() -> None:
    trace = _trace([("DOC-1", GOLD, True, True)],
                   [_draft("Phí là 5.000 đồng [SOURCE_1].", "answered", [GOLD])])  # fmt: skip
    assert _layer("wrong", "ANSWERED", trace, documents_ok=False) == "grading"
    assert _layer("false_refusal", "NO_ANSWER", None) == "gate"
    assert _layer("correct", "ANSWERED", trace) is None
