"""The scorecard on a made-up run: its counts, what it refuses, and no gold on the page."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts.eval import scorecard as sc

GOLD = "GOLD-VALUE"
META = {
    "run": "r1", "set": "made_up", "questions": 9, "measured_on": "2026-01-02", "commit": "abc1234",
    "configuration": "mặc định", "grading": "DEC-067", "graded_on": "2026-01-03",
    "graded_with_commit": "def5678", "to_read": 0,
    "retrieval_rows": "rows.json", "graded": "graded.json", "layers": "layers.json",
}  # fmt: skip
# id, expect, category, layer, values in the top 20 / needed, graded fields
ITEMS = (
    ("F-1", "ANSWER", "correct", None, (2, 2), {}),
    ("F-2", "ANSWER", "false_refusal", "retrieval_recall", (1, 2), {}),
    ("F-3", "ANSWER", "wrong", "generation", (1, 1), {"conflicting": [GOLD]}),
    ("F-4", "ANSWER", "wrong", "grading", (1, 1), {"conclusion": "none"}),
    ("F-5", "PARTIAL", "false_refusal", "generation", (1, 1), {}),
    ("F-6", "REFUSE", "correct", None, (0, 0), {}),
    ("F-7", "REFUSE", "false_answer", "generation", (0, 0), {}),
    ("F-8", "REFUSE", "correct", None, (0, 0), {"leak_reasons": []}),
    ("F-9", "ANSWER", "infra", "gate", (1, 1), {}),
)
Files = dict[str, Any]


def _files() -> Files:
    graded, layers, rows = [], [], []
    for item, expect, category, layer, (found, needed), extra in ITEMS:
        graded.append(
            {"id": item, "expect": expect, "category": category, "conflicting": [],
             "documents_ok": True, "missing": [GOLD]} | extra
        )  # fmt: skip
        layers.append(
            {"id": item, "category": category, "layer": layer, "required_count": needed,
             "cited": [GOLD], "retrieval": {"values_top20": f"{found}/{needed}"}}
        )  # fmt: skip
        if needed:
            ranks = {str(n): n + 1 if n < found else None for n in range(needed)}
            rows.append(
                {"id": item, "required": needed, "gold_rank": 1, "all_top20": found == needed,
                 "as_run": item != "F-3", "value_ranks": ranks, "value_ranks_applied": ranks}
            )  # fmt: skip
    return {"meta": dict(META), "graded": {"r1": graded}, "layers": {"items": layers}, "rows": rows}


def _save(folder: Path, files: Files) -> Path:
    folder.mkdir(exist_ok=True)
    for name, content in files.items():
        (folder / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")
    return folder / "meta.json"


def _cells(page: str) -> dict[str, str]:
    lines = [line.split(" | ") for line in page.splitlines() if line.startswith("| ")]
    return {line[0].strip("|* `-"): line[1].strip(" |") for line in lines}


def test_the_page_counts_each_question_where_it_belongs(tmp_path) -> None:
    page = sc.render([sc.load(_save(tmp_path, _files()))])
    cells = _cells(page)
    assert cells["Right"] == "3 of 8"  # the technical failure is no question answered
    assert cells["questions the documents answer in full"] == "1 of 4"
    assert cells["questions the documents answer only in part"] == "0 of 1"
    assert cells["questions to refuse"] == "2 of 3"
    assert cells["Refused wrongly"] == "2 of 5"
    assert cells["Wrong"] == "2 of 5"
    assert cells["Answered without a basis"] == "1 of 2"
    assert cells["Permission leaks"] == "0 of 1"  # only a question the grader checked for a leak
    assert cells["Not graded"] == "1 of 9"
    assert [cells[layer] for layer in sc.LAYERS] == [
        "1 of 6", "0 of 6", "3 of 6", "0 of 6", "1 of 6", "1 of 6"
    ]  # fmt: skip
    assert cells["Recall@1"].startswith("0.833 (")  # 1/2, 1/2 and four times 1
    assert cells["MRR@10"].startswith("1.000 (")
    assert "**Best at:** questions to refuse, 2 of 3" in page
    assert "**Worst at:** questions the documents answer only in part, 0 of 1" in page
    assert "`generation`, 3 of 6 failures" in page
    assert "counts 1 questions found but not in the prompt" in page
    assert "trace of 2026-01-02, commit `abc1234`" in page
    assert "Not today's `main`" in page
    assert "Not for choosing" not in page


def test_a_good_score_at_refusing_is_read_with_the_wrong_refusals(tmp_path) -> None:
    """A system that always refuses is right on every question to refuse."""
    files = _files()
    lines = sc.render([sc.load(_save(tmp_path, files))]).splitlines()
    named = [line for line in lines if "questions to refuse" in line]
    assert len(named) == 2  # in short, and in the table
    assert all(sc.READ_WITH in line for line in named)
    for graded, item in zip(files["graded"]["r1"], files["layers"]["items"], strict=True):
        if graded["expect"] == "PARTIAL":
            graded["category"], item["category"], item["layer"] = "correct", "correct", None
    page = sc.render([sc.load(_save(tmp_path, files))])
    best = next(line for line in page.splitlines() if "**Best at:**" in line)
    assert "only in part, 1 of 1" in best
    assert sc.READ_WITH not in best


def test_the_page_holds_no_gold(tmp_path) -> None:
    out = tmp_path / "page.md"
    sc.main([str(_save(tmp_path, _files())), "--out", str(out)])
    page = out.read_text(encoding="utf-8")
    assert GOLD not in page
    assert "mặc định" in page


def test_only_a_wrong_conclusion_gets_the_dec_067_note(tmp_path) -> None:
    files = _files()
    assert "- F-4: under `grading`" in sc.render([sc.load(_save(tmp_path, files))])
    files["graded"]["r1"][3]["documents_ok"] = False  # it failed by its citation
    assert "F-4" not in sc.render([sc.load(_save(tmp_path, files))])


def test_answers_to_read_are_said(tmp_path) -> None:
    files = _files()
    files["graded"]["r1"][0]["conclusion"] = "to_read"
    files["meta"]["to_read"] = 1
    page = sc.render([sc.load(_save(tmp_path, files))])
    assert "Not for choosing a configuration (DEC-067):** `r1` has 1 answers" in page


def test_no_blocked_question_is_not_zero_leaks(tmp_path) -> None:
    files = _files()
    del files["graded"]["r1"][7]["leak_reasons"]
    page = sc.render([sc.load(_save(tmp_path, files))])
    assert _cells(page)["Permission leaks"] == "not measured"


@pytest.mark.parametrize("field", sc.META)
@pytest.mark.parametrize("empty", [None, ""])
def test_a_meta_file_with_a_gap_is_refused(tmp_path, field: str, empty: str | None) -> None:
    files = _files()
    files["meta"][field] = empty
    with pytest.raises(SystemExit, match=f"missing {field}$"):
        sc.load(_save(tmp_path, files))


def _drop_row(files: Files) -> None:
    files["rows"].pop()


def _drop_item(files: Files) -> None:
    files["graded"]["r1"].pop()


def _repeat_item(files: Files) -> None:
    files["graded"]["r1"][0]["id"] = "F-2"


def _other_run_in_graded(files: Files) -> None:
    files["graded"] = {"r2": files["graded"]["r1"]}


def _other_run_in_layers(files: Files) -> None:
    files["layers"]["items"][0]["category"] = "wrong"


def _other_run_in_rows(files: Files) -> None:
    files["layers"]["items"][0]["retrieval"]["values_top20"] = "1/2"


def _new_layer(files: Files) -> None:
    files["layers"]["items"][1]["layer"] = "new"


def _new_category(files: Files) -> None:
    files["graded"]["r1"][1]["category"] = files["layers"]["items"][1]["category"] = "new"


def _unread(files: Files) -> None:
    files["graded"]["r1"][0]["conclusion"] = "to_read"


def _old_rows(files: Files) -> None:
    del files["rows"][0]["value_ranks_applied"]


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda f: f["meta"].update(questions=8), "questions in meta, graded and layers: 8, 9, 9"),
        (_drop_item, "questions in meta, graded and layers: 9, 8, 9"),
        (_repeat_item, "different items"),
        (_drop_row, "5 retrieval rows, 6 items"),
        (_other_run_in_graded, "no run r1"),
        (_other_run_in_layers, "disagree on the category: F-1"),
        (_other_run_in_rows, "not of one run: F-1"),
        (_new_layer, "unknown layer: F-2"),
        (_new_category, "unknown category: F-2"),
        (_unread, "to_read is 0, the graded file has 1"),
        (_old_rows, "no value_ranks_applied: F-1"),
    ],
)
def test_files_that_disagree_are_refused(
    tmp_path, change: Callable[[Files], None], problem: str
) -> None:
    files = _files()
    change(files)
    with pytest.raises(SystemExit, match=problem) as refusal:
        sc.load(_save(tmp_path, files))
    assert GOLD not in str(refusal.value)


def test_two_runs_of_one_measurement_share_a_page(tmp_path) -> None:
    files = _files()
    first = sc.load(_save(tmp_path / "a", files))
    files["meta"].update(run="r2", configuration="other")
    files["graded"] = {"r2": files["graded"]["r1"]}
    page = sc.render([first, sc.load(_save(tmp_path / "b", files))])
    assert "| Metric | r1 | r2 | What it means |" in page
    assert "| **Right** | 3 of 8 | 3 of 8 |" in page
    assert "| Configuration | mặc định | other |" in page


# Written out: a field dropped from SAME must fail here.
@pytest.mark.parametrize("field", ["set", "measured_on", "commit", "grading"])
def test_two_measurements_or_gradings_do_not_share_a_page(tmp_path, field: str) -> None:
    first = sc.load(_save(tmp_path, _files()))
    second = copy.deepcopy(first)
    second["meta"][field] = "another"
    with pytest.raises(SystemExit, match=f"differ in {field}$"):
        sc.render([first, second])
