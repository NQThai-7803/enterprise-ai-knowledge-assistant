"""Việc 10: retrieval metrics without the LLM, per item, from simple_trace runs.

usage: python scripts/diagnostics/retrieval_metrics.py --set <set.yaml>
           --trace <simple_trace-...-YYYY-MM-DD.jsonl>[,...] --out <json outside the repo>
           [--rerank <cross-encoder model> [--cache-dir data/models]]

For each item with required values, from the recorded top 20 (permission-filtered, each chunk
marked whether its version applies at the item's date):
- gold rank: the rank of the first chunk of an item document, of a version that applies, that
  holds a required value (as the grader reads it);
- value ranks: the same for each required value, and value_ranks_applied, counted after the
  chunks of versions that do not apply are left out (scripts/eval/retrieval_scores.py);
- whether every required value is in those 20 (only an item document's chunk counts: the
  grader wants an item document cited);
- whether every required value reached the prompt as the run packed it ("as_run": the chunks it
  selected; a trace from before Việc 10 has their text only within the 20);
- whether every required value would reach the prompt under each packing of the 20 in their
  order: 5 sources / 2 per document (now; "run_is_5x2" when the run packed that way), 5 / 3
  (RAG_PROMPT_CHUNK_SELECTION=per_document_3) and 6 / 3 (variant a). shortcut: the token budget
  is not simulated; the prompts were at most 2,816 of 8,192 tokens (Việc 7).
With --rerank (variant b offline), the same after ordering the 20 by a sentence-transformers
cross-encoder on (question, chunk), on CPU, with the seconds per question. A run with the
Việc 10 flags (RAG_SIMPLE_RERANK_ENABLED, RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED, the packing
settings) is measured by "as_run" on its own traces.
Prints item IDs and counts only; --out gets the detail.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.diagnostics.layer_analysis import required_values, stated  # noqa: E402
from scripts.diagnostics.replay_claims import by_item, load_traces  # noqa: E402
from scripts.eval import corpus_v3_dev as cv3  # noqa: E402

PACKINGS = {"5x2": (5, 2), "5x3": (5, 3), "6x3": (6, 3)}


def pack(chunks: Sequence[Mapping[str, Any]], sources: int, per_document: int) -> list[int]:
    """_simple_select_hits on recorded chunks: in their order, at most `per_document` from one
    document, `sources` in all. Returns positions in `chunks`."""
    chosen: list[int] = []
    count: dict[str, int] = {}
    for index, chunk in enumerate(chunks):
        if count.get(chunk["code"], 0) >= per_document:
            continue
        chosen.append(index)
        count[chunk["code"]] = count.get(chunk["code"], 0) + 1
        if len(chosen) == sources:
            break
    return chosen


def measure(item: Mapping[str, Any], trace: Mapping[str, Any],
            order: Callable[[str, list[dict[str, Any]]], list[dict[str, Any]]] | None = None,
            ) -> dict[str, Any]:  # fmt: skip
    values = required_values(item)
    documents = set(item.get("documents") or ())
    record = trace["question"]
    applying = [c for c in record.get("top") or () if c.get("applies")]
    found = [
        [v for v in values if stated(v, c["text"], item["question"])]
        if not documents or c["code"] in documents else []
        for c in applying
    ]  # fmt: skip
    selected = record.get("selected") or ()
    if not all(c.get("text") for c in selected):
        selected = [c for c in applying if c.get("selected")]
    as_run = {
        v for c in selected if not documents or c["code"] in documents
        for v in values if stated(v, c["text"], item["question"])
    }  # fmt: skip
    out: dict[str, Any] = {
        "id": item["id"], "required": len(values),
        "gold_rank": next((c["rank"] for c, f in zip(applying, found, strict=True) if f), None),
        "value_ranks": {
            str(n): next((c["rank"] for c, f in zip(applying, found, strict=True) if v in f), None)
            for n, v in enumerate(values)
        },
        # the rank among the chunks whose version applies: the order the prompt selection gets
        "value_ranks_applied": {
            str(n): next((i for i, f in enumerate(found, 1) if v in f), None)
            for n, v in enumerate(values)
        },
        "all_top20": {v for f in found for v in f} == set(values),
        "as_run": as_run == set(values),
        "run_is_5x2": [applying[i]["rank"] for i in pack(applying, 5, 2)]
        == [c["rank"] for c in applying if c.get("selected")],
    }  # fmt: skip
    variants = {"": (applying, found)}
    if order is not None:
        started = time.perf_counter()
        ranked = order(item["question"], applying)
        out["rerank_seconds"] = round(time.perf_counter() - started, 3)
        position = {id(c): i for i, c in enumerate(applying)}
        variants["rerank_"] = (ranked, [found[position[id(c)]] for c in ranked])
    for prefix, (chunks, holds) in variants.items():
        for name, (sources, per_document) in PACKINGS.items():
            got = {v for i in pack(chunks, sources, per_document) for v in holds[i]}
            out[f"{prefix}{name}"] = got == set(values)
        if prefix:
            out["rerank_gold_rank"] = next((i + 1 for i, f in enumerate(holds) if f), None)
    return out


def cross_encoder(model: str, cache_dir: str) -> Callable[[str, list[dict[str, Any]]], list]:
    from sentence_transformers import CrossEncoder  # heavy: only with --rerank

    encoder = CrossEncoder(model, device="cpu", max_length=512, cache_folder=cache_dir)

    def order(question: str, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not chunks:
            return []
        scores = encoder.predict([(question, c["text"]) for c in chunks])
        return [c for _, _, c in sorted(zip(-scores, range(len(chunks)), chunks, strict=True))]

    return order


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    keys = [k for k in rows[0] if isinstance(rows[0][k], bool)] if rows else []
    summary: dict[str, Any] = {"items": len(rows)}
    for key in keys:
        summary[key] = sum(bool(r[key]) for r in rows)
    summary["gold_rank_none"] = [r["id"] for r in rows if r["gold_rank"] is None]
    summary["not_all_top20"] = [r["id"] for r in rows if not r["all_top20"]]
    summary["run_not_5x2"] = [r["id"] for r in rows if not r["run_is_5x2"]]
    for key in keys:
        if key not in ("5x2", "all_top20", "run_is_5x2"):
            summary[f"gain_{key}"] = [r["id"] for r in rows if r[key] and not r["5x2"]]
            summary[f"loss_{key}"] = [r["id"] for r in rows if r["5x2"] and not r[key]]
    seconds = [r["rerank_seconds"] for r in rows if "rerank_seconds" in r]
    if seconds:
        summary["rerank_seconds_median"] = sorted(seconds)[len(seconds) // 2]
        summary["rerank_seconds_max"] = max(seconds)
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--set", type=Path, required=True)
    parser.add_argument("--trace", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rerank", help="a sentence-transformers cross-encoder (variant b)")
    parser.add_argument("--cache-dir", default="data/models")
    args = parser.parse_args(argv)
    if args.out.resolve().is_relative_to(ROOT):
        raise SystemExit("--out must be outside the repository: the detail holds gold ranks")
    every = cv3.load_set(args.set)
    # matched on every item: a group D pair asks one question twice, from two accounts, and the
    # n-th record of a question is the n-th item with it, the refusing twin included
    traces = by_item(every, load_traces(args.trace))
    items = [i for i in every if required_values(i)]
    order = cross_encoder(args.rerank, args.cache_dir) if args.rerank else None
    rows = [measure(i, traces[i["id"]], order) for i in items if i["id"] in traces]
    args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summarize(rows), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
