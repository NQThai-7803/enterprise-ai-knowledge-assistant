"""The measurement of table rows: private sets stay off GitHub and out of every repository, and a
question counts only when all of its rows are in the prompt. No database, no embedding model."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest

from app.core.config import Settings
from app.document_processing.chunking.factory import create_document_chunker
from app.document_processing.extraction_router import create_extraction_router
from scripts.eval import table_rows_retrieval as trr


@pytest.fixture
def private(tmp_path: Path) -> list[str]:
    """Arguments for a set that is not one of this repository's; reading it would fail."""
    return [
        "measure", "--round", "1",
        "--private-set", str(tmp_path / "set.yaml"), "--gold-rows", str(tmp_path / "rows.tsv"),
    ]  # fmt: skip


@pytest.mark.parametrize("value", ["true", "false", ""])
def test_a_private_set_never_runs_on_github(
    private: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", value)
    with pytest.raises(SystemExit, match="GitHub Actions"):
        trr.main([*private, "--out", str(tmp_path / "out.json")])


def test_a_copy_inside_the_repository_is_still_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What is public is a fixed list of names, not where the file lies."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    copy = trr.ROOT / "tests" / "acceptance" / "natural_dev_v1.yaml"
    with pytest.raises(SystemExit, match="GitHub Actions"):
        trr.main([
            "measure", "--round", "1", "--private-set", str(copy), "--gold-rows", str(copy),
            "--out", str(tmp_path / "out.json"),
        ])  # fmt: skip


@pytest.mark.parametrize("marker", ["folder", "file"])  # a clone, and a git worktree
def test_results_of_a_private_set_never_enter_a_repository(
    private: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    clone = tmp_path / "clone"
    clone.mkdir()
    if marker == "folder":
        (clone / ".git").mkdir()
    else:
        (clone / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
    for out in (clone / "out.json", clone / "not" / "there" / "yet" / "out.json"):
        with pytest.raises(SystemExit, match="inside a repository"):
            trr.main([*private, "--out", str(out)])
        assert not out.exists()


def test_results_of_a_private_set_never_enter_this_checkout(
    private: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also in an image that has the files without .git."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(SystemExit, match="inside a repository"):
        trr.main([*private, "--out", str(trr.ROOT / "docs" / "out.json")])


def test_a_private_set_needs_its_gold_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(SystemExit, match="--gold-rows"):
        trr.main([
            "measure", "--round", "1", "--private-set", str(tmp_path / "set.yaml"),
            "--out", str(tmp_path / "out.json"),
        ])  # fmt: skip


def test_the_guards_let_a_private_set_through_elsewhere(
    private: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It then goes on to read the set, which is not there."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(FileNotFoundError):
        trr.main([*private, "--out", str(tmp_path / "out.json")])


def test_a_private_run_stops_when_memory_is_low(monkeypatch: pytest.MonkeyPatch) -> None:
    assert 0 < trr.free_gb() < 4096
    monkeypatch.setattr(trr, "free_gb", lambda: 0.99)
    with pytest.raises(SystemExit, match="memory"):
        trr.stop_when_memory_is_low([trr.Item(trr.PRIVATE, "x", "staff", "?")])
    trr.stop_when_memory_is_low([trr.Item(trr.NATURAL, "x", "staff", "?")])


# --- the row list of natural_dev_v1 --------------------------------------------------------------


def test_every_listed_row_of_natural_dev_v1_is_one_row_of_its_document() -> None:
    settings = Settings(document_table_row_chunking_enabled=True, ocr_enabled=False)
    extractor, chunker = create_extraction_router(settings), create_document_chunker(settings)
    gold = trr.natural_gold_rows()
    documents = {doc.code: doc for doc in trr.corpus_v2().documents}
    rows, texts = {}, {}
    for code in sorted({row.document for row in gold}):
        chunks = chunker.chunk(extractor.extract(documents[code].file.read_bytes())).chunks
        rows[code] = [trr.Row(c.parent_index, c.text) for c in chunks if c.kind == "TABLE_ROW"]
        texts |= {f"{code}/{c.chunk_index}": c.text for c in chunks if c.kind == "TEXT"}
    places = trr.places_of(gold, rows, texts)
    assert Counter({q: len(p) for q, p in places.items()}) == {
        "ND-001": 6, "ND-002": 1, "ND-003": 5, "ND-004": 1, "ND-005": 1, "ND-007": 1, "ND-009": 1,
        "ND-011": 1, "ND-013": 1, "ND-015": 5, "ND-016": 1, "ND-017": 1, "ND-018": 1,
    }  # fmt: skip
    assert {q for q, p in places.items() if not trr.can_count(p)} == {"ND-001", "ND-003", "ND-015"}


# --- where a gold row is, and when a question counts ---------------------------------------------


def place(document: str, row: str, group: int, header: bool = True) -> trr.Place:
    return trr.Place(f"{document}/{group}#{row}", f"{document}/{group}", header)


@pytest.mark.parametrize(
    ("sources", "header", "expected"),
    [
        ({"A/1#x": "A/1"}, True, "row"),
        ({"A/1": "A/1"}, True, "text"),  # a plain line under its header line
        ({"A/1": "A/1"}, False, "text, no column names"),
        ({"A/1#y": "A/1"}, True, "other row"),  # another row took the place of the text
        ({"B/1": "B/1"}, True, "none"),
        ({}, True, "none"),
    ],
)
def test_where_a_gold_row_is(sources: dict[str, str], header: bool, expected: str) -> None:
    assert trr.state(place("A", "x", 1, header), sources) == expected


def test_a_question_with_two_gold_rows_needs_both() -> None:
    gold = [place("A", "x", 1), place("B", "y", 2)]
    assert trr.right_rows(gold, {"A/1#x": "A/1", "B/2#y": "B/2"})
    assert not trr.right_rows(gold, {"A/1#x": "A/1", "B/2": "B/2"})
    assert not trr.right_rows(gold, {"A/1#x": "A/1"})


def test_two_gold_rows_of_one_text_chunk_can_never_count() -> None:
    assert trr.can_count([place("A", "x", 1), place("B", "y", 2)])
    assert not trr.can_count([place("A", "x", 1), place("A", "y", 1)])
    # retrieval sends at most 2 chunks of one document
    assert not trr.can_count([place("A", "x", 1), place("A", "y", 2), place("A", "z", 3)])


def test_a_gold_row_is_found_by_whole_cells() -> None:
    gold = [trr.GoldRow("Q", "A", ("Loại: Đi muộn", "Mức: 1,0 – 1,5"))]
    right = trr.Row(0, "Bảng 1 | Loại: Đi muộn; Mức: 1,0 - 1,5; Ghi chú: không")
    others = [
        trr.Row(0, "Bảng 1 | Loại: Đi muộn; Mức: 1,0 - 1,55"),
        trr.Row(0, "Bảng 1 | Loại: Đi muộn nhiều lần; Mức: 1,0 - 1,5"),
    ]
    name, group = trr.name_of("A", right)
    for text, header in (("Loại Mức Ghi\nchú\nĐi muộn 1,0 - 1,5", True), ("Đi muộn 1,0", False)):
        found = trr.places_of(gold, {"A": [right, *others]}, {"A/0": text})
        assert found == {"Q": [trr.Place(name, group, header)]}
    for rows in (others, [right, right]):  # none, or more than one
        with pytest.raises(SystemExit, match="Q"):
            trr.places_of(gold, {"A": rows}, {})


def test_a_private_row_joins_its_lines_and_names_the_version_in_force(tmp_path: Path) -> None:
    path = tmp_path / "rows.tsv"
    head = "id\tdocument\tsection\tlabel_column\tlabel\tvalue_column\tvalue_cell\n"
    path.write_text(head + "Q\tA\t1\tLoại\tx\tMức\t1\nQ\tA\t1\tLoại\tx\tHạn\t2\n", "utf-8")
    assert trr.private_gold_rows(path) == [trr.GoldRow("Q", "A", ("Loại: x", "Mức: 1", "Hạn: 2"))]
    versions = [
        trr.Doc(key, "A", "t", "ORGANIZATION", frozenset(),
                fields={"effective_from": start, "effective_to": end})
        for key, start, end in (("A", date(2026, 12, 1), date(2026, 12, 31)),
                                ("A_v2.1", date(2027, 1, 1), None))
    ]  # fmt: skip
    assert trr.in_force(versions, "A", date(2026, 12, 31)) == "A"
    assert trr.in_force(versions, "A", date(2027, 1, 1)) == "A_v2.1"
    # the app also answers from a document that is not in force yet, when it has no other version
    assert trr.in_force(versions[1:], "A", date(2026, 12, 15)) == "A_v2.1"


def test_a_new_version_of_corpus_v3_names_the_one_it_replaces(tmp_path: Path) -> None:
    (tmp_path / "set.yaml").write_text("items: []", "utf-8")
    (tmp_path / "rows.tsv").write_text("id\n", "utf-8")
    corpus = trr.corpus_v3(tmp_path / "set.yaml", tmp_path / "rows.tsv")
    linked = {
        doc.key: doc.fields["supersedes_document_id"]
        for doc in corpus.documents
        if doc.fields["supersedes_document_id"]
    }
    assert linked == {"ND-HR-003_v2.1": trr.fixed_id("ND-HR-003")}


def test_facts_count_only_in_the_documents_of_the_question() -> None:
    item = trr.Item("a", "x", "staff", "?", {"A": frozenset()}, (("3 ngày", "ba ngày"), ("5 kg",)))
    chunks = [("B", (1,), "3 ngày và 5 kg"), ("A", (1,), "Ba ngày"), ("A", (2,), "15 kg, 5 kg")]
    assert trr.ranks_of(item, chunks) == [2, 3]
    assert trr.ranks_of(item, chunks[:2]) == [2, None]


def test_a_question_without_facts_asks_for_a_gold_page() -> None:
    item = trr.Item("uat", "x", "staff", "?", {"A": frozenset({4})})
    assert trr.ranks_of(item, [("A", (3,), ""), ("B", (4,), ""), ("A", (4, 5), "")]) == [3]
    assert trr.ranks_of(item, [("A", (3,), "")]) == [None]


def test_the_public_sets_have_the_questions_of_the_plan() -> None:
    corpora = [trr.corpus_v2(), *(trr.corpus_of_text(n) for n in (trr.RBAC, *trr.PLAIN_TEXT))]
    counted = Counter(i.set for c in corpora for i in c.items if i.counted)
    assert counted == {
        "natural_dev_v1": 20, "uat": 99, "rbac_dev_v1": 18, "answer_relevance_dev_v1": 13,
        "false_refusal_dev_v1": 12, "false_refusal_dev_v2": 16, "compound_partial_dev_v1": 9,
    }  # fmt: skip
    assert tuple(counted) == trr.PUBLIC


# --- the candidate lists -------------------------------------------------------------------------


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    group_id: str


@pytest.mark.anyio
async def test_c2_keeps_the_best_hit_of_each_group_before_the_cut() -> None:
    found = [Hit("r1", "t1"), Hit("r2", "t1"), Hit("t1", "t1"), Hit("t2", "t2"), Hit("t3", "t3")]
    asked = []

    async def search(session: object, *, top_k: int, query: str) -> tuple[Hit, ...]:
        asked.append((top_k, query))
        return tuple(found[:top_k])

    kept = await trr.best_of_groups(search)(None, top_k=2, query="q")
    assert [hit.chunk_id for hit in kept] == ["r1", "t2"]  # as now: r1, r2, one group
    assert asked == [(trr.ALL, "q")]


# --- the rule ------------------------------------------------------------------------------------


def result(measured: dict[str, dict[str, tuple[int, int]]], leaks: dict | None = None) -> dict:
    """{config: {set: (questions with all values, questions with the right rows)}} of 10 each."""
    configs: dict = {}
    for config, sets in measured.items():
        items = {
            f"{name}-{n}": {
                "set": name, "counted": True, "reached": n < values, "ranks": [1], "found": True,
                "sources": {f"D/{n}#x": f"D/{n}"} if n < right else {}, "text": [], "leaks": [],
            }
            for name, (values, right) in sets.items() for n in range(10)
        }  # fmt: skip
        next(iter(items.values()))["leaks"] = (leaks or {}).get(config, [])
        configs[config] = {"chunks": 9, "rows": 5 * (config != "R0"), "items": items}
    gold = {f"{name}-{n}": [[f"D/{n}#x", f"D/{n}", True]] for name in measured["R0"]
            for n in range(10)}  # fmt: skip
    return {"gold": gold, "configs": configs}


def test_a_configuration_below_r0_on_one_set_in_one_round_is_dropped() -> None:
    first = result({"R0": {"a": (5, 0), "b": (5, 0)}, "R1-C0": {"a": (9, 0), "b": (5, 0)}})
    second = result({"R0": {"a": (5, 0), "b": (5, 0)}, "R1-C0": {"a": (9, 0), "b": (4, 0)}})
    assert trr.verdict([first, first])["R1-C0"] == []
    assert trr.verdict([first, second])["R1-C0"] == ["below R0 on b (round 2: 4, R0 5)"]


def test_uat_is_reported_and_drops_nothing() -> None:
    one = result({"R0": {"uat": (5, 0)}, "R1-C0": {"uat": (1, 0)}})
    assert trr.verdict([one, one])["R1-C0"] == []


def test_a_leak_drops_a_configuration() -> None:
    one = result({"R0": {"a": (5, 0)}, "R1-C0": {"a": (9, 9)}}, {"R1-C0": ["D"]})
    assert trr.verdict([one, one])["R1-C0"] == ["1 permission leak (round 1)",
                                                "1 permission leak (round 2)"]  # fmt: skip


def test_the_threshold_is_nine_of_the_private_set_and_a_tie_is_enough() -> None:
    assert trr.THRESHOLD == 9
    nine = result({"R0": {"corpus_v3_dev": (5, 0)}, "R1-C0": {"corpus_v3_dev": (5, 9)}})
    eight = result({"R0": {"corpus_v3_dev": (5, 0)}, "R1-C0": {"corpus_v3_dev": (5, 8)}})
    assert trr.verdict([nine, nine])["R1-C0"] == []
    assert trr.verdict([nine, eight])["R1-C0"] == [
        "8 questions with the right rows (round 2), 9 needed"
    ]


def test_the_report_names_no_question() -> None:
    one = result({"R0": {"a": (5, 0)}, "R1-C0": {"a": (6, 4)}})
    text = trr.render([one, one])
    assert "| a | R1-C0 | 6 / 10 | 6 / 10 | 4 / 10 | 4 / 10 |" in text
    assert "gained a-5" in text
