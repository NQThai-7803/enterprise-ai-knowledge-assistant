"""Two runs of one dev set, item by item: categories and the prompts the model saw.

usage: python scripts/diagnostics/compare_runs.py --set <set.yaml> --graded <graded.json>
           --a <run> --b <run> --trace-a <trace.jsonl>[,...] --trace-b <trace.jsonl>[,...]

Made for a cloud base against the local base (docs/ops/cloud-eval.md): it tells a change of the
prompt (retrieval, the stack, pgvector) from a change of the draft on the same prompt (the model).
<graded.json> is `corpus_v3_dev.py grade --out` holding both runs; each trace file name ends in
its reference date (simple_trace-<name>-<YYYY-MM-DD>.jsonl). The set holds questions and gold,
so stdout prints item ids and counts only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.diagnostics.ablation_patches import question_key  # noqa: E402
from scripts.eval import corpus_v3_dev as cv3  # noqa: E402

_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})\.jsonl$")


def prompt_kind(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> str:
    """identical, reordered (the same chunks in another order) or different."""
    if a == b:
        return "identical"

    def key(source: dict[str, Any]) -> str:  # the label is the position, SOURCE_n
        return json.dumps({k: v for k, v in source.items() if k != "label"}, sort_keys=True)

    return "reordered" if sorted(map(key, a)) == sorted(map(key, b)) else "different"


def load_trace(paths: str) -> tuple[dict[tuple[str, str], list[dict]], dict[tuple[str, str], dict]]:
    """LLM calls and the retrieval record of each (reference date, question)."""
    calls: dict[tuple[str, str], list[dict]] = defaultdict(list)
    retrieval: dict[tuple[str, str], dict] = {}
    for path in paths.split(","):
        match = _DATE.search(path)
        if match is None:
            raise SystemExit(f"no reference date at the end of {path}")
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if "question" in record:
                calls[(match[1], question_key(record["question"]))].append(record)
            else:
                retrieval[(match[1], question_key(record["asked"]))] = record
    return calls, retrieval


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("--set", "--graded", "--a", "--b", "--trace-a", "--trace-b"):
        parser.add_argument(name, required=True)
    args = parser.parse_args(argv)
    graded = json.loads(Path(args.graded).read_text(encoding="utf-8"))
    rows = {run: {r["id"]: r for r in graded[run]} for run in (args.a, args.b)}
    items = cv3.load_set(Path(args.set))
    keys = {i["id"]: (i["as_of"], question_key(i["question"])) for i in items}
    (calls_a, ret_a), (calls_b, ret_b) = load_trace(args.trace_a), load_trace(args.trace_b)

    fields = ("category", "grounding_status", "cited")
    changed = [i for i in rows[args.a] if any(rows[args.a][i].get(f) != rows[args.b][i].get(f)
                                              for f in fields)]  # fmt: skip
    print(f"{args.a} -> {args.b}: {len(changed)} of {len(rows[args.a])} items differ")
    for i in changed:
        a, b, k = rows[args.a][i], rows[args.b][i], keys[i]
        prompt = draft = "no LLM call"
        if calls_a.get(k) and calls_b.get(k):
            prompt = prompt_kind(calls_a[k][0]["sources"], calls_b[k][0]["sources"])
            draft = "same" if calls_a[k][0]["draft"] == calls_b[k][0]["draft"] else "other"
        print(f"  {i} {a['category']} -> {b['category']}; prompt {prompt}, first draft {draft},"
              f" calls {len(calls_a.get(k, []))} -> {len(calls_b.get(k, []))}")  # fmt: skip

    common = sorted(set(calls_a) & set(calls_b))
    kinds = Counter(prompt_kind(calls_a[k][0]["sources"], calls_b[k][0]["sources"]) for k in common)
    print(f"first prompt per question ({len(common)}): {dict(sorted(kinds.items()))}")
    both = set(ret_a) & set(ret_b)
    same_ranks = sum(ret_a[k]["gold_ranks"] == ret_b[k]["gold_ranks"] for k in both)
    print(f"gold chunk ranks the same: {same_ranks} of {len(both)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
