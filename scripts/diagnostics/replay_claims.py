"""Việc 8 (2b): replay the whole claim validator on recorded simple-mode drafts, with
RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED off and on, and list the drafts whose status changes.

usage: python scripts/diagnostics/replay_claims.py --set <set.yaml> --trace <a.jsonl>[,<b.jsonl>]

For each draft that reached the claim validator (it has claims and markers), the claim text and
the cited labels are built as _simple_validate builds them, from the recorded sources. The
replay with the flag off must give the recorded status (checked). A draft whose status changes
is graded on its own text with the grader's value test: does it state every required value with
no conflicting one? Prints item IDs, statuses and counts only.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.citations.models import CitationSourceType, PromptSource, PromptSourceRegistry  # noqa: E402
from app.citations.parser import parse_citation_markers  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.services import claim_evidence_validation_service as validation  # noqa: E402
from app.services import grounded_answer_service as gas  # noqa: E402
from scripts.diagnostics.ablation_patches import question_key  # noqa: E402
from scripts.diagnostics.layer_analysis import required_values, stated  # noqa: E402
from scripts.eval import value_grading  # noqa: E402


def registry_of(sources: Iterable[Mapping[str, Any]]) -> PromptSourceRegistry:
    return PromptSourceRegistry(
        tuple(
            PromptSource(
                marker=f"[{s['label']}]",
                source_type=CitationSourceType.INTERNAL,
                document_title=s.get("title") or "?",
                text=s["text"],
                page_numbers=tuple(s.get("pages") or (1,)),
                start_page=min(s.get("pages") or (1,)),
                end_page=max(s.get("pages") or (1,)),
                hybrid_score=0.0,
                chunk_id=uuid5(NAMESPACE_URL, s["text"]),
                document_id=uuid5(NAMESPACE_URL, s.get("title") or "?"),
            )  # fmt: skip
            for s in sources
        )
    )


def claim_input(record: Mapping[str, Any]) -> tuple[str, tuple[str, ...], Any] | None:
    """(claim text, cited labels, registry) as _simple_validate gives the validator, or None
    when the draft stops before it (sentinel, no claim, no marker)."""
    raw = (record.get("draft") or "").strip()
    registry = registry_of(record.get("sources") or ())
    text = gas.normalize_llm_citation_markers(raw, source_registry=registry)
    _, claims = gas._simple_split_absences(text, question=record["question"])
    plain = " ".join(filter(None, map(gas._simple_claim_text, claims)))
    markers = parse_citation_markers(" ".join(claims)).ordered_unique_markers
    if not plain or not markers:
        return None
    return plain, tuple(m.strip("[]") for m in markers), registry


async def status(record: Mapping[str, Any], *, polarity_sentence: bool) -> str | None:
    built = claim_input(record)
    if built is None:
        return None
    plain, labels, registry = built
    settings = Settings(_env_file=None)
    flags = {
        "relaxed_rules": settings.rag_simple_relaxed_rules_enabled,
        "question_list_segments": settings.rag_simple_question_list_segments_enabled,
        "validator_v2": settings.rag_validator_v2_enabled,
        "polarity_evidence_sentence": polarity_sentence,
    }
    with validation.simple_validation(**flags):
        result = await validation.ClaimEvidenceValidationService().validate(
            question=record["question"], answer=plain, source_registry=registry,
            cited_source_labels=labels,
        )  # fmt: skip
    return result.status.value


def right(item: Mapping[str, Any], text: str) -> bool:
    """The draft states every required value and no conflicting number (the grader's test)."""
    values = required_values(item)
    numbers = [v for v in values if value_grading.fold(v) and any(ch.isdigit() for ch in v)]
    conflicts = value_grading.check(text, numbers, question=item["question"],
                                    also=item.get("also_correct") or ())["conflicting"]  # fmt: skip
    return bool(values) and all(stated(v, text, item["question"]) for v in values) and not conflicts


async def replay(items: Sequence[Mapping[str, Any]], records: Iterable[Mapping[str, Any]]) -> dict:
    by_key = {question_key(i["question"]): i for i in items}
    out: dict[str, Any] = {"drafts": 0, "replayed": 0, "off_mismatch": [], "changed": []}
    for record in records:
        if record.get("kind") == "question":
            continue
        out["drafts"] += 1
        off = await status(record, polarity_sentence=False)
        if off is None:
            continue
        out["replayed"] += 1
        item = by_key.get(question_key(record.get("asked") or ""))
        ident = item["id"] if item else "?"
        recorded = (record.get("whole") or {}).get("status")
        if recorded is not None and recorded != off:
            out["off_mismatch"].append(ident)
        on = await status(record, polarity_sentence=True)
        if on != off:
            out["changed"].append({
                "id": ident, "attempt": record.get("attempt"), "off": off, "on": on,
                "draft_right": right(item, record.get("draft") or "") if item else None,
            })  # fmt: skip
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--set", type=Path, required=True)
    parser.add_argument("--trace", required=True)
    args = parser.parse_args(argv)
    import yaml

    items = yaml.safe_load(args.set.read_text(encoding="utf-8"))["items"]
    lines = [line for path in args.trace.split(",")
             for line in Path(path).read_text(encoding="utf-8").splitlines()]  # fmt: skip
    records = [json.loads(line) for line in lines if line.strip()]
    print(json.dumps(asyncio.run(replay(items, records)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
