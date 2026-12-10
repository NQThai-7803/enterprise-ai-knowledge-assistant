"""Việc 10: the retrieval metrics pack as _simple_select_hits selects. Made-up chunks."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from app.services.grounded_answer_service import _simple_select_hits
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
