"""The retrieval gate's own logic, on made-up ranks. What needs PostgreSQL and e5 runs in
.github/workflows/retrieval-gate.yml."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from scripts.eval import retrieval_gate as gate

ROOT = Path(__file__).resolve().parents[2]


def _result(ranks: dict[str, int | None], out_of_prompt: tuple[str, ...] = (), **changed) -> dict:
    return {
        "commit": "abc1234",
        "inputs": "same",
        "chunks": 143,
        "searches": 135,
        "rank": ranks,
        "in_prompt": {q: rank is not None and q not in out_of_prompt for q, rank in ranks.items()},
        "pairs": 18,
        "conclusive": 18,
        "leaks": [],
        **changed,
    }


RANKING = "ranking\n" * 20
BASE = _result({"Q1": 1, "Q2": 2, "Q3": 3, "Q4": None})


def _row(page: str, name: str) -> str:
    return next(line for line in page.splitlines() if line.startswith(f"| {name}"))


# --- what moved -------------------------------------------------------------------------------


def test_a_lost_passage_is_lost_and_dropped() -> None:
    moved = gate.moves(BASE, _result({"Q1": 1, "Q2": None, "Q3": 3, "Q4": None}))
    assert moved == {"lost": ["Q2"], "gained": [], "dropped": ["Q2"], "rose": []}


def test_a_lower_rank_is_caught_when_the_passage_stays_in_the_prompt() -> None:
    now = _result({"Q1": 4, "Q2": 2, "Q3": 3, "Q4": None})
    assert gate.moves(BASE, now) == {"lost": [], "gained": [], "dropped": ["Q1"], "rose": []}
    page = gate.render(now, BASE)
    assert _row(page, "Rank dropped") == "| Rank dropped | 1 | Q1 (1 to 4) |"
    assert _row(page, "Recall@5") == "| Recall@5 | 0.750 | 0.750 | +0.000 |"
    assert _row(page, "MRR@10") == "| MRR@10 | 0.458 | 0.271 | -0.188 |"


def test_a_passage_can_leave_the_prompt_at_the_same_rank() -> None:
    # e.g. fewer chunks per document
    now = _result({"Q1": 1, "Q2": 2, "Q3": 3, "Q4": None}, out_of_prompt=("Q3",))
    assert gate.moves(BASE, now) == {"lost": ["Q3"], "gained": [], "dropped": [], "rose": []}


def test_found_again_and_risen() -> None:
    now = _result({"Q1": 1, "Q2": 1, "Q3": 3, "Q4": 9})
    assert gate.moves(BASE, now) == {
        "lost": [], "gained": ["Q4"], "dropped": [], "rose": ["Q2", "Q4"],
    }  # fmt: skip
    assert _row(gate.render(now, BASE), "Rank rose").endswith("Q2 (2 to 1), Q4 (not found to 9) |")


def test_recall_counts_the_first_five_chunks() -> None:
    assert gate.scores(_result({"Q1": 5, "Q2": 6, "Q3": 10, "Q4": None}))["Recall@5"] == 0.25


def test_the_same_result_moves_nothing() -> None:
    assert not any(gate.moves(BASE, BASE).values())


# --- the report -------------------------------------------------------------------------------


@pytest.mark.parametrize(("found", "said"), [(98, True), (97, False)])
def test_a_recall_near_the_top_is_said_to_hide_drops(found: int, said: bool) -> None:
    ranks = {f"Q{n}": 1 if n <= found else None for n in range(1, 101)}
    assert (gate.NEAR_TOP in gate.render(_result(ranks), None)) is said


def test_without_a_baseline_the_scores_are_shown_and_nothing_is_compared() -> None:
    page = gate.render(BASE, None)
    assert "No baseline yet" in page
    assert _row(page, "Recall@5") == "| Recall@5 | - | 0.750 | - |"
    assert "Rank dropped" not in page


@pytest.mark.parametrize("change", [{"inputs": "other"}, {"rank": {"Q1": 1}}])
def test_other_questions_gold_or_corpus_are_not_compared(change: dict) -> None:
    page = gate.render({**BASE, **change}, BASE)
    assert "changed since the baseline" in page
    assert "Rank dropped" not in page


def test_the_report_warns_what_the_gold_is_not_for() -> None:
    page = gate.render(BASE, BASE)
    assert "pages that EAKA's own reviewed answers cited" in page
    assert "retrieval-scores.md" in page


def test_leaks_are_listed_with_what_was_checked() -> None:
    clean = gate.render(BASE, BASE)
    assert "Permission leaks: **0** in 135 searches; 18 of 18 permission pairs conclusive" in clean
    leaking = {**BASE, "leaks": ["RBD-01: staff saw RBAC-MGR-001"]}
    page = gate.render(leaking, BASE)
    assert "Permission leaks: **1** in" in page
    assert "RBD-01: staff saw RBAC-MGR-001" in page


def test_fewer_conclusive_pairs_than_the_baseline_are_said() -> None:
    said = "The baseline had 18 conclusive pairs"
    assert said in gate.render({**BASE, "conclusive": 17}, BASE)
    # The pairs have their own questions: they compare even when the UAT gold changed.
    assert said in gate.render({**BASE, "conclusive": 17, "inputs": "other"}, BASE)
    assert said not in gate.render(BASE, BASE)
    assert "conclusive pairs" not in gate.render({**BASE, "conclusive": 17}, None)


def test_no_conclusive_pair_means_the_leaks_were_not_tested() -> None:
    assert gate.NOT_TESTED in gate.render({**BASE, "conclusive": 0}, None)
    assert gate.NOT_TESTED not in gate.render({**BASE, "conclusive": 1}, None)


# --- red or green -----------------------------------------------------------------------------


def _compare(tmp_path: Path, monkeypatch, result: dict, commits=()) -> int:
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps(BASE), encoding="utf-8")
    monkeypatch.setattr(gate, "BASELINE", baseline)
    monkeypatch.setattr(gate, "baseline_commits", lambda base: list(commits))
    (tmp_path / "result.json").write_text(json.dumps(result), encoding="utf-8")
    code = gate.main(
        ["compare", str(tmp_path / "result.json"), "--report", str(tmp_path / "report.md")]
    )
    assert (tmp_path / "report.md").read_text(encoding="utf-8").startswith("# Retrieval gate")
    assert json.loads(baseline.read_text(encoding="utf-8")) == BASE
    return code


def _hundred(moved: dict[int, int | None] | None = None, out=(), questions: int = 100) -> dict:
    """Every question at rank 1 and in the prompt, except those named."""
    ranks = dict.fromkeys(range(questions), 1) | (moved or {})
    return _result({f"Q{n}": r for n, r in ranks.items()}, tuple(f"Q{n}" for n in out))


# Lost and gained at an unchanged rank, so the MRR limit stays out of it.
@pytest.mark.parametrize(
    ("lost", "gained", "limits"),
    [
        (1, 0, []),
        (2, 1, []),
        (2, 0, ["net"]),
        (3, 2, ["lost"]),
        (3, 1, ["net", "lost"]),
        (5, 5, ["lost"]),
    ],
)
def test_the_limits_on_lost_questions(lost: int, gained: int, limits: list[str]) -> None:
    before, now = _hundred(out=range(50, 50 + gained)), _hundred(out=range(lost))
    said = {
        "net": f"Net loss from the prompt: {lost - gained} questions (red from 2)",
        "lost": f"Lost from the prompt: {lost} questions, whatever was gained (red from 3)",
    }
    assert gate.red(now, before) == [said[limit] for limit in limits]


@pytest.mark.parametrize(
    ("questions", "moved", "is_red"),
    [
        (100, {0: 2, 1: 2, 2: 2}, False),  # exactly 0.015: the limit is "more than"
        (99, {0: 2, 1: 2, 2: 2}, True),  # 0.01515
        (99, {0: None}, False),  # one question alone cannot do it: 0.0101
        (99, {0: None, 1: 2}, True),
    ],
)
def test_the_limit_on_mrr(questions: int, moved: dict, is_red: bool) -> None:
    before, now = _hundred(questions=questions), _hundred(moved, questions=questions)
    why = gate.red(now, before)
    assert len(why) == is_red
    assert all(reason.startswith("MRR@10 fell by 0.0152 (red above 0.015)") for reason in why)


def test_a_gain_is_not_red() -> None:
    assert gate.red(_hundred(), _hundred({n: None for n in range(9)})) == []


def test_the_limits_need_a_baseline_to_compare_with() -> None:
    nothing = _result(dict.fromkeys(BASE["rank"]))
    assert gate.red(nothing, None) == []
    assert gate.red({**nothing, "inputs": "other"}, BASE) == []
    assert len(gate.red(nothing, BASE)) == 3


def test_the_report_says_first_why_it_is_red() -> None:
    now = {**_result(dict.fromkeys(BASE["rank"])), "leaks": ["RBD-01: staff saw X"]}
    top = gate.render(now, BASE, ["1111111 gives no reason"]).split("| |")[0]
    assert "**Red, because:**" in top
    for reason in ("Permission leaks: 1", "Net loss", "MRR@10 fell", "Lost from", "1111111 gives"):
        assert f"\n- {reason}" in top
    assert "No conclusive permission pair" in gate.render({**BASE, "conclusive": 0}, BASE)
    green = gate.render(BASE, BASE)
    assert "**Green.**" in green
    assert "Red, because" not in green


def test_a_small_drop_is_reported_and_stays_green(tmp_path: Path, monkeypatch) -> None:
    now = _result(BASE["rank"], out_of_prompt=("Q3",))
    assert _compare(tmp_path, monkeypatch, now) == 0
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert _row(report, "Lost from the prompt") == "| Lost from the prompt | 1 | Q3 (3 to 3) |"


def test_a_large_drop_is_red(tmp_path: Path, monkeypatch) -> None:
    assert _compare(tmp_path, monkeypatch, _result(dict.fromkeys(BASE["rank"]))) == 1


def test_a_leak_is_red(tmp_path: Path, monkeypatch) -> None:
    leaking = {**BASE, "leaks": ["RBD-01: staff saw RBAC-MGR-001"]}
    assert _compare(tmp_path, monkeypatch, leaking) == 1


@pytest.mark.parametrize(("conclusive", "code"), [(0, 1), (1, 0)])
def test_no_leak_is_worth_nothing_when_nobody_found_anything(
    tmp_path: Path, monkeypatch, conclusive: int, code: int
) -> None:
    assert _compare(tmp_path, monkeypatch, {**BASE, "conclusive": conclusive}) == code


def test_a_baseline_changed_against_the_rule_is_red(tmp_path: Path, monkeypatch) -> None:
    commits = [("1111111", [gate.BASELINE_PATH, "app/retrieval/fusion.py"], "why")]
    assert _compare(tmp_path, monkeypatch, BASE, commits) == 1


# --- the baseline -----------------------------------------------------------------------------


def test_a_baseline_commit_changes_nothing_else_and_says_why() -> None:
    alone = [gate.BASELINE_PATH]
    signed = "Co-Authored-By: Someone <x@example.test>\n"
    assert gate.baseline_problems([("1111111", alone, f"A new chunk size.\n\n{signed}")]) == []
    assert "no reason" in gate.baseline_problems([("2222222", alone, signed)])[0]
    mixed = [("3333333", [*alone, "app/core/config.py"], "why")]
    assert "app/core/config.py" in gate.baseline_problems(mixed)[0]


def test_measure_refuses_to_write_the_baseline(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "BASELINE", tmp_path / "baseline.json")  # not there yet
    monkeypatch.setattr(gate, "measure", lambda commit: pytest.fail("it measured"))
    with pytest.raises(SystemExit, match="never writes the baseline"):
        gate.main(["measure", "--commit", "abc", "--out", str(tmp_path / "x/../baseline.json")])


# --- which pull requests ----------------------------------------------------------------------


@pytest.fixture
def pull_request(tmp_path: Path, monkeypatch):
    """A repository whose HEAD is the merge of a branch, as actions/checkout leaves it. Returns a
    function that commits files on the branch and merges it."""

    if shutil.which("git") is None:
        pytest.skip("git is not installed")

    def git(*args: str) -> None:
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.test")
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True, capture_output=True)

    def commit(files: dict[str, str | None], message: str) -> None:
        for name, text in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else path.write_text(text, encoding="utf-8")
        git("add", "-A")
        git("commit", "-m", message)

    def build(*commits: tuple[dict[str, str | None], str]) -> None:
        git("init", "-b", "main")
        start = {"README.md": "a", "app/retrieval/base.py": "x", "app/retrieval/fusion.py": RANKING}
        commit(start, "start")
        git("switch", "-c", "work")
        for files, message in commits:
            commit(files, message)
        git("switch", "main")
        commit({"app/retrieval/other.py": "someone else's"}, "main moved on")
        git("merge", "--no-ff", "-m", "merge", "work")

    monkeypatch.setattr(gate, "ROOT", tmp_path)
    return build


def test_a_change_beside_retrieval_does_not_run_it(pull_request, capsys) -> None:
    pull_request(({"frontend/src/App.tsx": "x", "docs/RAG.md": "x"}, "docs"))
    assert gate.main(["changed"]) == 0
    assert capsys.readouterr().out == "run=false\n"


@pytest.mark.parametrize(
    "files",
    [
        {"app/retrieval/fusion.py": "ranking, changed"},
        # moved away: git shows a rename under its new name only
        {"app/retrieval/fusion.py": None, "app/ranking.py": RANKING},
        {"app/core/permissions.py": "x"},
        {"requirements.lock": "x"},
    ],
)
def test_a_change_to_retrieval_runs_it(pull_request, capsys, files: dict) -> None:
    pull_request((files, "change"))
    assert gate.main(["changed"]) == 0
    assert capsys.readouterr().out == "run=true\n"


def test_the_commits_that_touch_the_baseline(pull_request) -> None:
    both = {gate.BASELINE_PATH: "2", "app/core/config.py": "x"}
    pull_request(
        ({"README.md": "b"}, "docs"),
        ({gate.BASELINE_PATH: "1"}, "test(eval): new baseline\n\nThe chunk size changed."),
        (both, "feat: sneak it in"),
    )
    commits = gate.baseline_commits(gate.BASE)
    assert [files for _, files, _ in commits] == [
        ["app/core/config.py", gate.BASELINE_PATH],
        [gate.BASELINE_PATH],
    ]
    assert [body.strip() for _, _, body in commits] == ["", "The chunk size changed."]


@pytest.mark.repo_layout(".github/workflows", "eval-data/uat", "uat/corpus-v2", "requirements.lock")
def test_every_watched_path_exists() -> None:
    # A renamed module would leave the gate without a word.
    assert [path for path in gate.WATCHED if not (ROOT / path).exists()] == []


@pytest.mark.repo_layout(".github/workflows")
def test_the_workflow_runs_every_step_only_after_the_filter() -> None:
    workflow = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "retrieval-gate.yml").read_text(encoding="utf-8")
    )
    trigger = workflow[True]  # YAML 1.1 reads the key `on` as True
    assert "paths" not in trigger["pull_request"]  # a skipped workflow would hang as pending
    checkout, changed, *rest = workflow["jobs"]["retrieval"]["steps"]
    assert checkout["with"]["fetch-depth"] == 0
    assert changed["id"] == "changed"
    assert rest
    assert all("steps.changed.outputs.run == 'true'" in step.get("if", "") for step in rest)


# --- measuring, the parts without a database ---------------------------------------------------


def test_ids_are_the_same_in_every_run() -> None:
    assert str(gate.fixed_id("ND-HR-002")) == "1f7b6261-cb94-5f33-b9dd-5aae96452eb9"
    first, again = gate.numbered_ids("ND-HR-002"), gate.numbered_ids("ND-HR-002")
    ids = [first() for _ in range(3)]
    assert ids == [again() for _ in range(3)]
    assert len({*ids, gate.numbered_ids("ND-HR-003")()}) == 4


def test_who_may_read_a_document() -> None:
    assert gate.readers("ORGANIZATION", grants=()) == set(gate.ACCOUNTS)
    assert gate.readers("PRIVATE", grants=("manager",)) == {"admin", "manager"}
    assert gate.readers("DEPARTMENT", grants=()) == {"admin", "ops"}
    with pytest.raises(ValueError):
        gate.readers("PUBLIC", grants=())


def test_ranks_come_from_the_question_records() -> None:
    def record(asked: str, ranks: list[int], *selected: bool, has_gold: bool = True) -> str:
        chosen = [{"gold": gold, "text": "a line\u2028separator"} for gold in selected]
        fields = {"kind": "question", "asked": asked, "has_gold": has_gold, "gold_ranks": ranks}
        return json.dumps({**fields, "selected": chosen}, ensure_ascii=False)

    questions = {"Q1": "một", "Q2": "hai", "Q3": "ba"}
    trace = "\n".join([record("một", [2, 5], False, True), record("hai", [7], False),
                       record("ba", [])]) + "\n"  # fmt: skip
    assert gate.ranks(trace, questions) == (
        {"Q1": 2, "Q2": 7, "Q3": None},
        {"Q1": True, "Q2": False, "Q3": False},
    )
    # Without gold nothing can be found: that is a broken run, not a rank.
    for more in ("", record("bốn", [], has_gold=False)):
        with pytest.raises(SystemExit, match="Q4"):
            gate.ranks(trace + more, {**questions, "Q4": "bốn"})


async def _hits(**_) -> SimpleNamespace:
    return SimpleNamespace(hits=[SimpleNamespace(document_id=code) for code in "ba"])


def test_every_layer_is_watched_for_documents() -> None:
    import asyncio

    seen: set = set()
    layer = SimpleNamespace(retrieve=_hits)
    gate.watch(layer, seen)
    assert len(asyncio.run(layer.retrieve(query="x")).hits) == 2
    assert seen == {"a", "b"}
