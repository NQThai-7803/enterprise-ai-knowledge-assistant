"""scripts/diagnostics/draft_identity.py on made-up traces."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.diagnostics.draft_identity import compare
from scripts.diagnostics.replay_claims import by_item, load_traces

ITEMS = [{"id": f"X-{n}", "question": f"q{n}", "as_of": "2026-12-15"} for n in (1, 2, 3, 4)]


def trace(tmp_path: Path, name: str, drafts: dict[str, tuple[str, str]]) -> dict[str, Any]:
    """drafts: question -> (source text, first draft); a retry after the first is ignored."""
    lines = []
    for question, (source, draft) in drafts.items():
        lines.append({"asked": question, "attempt": 1, "draft": draft,
                      "sources": [{"label": "SOURCE_1", "text": source}]})  # fmt: skip
        lines.append({"asked": question, "attempt": 2, "draft": "retry", "sources": []})
        lines.append({"kind": "question", "asked": question})
    path = tmp_path / f"simple_trace-cv3-{name}-2026-12-15.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")
    return by_item(ITEMS, load_traces(str(path)))


def test_drafts_are_compared_only_under_an_identical_prompt(tmp_path: Path) -> None:
    a = trace(tmp_path, "base", {"q1": ("s", "d"), "q2": ("s", "d"), "q3": ("s", "d")})
    b = trace(tmp_path, "g", {"q1": ("s", "d"), "q2": ("s", "other"), "q3": ("t", "other")})

    assert compare(ITEMS, a, b) == {
        "compared": 3,  # X-4 is in neither run
        "same_prompt": 2,
        "prompt_differs": 1,  # X-3: another prompt, so its draft says nothing about the LLM
        "same_prompt_draft_differs": ["X-2"],
    }
