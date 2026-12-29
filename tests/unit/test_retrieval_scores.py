"""Recall@k, MRR and their intervals on made-up ranks."""

from __future__ import annotations

import json

import pytest

from scripts.eval import retrieval_scores as rs


@pytest.mark.parametrize(
    ("ranks", "k", "expected"),
    [
        ([2, 7], 1, 0.0),
        ([2, 7], 5, 0.5),
        ([2, 7], 10, 1.0),
        ([5], 5, 1.0),  # the rank k itself counts
        ([5], 4, 0.0),
        ([3, 3], 3, 1.0),  # two values in one chunk
        ([1, None], 20, 0.5),  # a value not found stays in the denominator
        ([None], 20, 0.0),
    ],
)
def test_recall_at_k(ranks: list[int | None], k: int, expected: float) -> None:
    assert rs.recall_at_k(ranks, k) == expected


def test_recall_at_k_refuses_what_it_cannot_score() -> None:
    with pytest.raises(ValueError):
        rs.recall_at_k([], 5)
    with pytest.raises(ValueError):
        rs.recall_at_k([1], 0)


@pytest.mark.parametrize(
    ("ranks", "cutoff", "expected"),
    [([7, 2], 20, 0.5), ([None, 4], 20, 0.25), ([None], 20, 0.0), ([11], 10, 0.0)],
)
def test_reciprocal_rank(ranks: list[int | None], cutoff: int, expected: float) -> None:
    assert rs.reciprocal_rank(ranks, cutoff) == expected


def test_the_interval_is_repeatable_and_holds_the_mean() -> None:
    scores = [0.0, 0.5, 1.0, 1.0, 1.0, 0.0, 1.0, 0.5]
    low, high = rs.bootstrap_interval(scores)
    assert (low, high) == rs.bootstrap_interval(scores)
    assert 0 <= low < sum(scores) / len(scores) < high <= 1
    assert rs.bootstrap_interval([1.0, 1.0]) == (1.0, 1.0)


def test_each_question_weighs_the_same() -> None:
    rows = [{"r": {"0": 1}}, {"r": {"0": None, "1": None, "2": None}}]
    assert rs.score(rows, "r", (5,), 20)["Recall@5"]["mean"] == 0.5  # not 1 value of 4


def _row(**changes: object) -> dict[str, object]:
    row = {"id": "X-1", "required": 2, "gold_rank": 2, "all_top20": True}
    return {**row, "value_ranks": {"0": 2, "1": 7}, **changes}


def test_ranks_that_disagree_with_the_old_fields_are_refused() -> None:
    rs.check([_row()])
    for wrong in ({"gold_rank": 7}, {"all_top20": False}, {"required": 3}):
        with pytest.raises(SystemExit, match="X-1"):
            rs.check([_row(**wrong)])


def test_the_report_names_a_missing_ranking_and_no_item(tmp_path, capsys) -> None:
    path = tmp_path / "rows.json"
    path.write_text(json.dumps([_row()]), encoding="utf-8")
    rs.main([str(path)])
    out = capsys.readouterr().out
    assert "NOT_VERIFIED: the input has no `value_ranks_applied`." in out
    assert "| Recall@5 | 0.500 |" in out
    assert "X-1" not in out
