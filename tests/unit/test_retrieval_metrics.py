"""Việc 10: the retrieval metrics pack as _simple_select_hits selects. Made-up chunks."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from app.services.grounded_answer_service import _simple_select_hits
from scripts.diagnostics import retrieval_metrics as rm
from scripts.diagnostics.replay_claims import question_key
from scripts.diagnostics.retrieval_metrics import pack


def test_pack_is_the_simple_selection_on_recorded_chunks() -> None:
    codes = ["A", "A", "A", "B", "A", "C", "B", "B", "D", "E"]
    ids = {code: uuid4() for code in set(codes)}
    hits = [SimpleNamespace(document_id=ids[code], n=n) for n, code in enumerate(codes)]
    chunks = [{"code": code} for code in codes]
    for selection, sizes in (("rrf", (5, 2)), ("per_document_3", (5, 3))):
        expected = [h.n for h in _simple_select_hits(hits, selection=selection)]
        assert pack(chunks, *sizes) == expected
    assert pack(chunks, 6, 3) == [0, 1, 2, 3, 5, 6]


def test_a_pair_asked_from_two_accounts_gets_its_own_record(monkeypatch, tmp_path) -> None:
    """Group D asks one question twice; the answering twin must not get the refusing twin's
    record because the refusing one has no required value."""
    refuse = {"id": "X-1", "as_of": "2026-12-15", "question": "Hỏi?", "expect": "REFUSE"}
    answer = {"id": "X-2", "as_of": "2026-12-15", "question": "Hỏi?", "expect": "ANSWER"}
    records = [{"question": {"who": "refusing"}}, {"question": {"who": "answering"}}]
    got = {}
    monkeypatch.setattr(rm.cv3, "load_set", lambda _: [refuse, answer])
    key = ("2026-12-15", question_key("Hỏi?"))
    monkeypatch.setattr(rm, "load_traces", lambda _: {key: records})
    monkeypatch.setattr(rm, "required_values", lambda item: ["v"] if item is answer else [])
    monkeypatch.setattr(rm, "measure", lambda item, trace, _: got.setdefault(item["id"], trace))
    monkeypatch.setattr(rm, "summarize", lambda rows: {})
    rm.main(["--set", "s.yaml", "--trace", "t.jsonl", "--out", str(tmp_path / "o.json")])
    assert got == {"X-2": records[1]}
