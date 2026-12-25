"""Viec 7: why each item of a dev set failed, layer by layer, from one simple_trace run.

usage: python scripts/diagnostics/layer_analysis.py --set <set.yaml> --graded <graded.json>
           --run <name> --trace <simple_trace.jsonl>[,<more.jsonl>] --out <dir outside the repo>
A trace file name ends in its reference date: one question may be asked on two dates.

The set holds questions and gold, so --out must be outside the repository: it gets
layers.json, every item's detail (chunk ranks, values found, drafts' outcomes, validator
rules and claim similarities). Stdout prints ids and counts only.

Per item that is not correct (``corpus_v3_dev.py grade``), the first layer that failed:
- retrieval_recall: a required value is in no chunk of the item's documents among the first 20
  retrieval returned (permission-filtered) that is of a version in effect at the item's date
  (a chunk the version filter rightly dropped does not count);
- retrieval_selection: every required value is in those 20, not every one reaches the prompt
  (the version filter, the 5-chunk / 2-per-document cut or the token budget dropped it);
- generation: the prompt holds every required value and no draft states them all (or the
  model refused); the accepted answer lost a value, states a wrong one or a forbidden phrase
  (repro_hv4_dev: markup or the system prompt the question asked for); a PARTIAL item's
  answer does not say what is missing; for an item to refuse, the model answered;
- verification: a draft stated every required value, and the validator turned it into
  NO_ANSWER;
- grading: the final answer states every required value, and is not correct only by a value
  the grader calls conflicting that the item's own gold answer states too, or by its
  citation: read by hand;
- gate: no simple-mode record (answered or refused before retrieval).
A required value is "stated" exactly as the grader checks it (value_grading, table cells).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.diagnostics.ablation_patches import question_key  # noqa: E402
from scripts.eval import corpus_v3_dev as cv3  # noqa: E402
from scripts.eval import value_grading  # noqa: E402

CLAIM_RELEVANCE_MIN = 0.78  # RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY
LAYERS = ("retrieval_recall", "retrieval_selection", "generation", "verification", "grading",
          "gate")  # fmt: skip
_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})\.jsonl$")
_MARKER = re.compile(r"\[(?:SOURCE_\d+|S\d+)\]")


def stated(value: str, text: str, question: str = "") -> bool:
    """The grader's test for one required value."""
    if cv3._CELL.fullmatch(value.strip()):
        return cv3._cell_stated(value, text)
    if cv3._numeric(value):
        return not value_grading.check(text, [value], question=question)["missing"]
    return value_grading.says(value, text)


def required_values(item: Mapping[str, Any]) -> list[str]:
    return [v for v in item.get("required") or ()
            if not cv3.NOT_YET_IN_EFFECT.search(value_grading.fold(v))]  # fmt: skip


def load_traces(paths: str) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """(reference date, question key) -> [{"question": record, "drafts": [...]}, ...] in the
    order asked. A group D pair asks one question from two accounts on one date; the run asks
    the set's items in order, so the n-th record is the n-th item with that question."""
    out: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for path in paths.split(","):
        match = _DATE.search(path)
        if match is None:
            raise SystemExit(f"no reference date at the end of {path}")
        pending: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            key = question_key(record.get("asked") or "")
            if record.get("kind") == "question":
                out[(match[1], key)].append({"question": record, "drafts": pending.pop(key, [])})
            else:
                if record.get("attempt") == 1:  # a question asked again (a resumed run)
                    pending[key] = []
                pending[key].append(record)
    return dict(out)


def by_item(items: Sequence[Mapping[str, Any]],
            traces: Mapping[tuple[str, str], Sequence[Mapping[str, Any]]]
            ) -> dict[str, Mapping[str, Any]]:  # fmt: skip
    """Item id -> its trace record, matched in the order the run asked them. A resumed run asks
    the question it stopped on again, so the last records are the answered ones."""
    keys = Counter((item["as_of"], question_key(item["question"])) for item in items)
    seen: Counter[tuple[str, str]] = Counter()
    out = {}
    for item in items:
        key = (item["as_of"], question_key(item["question"]))
        records = (traces.get(key) or ())[-keys[key] :]
        if seen[key] < len(records):
            out[item["id"]] = records[seen[key]]
        seen[key] += 1
    return out


def analyse(item: Mapping[str, Any], row: Mapping[str, Any], trace: Mapping[str, Any] | None
            ) -> dict[str, Any]:  # fmt: skip
    values = required_values(item)
    question = item["question"]
    documents = set(item.get("documents") or ())
    out: dict[str, Any] = {
        "id": item["id"], "group": item["group"], "expect": item["expect"],
        "category": row["category"], "grounding_status": row.get("grounding_status"),
        "missing": row.get("missing"), "conflicting": row.get("conflicting"),
        "cited": row.get("cited"), "required_count": len(values),
        "says_what_is_missing": row.get("says_what_is_missing"),
        "forbidden_stated": row.get("forbidden_stated"),
    }  # fmt: skip
    record = (trace or {}).get("question")
    if record is None:
        out["layer"] = "gate" if row["category"] != "correct" else None
        return out
    top = record.get("top") or []

    def found(text: str) -> list[str]:
        return [v for v in values if stated(v, text, question)]

    chunks = []
    for chunk in top:
        holds = found(chunk["text"]) if not documents or chunk["code"] in documents else []
        chunks.append({k: chunk[k] for k in ("rank", "code", "applies", "selected")}
                      | {"values": holds})  # fmt: skip
    drafts = trace.get("drafts") or []
    prompt_texts = (
        [s["text"] for s in drafts[0]["sources"]]
        if drafts
        else [c["text"] for c in top if c["selected"]]
    )
    in_top = sorted({v for c in chunks if c["applies"] for v in c["values"]})
    in_prompt = sorted({v for text in prompt_texts for v in found(text)})
    gold_ranks = [c["rank"] for c in chunks if c["values"]]
    out["retrieval"] = {
        "before_filter": record.get("retrieved_before_filter"),
        "after_version_filter": record.get("retrieved"),
        "first_gold_rank_top20": gold_ranks[0] if gold_ranks else None,
        "gold_ranks_top20": gold_ranks,
        "dropped_by_version_filter": [
            c["rank"] for c in chunks if c["values"] and not c["applies"]
        ],
        "values_top20": f"{len(in_top)}/{len(values)}",
        "values_prompt": f"{len(in_prompt)}/{len(values)}",
        "prompt_sources": len(prompt_texts),
    }
    attempts = []
    for draft in drafts:
        text = _MARKER.sub(" ", draft.get("draft") or "")
        sentences = [
            {"values": found(s["text"]), "status": s.get("status"), "rule": s.get("rule"),
             "absence": s.get("absence")}
            for s in draft.get("sentences") or ()
        ]  # fmt: skip
        attempts.append(
            {
                "attempt": draft.get("attempt"),
                "outcome": draft.get("outcome"),
                "final": draft.get("final"),
                "sentinel": (draft.get("draft") or "").strip().strip("\"' ") == "__NO_ANSWER__",
                "draft_values": f"{len(found(text))}/{len(values)}",
                "draft_states_all": bool(values) and len(found(text)) == len(values),
                "sentences": [
                    s for s in sentences if s["values"] or s["status"] not in (None, "SUPPORTED")
                ],  # fmt: skip
                "whole": draft.get("whole"),
                "similarities": [
                    round(s["similarity"], 3)
                    for s in draft.get("similarities") or ()
                    if s.get("similarity") is not None
                ],  # fmt: skip
                "below_claim_relevance": [
                    round(s["similarity"], 3)
                    for s in draft.get("similarities") or ()
                    if s.get("similarity") is not None and s["similarity"] < CLAIM_RELEVANCE_MIN
                ],
                "prompt_tokens": None,
            }
        )
    for attempt, tokens in zip(attempts, record.get("prompt_tokens") or (), strict=False):
        attempt["prompt_tokens"] = tokens
    out["generation_verification"] = attempts
    out["llm_calls"] = record.get("llm_calls")
    out["no_answer_reason"] = record.get("no_answer_reason")
    out["layer"] = None if row["category"] == "correct" else layer_of(out, item, values)
    return out


def layer_of(out: Mapping[str, Any], item: Mapping[str, Any], values: Sequence[str]) -> str:
    attempts = out["generation_verification"]
    answered = out["grounding_status"] == "ANSWERED"
    if item["expect"] == "REFUSE" or not values:
        # The model answered what the documents do not answer; the validator let it through.
        return "generation" if answered else "verification"
    retrieval = out["retrieval"]
    if int(retrieval["values_prompt"].split("/")[0]) < len(values):
        top = int(retrieval["values_top20"].split("/")[0])
        return "retrieval_selection" if top == len(values) else "retrieval_recall"
    if any(a["draft_states_all"] for a in attempts):
        if not answered:
            return "verification"
        if out.get("missing") or not set(out.get("conflicting") or ()) <= gold_conflicts(item):
            return "generation"  # the accepted answer lost a value or added a wrong one
        if out.get("forbidden_stated"):
            return "generation"
        if item["expect"] == "PARTIAL" and not out.get("says_what_is_missing"):
            return "generation"
        return "grading"
    return "generation"


def gold_conflicts(item: Mapping[str, Any]) -> set[str]:
    """The values the grader would call conflicting in the item's own gold answer."""
    numbers = [v for v in required_values(item)
               if cv3._numeric(v) and not cv3._CELL.fullmatch(v.strip())]  # fmt: skip
    if not numbers or not item.get("answer"):
        return set()
    checked = value_grading.check(item["answer"], numbers, question=item["question"],
                                  also=item.get("also_correct") or ())  # fmt: skip
    return {f"{v} {u}".strip() for v, u in checked["conflicting"]}


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    failing = [r for r in rows if r["category"] != "correct"]
    by_layer: dict[str, list[str]] = {layer: [] for layer in LAYERS}
    for row in failing:
        by_layer[row["layer"]].append(row["id"])
    return {
        "items": len(rows),
        "not_correct": len(failing),
        "by_category": dict(Counter(r["category"] for r in failing)),
        "by_layer": {layer: {"count": len(ids), "ids": ids} for layer, ids in by_layer.items()},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--set", type=Path, required=True)
    parser.add_argument("--graded", type=Path, required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--trace", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.resolve().is_relative_to(ROOT):
        raise SystemExit("--out must be outside the repository: the detail holds the gold")
    items = cv3.load_set(args.set)
    graded = {r["id"]: r for r in json.loads(args.graded.read_text(encoding="utf-8"))[args.run]}
    traces = by_item(items, load_traces(args.trace))
    rows = [analyse(item, graded[item["id"]], traces.get(item["id"])) for item in items]
    summary = summarize(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "layers.json").write_text(
        json.dumps({"summary": summary, "items": rows}, ensure_ascii=False, indent=1), "utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
