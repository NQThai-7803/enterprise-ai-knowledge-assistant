"""scripts/diagnostics/layer_analysis.py (Viec 7): the first layer that failed, per item."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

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


def _trace_file(folder: Path, date: str, records: list[dict[str, Any]]) -> str:
    """One simple_trace file: per question asked, its drafts, then its question record."""
    lines = []
    for record in records:
        lines += [{"asked": ITEM["question"], **draft} for draft in record["drafts"]]
        lines.append({"asked": ITEM["question"], **record["question"]})
    path = folder / f"simple_trace-{date}.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")
    return str(path)


CUT = _trace([("DOC-1", OTHER, True, True), ("DOC-1", GOLD, True, False)],
             [_draft("__NO_ANSWER__", "llm_refused", [OTHER])])  # fmt: skip
ABSENT = _trace([("DOC-1", OTHER, True, True)], [_draft("__NO_ANSWER__", "llm_refused", [OTHER])])
READ = _trace([("DOC-1", GOLD, True, True)], [_draft("__NO_ANSWER__", "llm_refused", [GOLD])])


def test_one_question_on_two_dates_is_read_from_the_trace_of_each_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = [{**ITEM, "id": f"X-{n}", "as_of": f"2030-0{n}-15"} for n in (1, 2)]
    monkeypatch.setattr(la.cv3, "load_set", lambda _: items)
    monkeypatch.setattr(la, "ROOT", tmp_path / "repo")
    row = {"category": "false_refusal", "grounding_status": "NO_ANSWER"}
    graded = tmp_path / "graded.json"
    graded.write_text(json.dumps({"base": [{"id": i["id"], **row} for i in items]}), "utf-8")
    first = _trace_file(tmp_path, "2030-01-15", [CUT])
    second = _trace_file(tmp_path, "2030-02-15", [ABSENT])
    la.main(["--set", "s.yaml", "--graded", str(graded), "--run", "base",
             "--trace", f"{first},{second}", "--out", str(tmp_path / "out")])  # fmt: skip
    rows = json.loads((tmp_path / "out" / "layers.json").read_text("utf-8"))["items"]
    assert [r["layer"] for r in rows] == ["retrieval_selection", "retrieval_recall"]


def test_a_question_asked_again_after_a_failure_is_read_from_its_last_record(
    tmp_path: Path,
) -> None:
    one = [{**ITEM, "as_of": "2030-01-15"}]
    pair = [{**ITEM, "id": f"X-{n}", "as_of": "2030-01-15"} for n in (1, 2)]
    traces = la.load_traces(_trace_file(tmp_path, "2030-01-15", [ABSENT, READ]))
    assert la.by_item(one, traces)["X-1"]["question"]["top"][0]["text"] == GOLD
    texts = {i: r["question"]["top"][0]["text"] for i, r in la.by_item(pair, traces).items()}
    assert texts == {"X-1": OTHER, "X-2": GOLD}  # two items: in the order they were asked
