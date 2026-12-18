"""T07: the dev set typed without diacritics (an invented item)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from scripts.eval import no_diacritics_set as tool


def test_only_the_question_loses_its_diacritics(tmp_path: Path) -> None:
    source, out = tmp_path / "set.yaml", tmp_path / "bare.yaml"
    item = {"id": "X1", "question": "Đổi thẻ ở đâu, mất 20.000đ?", "answer": "Ở thư viện"}
    source.write_text(yaml.safe_dump({"items": [item]}, allow_unicode=True), encoding="utf-8")

    assert tool.main(source, out) == 0

    bare = {**item, "question": "Doi the o dau, mat 20.000d?"}
    assert yaml.safe_load(out.read_text("utf-8"))["items"] == [bare]
    lock = json.loads(out.with_suffix(".lock").read_text("utf-8"))
    assert lock["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()


def test_the_set_is_not_written_into_the_repository(tmp_path: Path) -> None:
    assert tool.main(tmp_path / "set.yaml", tool.ROOT / "bare.yaml") == 1
