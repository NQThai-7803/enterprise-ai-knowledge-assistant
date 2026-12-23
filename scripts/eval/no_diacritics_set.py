"""T07: the corpus v3 dev set with its questions typed without diacritics, gold unchanged.

usage: python scripts/eval/no_diacritics_set.py <set.yaml> <out.yaml>   (out: outside the repo)

Items keep their IDs, so runs of the two sets are compared item by item. Only the question
changes: "Đổi mật khẩu?" becomes "Doi mat khau?". Prints counts only.
"""

from __future__ import annotations

import hashlib
import json
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def strip_diacritics(text: str) -> str:
    """As typed without a Vietnamese keyboard: letters without marks, the rest as it is."""
    decomposed = unicodedata.normalize("NFD", text)
    bare = "".join(c for c in decomposed if not unicodedata.combining(c))
    return unicodedata.normalize("NFC", bare).replace("đ", "d").replace("Đ", "D")


def main(source: Path, out: Path) -> int:
    if out.resolve().is_relative_to(ROOT):
        print("the set holds questions and gold: write it outside the repository")
        return 1
    data = yaml.safe_load(source.read_text("utf-8"))
    changed = 0
    for item in data["items"]:
        question = strip_diacritics(item["question"])
        changed += question != item["question"]
        item["question"] = question
    out.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), "utf-8", newline="\n")
    print(f"{len(data['items'])} items, {changed} questions changed -> {out} (+ .lock)")
    lock = {
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        "made_from_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    out.with_suffix(".lock").write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*map(Path, sys.argv[1:3])) if len(sys.argv) == 3 else __doc__)
