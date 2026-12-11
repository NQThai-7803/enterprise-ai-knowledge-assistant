"""Same prompt, same first draft? Two runs' simple_trace files compared item by item (rental 3).

For every item both runs traced, the first draft's prompt sources (text, label, title, pages) are
compared; where they are identical, so is the first draft's text, or not. The LLM runs greedy
(LLM_TEMPERATURE=0), so a different draft under an identical prompt is a difference of the LLM's
numerics, not of the configuration's prompt: a flag that only changes validation or what happens
after an accepted draft cannot cause it. Rental 3 found such a split between base and every other
configuration (docs/ops/cloud-eval.md, "Rental 3 result").

  python scripts/diagnostics/draft_identity.py --set <set.yaml> \
      --a <trace>[,<trace>] --b <trace>[,<trace>]     (traces end in -<reference date>.jsonl)

Prints item IDs and counts only.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.diagnostics.replay_claims import by_item, load_traces  # noqa: E402
from scripts.eval import corpus_v3_dev as cv3  # noqa: E402


def _first(trace: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    return trace["drafts"][0] if trace and trace["drafts"] else None


def compare(
    items: Sequence[Mapping[str, Any]],
    a: Mapping[str, Mapping[str, Any]],
    b: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """``a``, ``b``: item id -> trace record (``by_item``)."""
    same_prompt, differs, prompt_differs = [], [], []
    for item in items:
        x, y = _first(a.get(item["id"])), _first(b.get(item["id"]))
        if x is None or y is None:
            continue
        if x.get("sources") != y.get("sources"):
            prompt_differs.append(item["id"])
            continue
        same_prompt.append(item["id"])
        if x.get("draft") != y.get("draft"):
            differs.append(item["id"])
    return {
        "compared": len(same_prompt) + len(prompt_differs),
        "same_prompt": len(same_prompt),
        "prompt_differs": len(prompt_differs),
        "same_prompt_draft_differs": differs,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--set", type=Path, required=True)
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    args = parser.parse_args(argv)
    items = cv3.load_set(args.set)
    a, b = (by_item(items, load_traces(paths)) for paths in (args.a, args.b))
    print(json.dumps(compare(items, a, b), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
