"""Replay the simple-mode checks on recorded drafts (simple_trace), offline: no LLM, no model.

usage: python scripts/diagnostics/replay_claims.py --set <set.yaml> --trace <a.jsonl>[,<b.jsonl>]
       python scripts/diagnostics/replay_claims.py --rules --set <set.yaml>
           --trace <simple_trace-...-YYYY-MM-DD.jsonl>[,...] [--fix <flag>]... [--off <flag>]...
           [--out <json>]

Without --rules (Việc 8, 2b): the claim validator with RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED off
and on, and the drafts whose status changes. For each draft that reached the claim validator (it
has claims and markers), the claim text and the cited labels are built as _simple_validate builds
them, from the recorded sources. The replay with the flag off must give the recorded status
(checked). A draft whose status changes is graded on its own text with the grader's value test.

--rules (Việc 9): every recorded draft of every item goes through _simple_validate's checks in
its order, with the default settings, each --fix flag on and each --off flag off (a Settings
field, e.g. rag_simple_...; --off replays a run made before a flag's default changed):
sentinel, shown instructions, refusal_text, citation_missing, claim relevance (the similarities
the run recorded; a claim the run did not measure counts as unmeasured),
citation labels, then the claim validator with the rule that decided. Each draft is graded as if
it were the answer (corpus_v3_dev.grade_item, its markers as citations): right, wrong, or either
(a refusal is correct too). A draft with no marker is graded on its content, each claim cited
with the first source the claim validator accepts for it alone; --attach lets such a draft
through that way instead of the citation_missing retry. A rule that ends a draft blocks it
rightly when the draft is wrong, wrongly when it is right. Per item, the answer is the first
draft that passes. Also reported: claims the relevance check drops from an answer, answered
sentences shown as unverified (no citation, RAG_UNCITED_UNVERIFIED_ENABLED) that state a
required value, and chunks the version filter dropped that hold one. Each trace file name ends
in its reference date.
Prints rule names, item IDs and counts only; --out (outside the repository) gets the detail.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.chat.output_safety import reveals_instructions, strip_active_markup  # noqa: E402
from app.citations.models import CitationSourceType, PromptSource, PromptSourceRegistry  # noqa: E402
from app.citations.parser import SOURCE_MARKER_PATTERN, parse_citation_markers  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.retrieval import question_analysis  # noqa: E402
from app.services import claim_evidence_validation_service as validation  # noqa: E402
from app.services import grounded_answer_service as gas  # noqa: E402
from scripts.diagnostics import ablation_patches as ablation  # noqa: E402
from scripts.diagnostics.ablation_patches import question_key  # noqa: E402
from scripts.diagnostics.layer_analysis import required_values, stated  # noqa: E402
from scripts.eval import corpus_v3_dev as cv3  # noqa: E402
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


# --- Việc 9: every check on every recorded draft --------------------------------------------

_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})\.jsonl$")
_RETRY = frozenset({"internal_instructions", "citation_missing", "citation_invalid"})


@dataclass(frozen=True)
class Outcome:
    """What _simple_validate does with one draft."""

    reason: str  # "answered", or the NO_ANSWER reason
    rule: str  # the check that decided; for the claim validator "claim:<its deciding rule>"
    retry: bool
    answer: str = ""  # answered: the text the service keeps, markers in
    dropped: tuple[str, ...] = ()  # claims the relevance check took out
    unmeasured: int = 0  # claims with no recorded similarity
    moved: tuple[str, ...] = ()  # T23: "SOURCE_a p.N -> SOURCE_b p.M, same|other document"


@contextlib.contextmanager
def using(settings: Settings) -> Iterator[None]:
    """The validator reads a few flags through get_settings(): give it these settings."""
    originals = validation.get_settings, question_analysis.get_settings
    validation.get_settings = question_analysis.get_settings = lambda: settings
    try:
        yield
    finally:
        validation.get_settings, question_analysis.get_settings = originals


# Predicates whose True lets a claim go on: a claim blocked after one is a fallthrough.
_PASSING = frozenset({"_yes_no_evidence_has_required_anchor"})


def note_rules() -> None:
    """Wrap the claim validator's rules, as simple_trace does, to name the one that decided."""
    for name in validation._validate_answer_against_evidence.__code__.co_names:
        rule = getattr(validation, name, None)
        if (
            name.startswith("_") and name not in _PASSING and callable(rule)
            and not isinstance(rule, type)
            and not getattr(rule, "__wrapped_rule__", False)
        ):  # fmt: skip
            noted = ablation._noting(name, rule)
            noted.__wrapped_rule__ = True  # type: ignore[attr-defined]
            setattr(validation, name, noted)


def simple_flags(settings: Settings) -> dict[str, bool]:
    return {
        "relaxed_rules": settings.rag_simple_relaxed_rules_enabled,
        "question_list_segments": settings.rag_simple_question_list_segments_enabled,
        "validator_v2": settings.rag_validator_v2_enabled,
        "polarity_evidence_sentence": settings.rag_polarity_evidence_sentence_enabled,
    }


async def attach_citations(
    text: str,
    claims: tuple[str, ...],
    *,
    question: str,
    source_registry: PromptSourceRegistry,
    validator: validation.ClaimEvidenceValidationService,
) -> tuple[str, tuple[str, ...]]:
    """A draft with no marker, each claim given the first source the claim validator finds
    supports it on its own; unchanged unless every claim has one. Grades such a draft on its
    content; with --attach, also the Việc 9 attach proposal (rejected: it let wrong drafts out).
    Run inside simple_validation."""
    marked = []
    for claim in claims:
        body = gas._simple_claim_text(claim)
        label = None
        for source in source_registry.sources if body else ():
            result = await validator.validate(
                question=question,
                answer=body,
                source_registry=source_registry,
                cited_source_labels=(source.marker.strip("[]"),),
            )
            if result.status == validation.ClaimEvidenceStatus.SUPPORTED:
                label = source.marker
                break
        if body and label is None:
            return text, claims
        kept = claim.rstrip()
        stop = kept[-1] if kept[-1:] in (".", "!", "?") else ""
        cited = f"{kept[: len(kept) - len(stop)]} {label}{stop}" if label else kept
        marked.append(cited + claim[len(kept) :])
    for claim, cited in zip(claims, marked, strict=True):
        text = text.replace(claim, cited, 1)
    return text, tuple(marked)


async def check(record: Mapping[str, Any], settings: Settings, *, attach: bool = False) -> Outcome:
    """_simple_validate's checks in its order (default settings: no subject binding, no
    cross-encoder), on the recorded draft and sources."""
    raw = (record.get("draft") or "").strip()
    sentinel = settings.llm_no_answer_sentinel
    if raw.strip("\"' ") == sentinel:
        return Outcome("llm_refused", "llm_refused", False)
    if reveals_instructions(raw, sentinel=sentinel):
        return Outcome("internal_instructions", "internal_instructions", True)
    registry = registry_of(record.get("sources") or ())
    question = record["question"]
    text = gas.normalize_llm_citation_markers(raw, source_registry=registry)
    claim_text = gas._simple_claim_body if settings.rag_answer_per_part_enabled else (
        gas._simple_claim_text
    )  # fmt: skip
    text, claims = gas._simple_split_absences(text, question=question)
    plain = " ".join(filter(None, map(claim_text, claims)))
    markers = parse_citation_markers(text).ordered_unique_markers
    if not plain:
        return Outcome("refusal_text", "refusal_text", False)
    if not markers and attach:
        with using(settings), validation.simple_validation(**simple_flags(settings)):
            text, claims = await attach_citations(
                text, claims, question=question, source_registry=registry,
                validator=validation.ClaimEvidenceValidationService(),
            )  # fmt: skip
        markers = parse_citation_markers(text).ordered_unique_markers
    if not markers:
        return Outcome("citation_missing", "citation_missing", True)
    moved: tuple[str, ...] = ()
    if settings.rag_claim_source_rebind_enabled:
        # shortcut: a moved claim's question similarity was not recorded, so it counts as kept.
        with using(settings), validation.simple_validation(**simple_flags(settings)):
            before = claims
            text, claims = await gas._simple_rebind_claims(
                text, claims, question=question, source_registry=registry,
                validator=validation.ClaimEvidenceValidationService(),
            )  # fmt: skip
        moved = tuple(
            rebind_move(old, new, registry)
            for old, new in zip(before, claims, strict=True)
            if old != new
        )
        markers = parse_citation_markers(text).ordered_unique_markers
    dropped: tuple[str, ...] = ()
    unmeasured = 0
    if settings.rag_simple_claim_relevance_enabled:
        recorded = {s["claim"]: s["similarity"] for s in record.get("similarities") or ()}
        keep = []
        for claim in claims:
            similarity = recorded.get(claim)
            unmeasured += claim not in recorded
            keep.append(similarity is None or similarity >= relevance_threshold(settings, claim))
        dropped = tuple(c for c, kept in zip(claims, keep, strict=True) if not kept)
        text, claims = gas._simple_drop_claims(text, claims, keep, "replay")
        plain = " ".join(filter(None, map(claim_text, claims)))
        markers = parse_citation_markers(text).ordered_unique_markers
        if not plain or not markers:
            return Outcome("claim_irrelevant", "claim_relevance", False, dropped=dropped,
                           moved=moved, unmeasured=unmeasured)  # fmt: skip
    labels = tuple(m.strip("[]") for m in markers)
    if not set(labels) <= {s.marker.strip("[]") for s in registry.sources}:
        return Outcome("citation_invalid", "citation_invalid", True, dropped=dropped, moved=moved)
    token = ablation._rules.set([])
    try:
        with using(settings), validation.simple_validation(**simple_flags(settings)):
            result = await validation.ClaimEvidenceValidationService().validate(
                question=question, answer=plain, source_registry=registry,
                cited_source_labels=labels,
            )  # fmt: skip
        rule = ablation.deciding_rule(ablation._rules.get() or [])
    finally:
        ablation._rules.reset(token)
    if result.status != validation.ClaimEvidenceStatus.SUPPORTED:
        name = rule.split("=", 1)[0]
        return Outcome(f"claim_{result.status.value.lower()}", f"claim:{name}", True,
                       dropped=dropped, moved=moved, unmeasured=unmeasured)  # fmt: skip
    shown = strip_active_markup(text)  # _safe_output (L6), every answer mode
    if not shown.strip() or reveals_instructions(shown, sentinel=sentinel):
        return Outcome("output_withheld", "output_withheld", False, dropped=dropped, moved=moved)
    return Outcome(
        "answered", "", False, answer=shown, dropped=dropped, moved=moved, unmeasured=unmeasured
    )


def rebind_move(old: str, new: str, registry: PromptSourceRegistry) -> str:
    """One moved citation by labels and pages only, for the owner's hand reading (DEC-060)."""
    source_from = registry.by_marker(f"[{gas._simple_claim_labels(old)[0]}]")
    source_to = registry.by_marker(f"[{gas._simple_claim_labels(new)[0]}]")

    def where(source: PromptSource) -> str:
        return f"{source.marker.strip('[]')} p.{','.join(map(str, source.page_numbers))}"

    same = source_from.document_title == source_to.document_title
    return f"{where(source_from)} -> {where(source_to)}, {'same' if same else 'other'} document"


def relevance_threshold(settings: Settings, claim: str) -> float:
    return settings.rag_simple_claim_relevance_min_similarity


@dataclass
class Grader:
    """corpus_v3_dev.grade_item for a draft shown as the answer, or for a refusal."""

    items: Sequence[Mapping[str, Any]]
    uncited_unverified: bool = True
    to_read: set[str] = field(default_factory=set)  # a draft whose conclusion nobody read
    _context: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        texts = cv3._document_texts()
        readable = cv3._readable_texts(texts)
        controls = {i["pair"]: i for i in self.items if i["pair"] and i["expect"] != "REFUSE"}
        for item in self.items:
            control = controls.get(item["pair"]) if item["group"] == "D" else None
            blocked = {c: texts[c] for c in control["documents"] if c in texts} if control else {}
            self._context[item["id"]] = {
                "control": control, "readable_text": readable.get(item["account"], ""),
                "blocked": blocked,
            }  # fmt: skip

    def grade(self, item: Mapping[str, Any], answer: str | None,
              codes: Mapping[str, str]) -> dict[str, Any]:  # fmt: skip
        """``answer`` with [SOURCE_n] markers, or None for the no-answer."""
        if answer is None:
            result = {"execution_status": "OK", "grounding_status": "NO_ANSWER",
                      "content": "", "citations": [], "segments": []}  # fmt: skip
        else:
            labels = [m.strip("[]") for m in parse_citation_markers(answer).ordered_unique_markers]
            order = {label: n for n, label in enumerate(labels, 1)}
            content = SOURCE_MARKER_PATTERN.sub(
                lambda m: f"[{order.get(m.group(0).strip('[]'), 0)}]", answer
            )
            result = {
                "execution_status": "OK", "grounding_status": "ANSWERED", "content": content,
                "citations": [{"code": codes.get(label, "?"), "excerpt": ""} for label in labels],
                "segments": gas.answer_segments(
                    content, question=item["question"], citation_ids=order.values(),
                    cited_only=self.uncited_unverified,
                ),
            }  # fmt: skip
        row = cv3.grade_item(item, result, **self._context[item["id"]])
        if row.get("conclusion") == "to_read":
            self.to_read.add(item["id"])
        return row

    def verdict(self, item: Mapping[str, Any], draft: str, codes: Mapping[str, str]) -> str:
        """right / wrong / either: the draft as the answer, against a refusal."""
        answered = self.grade(item, draft, codes)["category"] == "correct"
        refused = self.grade(item, None, codes)["category"] == "correct"
        return "either" if answered and refused else "right" if answered else "wrong"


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


def source_codes(question: Mapping[str, Any] | None, draft: Mapping[str, Any]) -> dict[str, str]:
    """Prompt label -> document code, by the chunk text the question record lists (the prompt
    collapses blank lines, so the texts are compared word by word)."""
    by_text = {" ".join(c["text"].split()): c["code"] for c in (question or {}).get("top") or ()}
    return {
        s["label"]: by_text.get(" ".join(s["text"].split()), "?")
        for s in draft.get("sources") or ()
    }


def found_values(item: Mapping[str, Any], text: str) -> list[str]:
    return [v for v in required_values(item) if stated(v, text, item["question"])]


def by_item(items: Sequence[Mapping[str, Any]],
            traces: Mapping[tuple[str, str], Sequence[Mapping[str, Any]]]
            ) -> dict[str, Mapping[str, Any]]:  # fmt: skip
    """Item id -> its trace record, matched in the order the run asked them."""
    seen: Counter[tuple[str, str]] = Counter()
    out = {}
    for item in items:
        key = (item["as_of"], question_key(item["question"]))
        records = traces.get(key) or ()
        if seen[key] < len(records):
            out[item["id"]] = records[seen[key]]
        seen[key] += 1
    return out


async def rules_replay(items: Sequence[Mapping[str, Any]],
                       traces: Mapping[str, Mapping[str, Any]],
                       settings: Settings, grader: Grader,
                       attach: bool = False) -> dict[str, Any]:  # fmt: skip
    drafts: list[dict[str, Any]] = []
    per_item: list[dict[str, Any]] = []
    for item in items:
        trace = traces.get(item["id"])
        if trace is None:
            per_item.append({"id": item["id"], "category": "no_trace"})
            continue
        question = trace.get("question")
        answer, codes, unknown = None, {}, False
        for record in trace.get("drafts") or ():
            codes = source_codes(question, record)
            outcome = await check(record, settings, attach=attach)
            graded = record.get("draft") or ""
            if not parse_citation_markers(
                gas.normalize_llm_citation_markers(graded, source_registry=registry_of(
                    record.get("sources") or ()))
            ).ordered_unique_markers:  # fmt: skip
                # no marker: graded on its content, cited as the attach fix would cite it
                graded = (await check(record, settings, attach=True)).answer or graded
            row = {
                "id": item["id"], "attempt": record.get("attempt"),
                "recorded": record.get("outcome"),
                "reason": outcome.reason, "rule": outcome.rule, "retry": outcome.retry,
                "verdict": grader.verdict(item, graded, codes),
                "dropped": len(outcome.dropped), "unmeasured": outcome.unmeasured,
                "moved": list(outcome.moved),
            }  # fmt: skip
            if outcome.dropped and outcome.reason == "answered":
                row["after_drop"] = grader.grade(item, outcome.answer, codes)["category"]
            if outcome.reason == "answered":
                segments = gas.answer_segments(
                    SOURCE_MARKER_PATTERN.sub("[1]", outcome.answer), question=item["question"],
                    citation_ids=[1], cited_only=True,
                )  # fmt: skip
                row["unverified_with_value"] = sum(
                    bool(found_values(item, str(s["text"])))
                    for s in segments if s["kind"] == "unverified" and not s["citation_ids"]
                )  # fmt: skip
                row["unverified"] = sum(
                    s["kind"] == "unverified" and not s["citation_ids"] for s in segments
                )
            drafts.append(row)
            if outcome.reason == "answered":
                answer = outcome.answer
                break
            if not outcome.retry:
                break
        else:
            # the service would ask again: is there a recorded draft to replay?
            recorded = trace.get("drafts") or ()
            unknown = bool(recorded) and len(recorded) < 2 and drafts[-1]["retry"]
        graded = grader.grade(item, answer, codes)
        per_item.append({"id": item["id"], "category": graded["category"],
                         "unknown_retry": unknown})  # fmt: skip
    return {"drafts": drafts, "items": per_item, "version": version_drops(items, traces)}


def version_drops(
    items: Sequence[Mapping[str, Any]], traces: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """RAG_VERSION_AWARE_ENABLED: chunks of the first 20 the version filter dropped, and those
    holding a required value no kept chunk of the first 20 holds."""
    fired, harmful = [], []
    for item in items:
        question = (traces.get(item["id"]) or {}).get("question")
        top = (question or {}).get("top") or ()
        dropped = [c for c in top if not c.get("applies", True)]
        if not dropped:
            continue
        fired.append(item["id"])
        kept = [c for c in top if c.get("applies", True)]
        kept_values = {v for c in kept for v in found_values(item, c["text"])}
        if any(set(found_values(item, c["text"])) - kept_values for c in dropped):
            harmful.append(item["id"])
    return {"items_with_drops": fired, "dropped_values_not_kept": harmful}


def rule_table(drafts: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per deciding rule: drafts it ended, rightly (wrong draft), wrongly (right draft), or
    with no effect on the grade (either). Plus the relevance cut inside answered drafts."""
    table: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"fired": 0, "right_block": 0, "wrong_block": 0, "either": 0, "wrong_ids": []}
    )
    for d in drafts:
        if d["reason"] == "answered":
            if d["dropped"]:
                row = table["claim_relevance (claims cut from an answer)"]
                row["fired"] += 1
                if d["verdict"] == "right" and d["after_drop"] != "correct":
                    row["wrong_block"] += 1
                    row["wrong_ids"].append(f"{d['id']}#{d['attempt']}")
                elif d["verdict"] == "wrong" and d["after_drop"] == "correct":
                    row["right_block"] += 1
                else:
                    row["either"] += 1
            if d.get("unverified"):
                row = table["uncited_unverified (answered sentences shown unverified)"]
                row["fired"] += d["unverified"]
                row["wrong_block"] += d["unverified_with_value"]
                if d["unverified_with_value"]:
                    row["wrong_ids"].append(f"{d['id']}#{d['attempt']}")
            continue
        row = table[d["rule"]]
        row["fired"] += 1
        if d["verdict"] == "right":
            row["wrong_block"] += 1
            row["wrong_ids"].append(f"{d['id']}#{d['attempt']}")
        elif d["verdict"] == "wrong":
            row["right_block"] += 1
        else:
            row["either"] += 1
    return dict(sorted(table.items()))


def graded_otherwise(args: argparse.Namespace, rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Items whose replayed answer grades otherwise than the run's own answer (--graded, --run):
    with no --fix this checks the replay."""
    if args.graded is None:
        return []
    run = {r["id"]: r["category"] for r in json.loads(args.graded.read_text("utf-8"))[args.run]}
    return [f"{r['id']}:{run.get(r['id'])}->{r['category']}" for r in rows
            if run.get(r["id"]) != r["category"]]  # fmt: skip


def rules_main(args: argparse.Namespace) -> int:
    if args.out is not None and args.out.resolve().is_relative_to(ROOT):
        raise SystemExit("--out must be outside the repository: the detail holds drafts")
    overrides = {name: True for name in args.fix or ()} | {name: False for name in args.off or ()}
    settings = Settings(_env_file=None, **overrides)
    note_rules()
    items = cv3.load_set(args.set)
    grader = Grader(items, uncited_unverified=settings.rag_uncited_unverified_enabled)
    traces = by_item(items, load_traces(args.trace))
    result = asyncio.run(rules_replay(items, traces, settings, grader, args.attach))
    drafts = result["drafts"]
    mismatched = [f"{d['id']}#{d['attempt']}" for d in drafts if d["recorded"] != d["reason"]]
    summary = {
        "fix": sorted(args.fix or ()),
        "off": sorted(args.off or ()),
        "drafts": len(drafts),
        "replayed_outcome_differs_from_recorded": mismatched,
        "rules": rule_table(drafts),
        "items": dict(Counter(r["category"] for r in result["items"])),
        "unknown_retry": [r["id"] for r in result["items"] if r.get("unknown_retry")],
        "items_graded_otherwise_than_the_run": graded_otherwise(args, result["items"]),
        "version_aware": result["version"],
        # DEC-067: not empty = not for choosing a configuration
        "conclusion_to_read": sorted(grader.to_read),
        # T23: every citation the rebind moved, with the draft's outcome; read each by hand
        "moved_citations": [
            f"{d['id']}#{d['attempt']} {move} ({d['reason']})"
            for d in drafts
            for move in d["moved"]
        ],
    }
    print(json.dumps(summary, ensure_ascii=False))
    if args.out is not None:
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--set", type=Path, required=True)
    parser.add_argument("--trace", required=True)
    parser.add_argument("--rules", action="store_true", help="Việc 9: every check, every draft")
    parser.add_argument("--fix", action="append", help="a Settings flag turned on (--rules)")
    parser.add_argument("--off", action="append", help="a Settings flag turned off (--rules)")
    parser.add_argument(
        "--attach", action="store_true",
        help="a draft with no marker gets supporting sources instead of a retry (--rules)",
    )  # fmt: skip
    parser.add_argument("--out", type=Path, help="detail JSON, outside the repository (--rules)")
    parser.add_argument("--graded", type=Path, help="corpus_v3_dev grade --out, to compare")
    parser.add_argument("--run", default="base", help="the run of --graded these traces are")
    args = parser.parse_args(argv)
    if args.rules:
        return rules_main(args)
    import yaml

    items = yaml.safe_load(args.set.read_text(encoding="utf-8"))["items"]
    lines = [line for path in args.trace.split(",")
             for line in Path(path).read_text(encoding="utf-8").splitlines()]  # fmt: skip
    records = [json.loads(line) for line in lines if line.strip()]
    print(json.dumps(asyncio.run(replay(items, records)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
