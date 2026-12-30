"""Do table rows bring the right row into the prompt? Retrieval only: PostgreSQL and e5, no LLM.

The plan, the rule and the threshold are in docs/design/table-chunking.md ("Plan for measuring
retrieval"), written before any run. This file does what they say and decides nothing else.

usage:
  measure --round <1|2> --out <result.json> [--configs R0,R1-C0,R1-C1,R1-C2]
          [--private-set <set.yaml> --gold-rows <rows.tsv> [--table-set <table_dev_v1.yaml>]]
      loads each corpus into an empty database (APP_ENV=test) and asks every question up to the
      point where the prompt would be built. Without --private-set: the sets of this repository.
      --configs starts with R0,R1: R1 tells where the gold rows are.
      The result is written after each configuration. The same command goes on after the last one
      written; with more --configs it adds them (stage 2). A run that was killed leaves documents
      behind: give it a new empty database.
  report <round 1.json> <round 2.json>
      sets each configuration beside R0 of its own round and applies rules 1 to 3.
  choose --actions <round 1.json> <round 2.json> --laptop <round 1.json> <round 2.json>
      applies rules 4 and 5 to the results of both places.

- A configuration is <rows>-<candidates>. Rows: R0 none, R1 all, R2 without the control block, R3
  without the version history, R4 without both. Candidates: C0 as the app does it, C1 one list of
  text chunks and one of rows, C2 the best hit of each group before the cut. The fusion of the two
  searches is not changed.
- A private set never runs on GitHub, and its results are never written inside a repository. What
  is public is the list PUBLIC: anything given as a path is private, wherever the file lies.
- Ids of documents and chunks are fixed, so equal scores are ordered the same way in every load
  (DEC-034). Every text is embedded once and its vector is used for all configurations of a run.
- Results hold question ids, chunk names, ranks and counts: no question, answer or document text.
- With a private set it stops when less than 1 GB of memory is free (the owner's laptop), and
  keeps the vectors in vectors.json beside the result, for the other round and for stage 2.
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import csv
import ctypes
import hashlib
import itertools
import json
import logging
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from statistics import fmean
from time import perf_counter
from types import SimpleNamespace
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval.retrieval_scores import recall_at_k, reciprocal_rank  # noqa: E402

ACCEPTANCE = ROOT / "tests" / "acceptance"
MANIFEST_V2 = ROOT / "uat" / "corpus-v2" / "manifest.json"
UAT = ROOT / "eval-data" / "uat"
NATURAL = "natural_dev_v1"
RBAC = "rbac_dev_v1"
PLAIN_TEXT = ("answer_relevance_dev_v1", "false_refusal_dev_v1", "false_refusal_dev_v2",
              "compound_partial_dev_v1")  # fmt: skip
PUBLIC = (NATURAL, "uat", RBAC, *PLAIN_TEXT)
PRIVATE = "corpus_v3_dev"
TABLE = "table_dev_v1"  # private too
TABLE_PARTS = f"{TABLE}, several parts"  # its questions that need more than one row or rule
REPORTED_ONLY = ("uat", TABLE, TABLE_PARTS)  # a permission leak still drops a configuration
# Of the 18 questions of corpus_v3_dev. Set by the owner on 2026-12-30, before any run.
THRESHOLD = 9
# The 19 gold rows of those questions, fixed before any run (docs/design/table-chunking.md).
GOLD_ROWS_SHA256 = "630ac7660bb4d97c6780e929e028d60a30dc97f4c8f0b30504d8b2cb347d27b0"
FREE_GB = 1.0
STAGE_1 = "R0,R1-C0,R1-C1,R1-C2"
ROWS = {  # the roles whose rows are left out; None: the flag is off
    "R0": None,
    "R1": (),
    "R2": ("control",),
    "R3": ("history",),
    "R4": ("control", "history"),
}
ALL = 100_000  # more than any corpus here has chunks
SOURCES, PER_DOCUMENT = 5, 2  # the prompt of the simple answer mode
# account -> (role, department), as app/scripts/seed_uat_data.py and run_rbac_dev.py have them
ACCOUNTS = {
    "admin": ("ADMIN", None),
    "manager": ("MANAGER", "UAT-KNOWLEDGE"),
    "staff": ("STAFF", "UAT-KNOWLEDGE"),
    "ops": ("STAFF", "UAT-OPS"),
}


def not_on_github() -> None:
    if "GITHUB_ACTIONS" in os.environ:
        raise SystemExit("a private set must not be on GitHub Actions")


def guard_private(out: Path) -> None:
    not_on_github()
    folders = out.resolve().parents
    if ROOT in folders or any((folder / ".git").exists() for folder in folders):
        raise SystemExit(f"{out} is inside a repository: results of a private set stay outside")


def free_gb() -> float:
    if sys.platform != "win32":
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024**3

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total", "free", "page", "page_free", "virtual", "virtual_free", "more")
        ]

    status = Status(length=ctypes.sizeof(Status))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.free / 1024**3


def stop_when_memory_is_low(items: Iterable[Item]) -> None:
    if any(item.set == PRIVATE for item in items) and free_gb() < FREE_GB:
        raise SystemExit(f"less than {FREE_GB} GB of memory is free: stopped")


# --- the gold rows: where they are, and when a question counts ------------------------------------


@dataclass(frozen=True)
class GoldRow:
    question: str
    document: str
    cells: tuple[str, ...]  # parts of the row as written: "column name: value"


@dataclass(frozen=True)
class Row:
    parent: int | None  # the number of its text chunk
    text: str


@dataclass(frozen=True)
class Place:
    row: str
    group: str  # its text chunk: retrieval keeps one hit of a text chunk and its rows
    header: bool = True  # whether the text chunk also holds the column names


def name_of(document: str, row: Row) -> tuple[str, str]:
    """The names of a row and of its group. By its text, not its number: the numbers move when
    the rows of a role are left out."""
    name = f"{document}/{'-' if row.parent is None else row.parent}#{_digest(row.text)[:8]}"
    return name, name if row.parent is None else f"{document}/{row.parent}"


def natural_gold_rows() -> list[GoldRow]:
    import yaml

    listed = yaml.safe_load((ACCEPTANCE / f"{NATURAL}_rows.yaml").read_text(encoding="utf-8"))
    return [GoldRow(r["id"], r["document"], tuple(r["cells"])) for r in listed["rows"]]


def private_gold_rows(path: Path) -> list[GoldRow]:
    """One line per value: its row's label and column name. The lines of one row are joined."""
    cells: dict[tuple[str, str, str], dict[str, None]] = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as handle:
        for line in csv.DictReader(handle, delimiter="\t"):
            row = cells[line["id"], line["document"], line["label"]]
            row[f"{line['label_column']}: {line['label']}"] = None
            row[f"{line['value_column']}: {line['value_cell']}"] = None
    return [GoldRow(q, document, tuple(found)) for (q, document, _), found in cells.items()]


def _plain(text: str) -> str:
    text = re.sub(r"[\u2010-\u2015]", "-", text.replace("**", "")).casefold()
    return " ".join(text.split())


def holds(row: str, cells: Iterable[str]) -> bool:
    """Every part is a whole cell of the row, so "1,0 - 1,5" is not found in "1,0 - 1,55"."""
    text = f"; {_plain(row).replace(' | ', '; ')}; "
    return all(f"; {_plain(cell)}; " in text for cell in cells)


def has_all(text: str, parts: Iterable[str]) -> bool:
    """Whether a text has every part, across its line breaks."""
    packed = _plain(text).replace(" ", "")
    return all(_plain(part).replace(" ", "") in packed for part in parts)


def has_header(text: str, cells: Iterable[str]) -> bool:
    """Whether a page text has the column names of these cells."""
    return has_all(text, (cell.partition(": ")[0] for cell in cells))


def places_of(
    gold: Iterable[GoldRow], rows: Mapping[str, Sequence[Row]], texts: Mapping[str, str]
) -> dict[str, list[Place]]:
    """`texts`: the text of each text chunk, by its name."""
    places: dict[str, list[Place]] = defaultdict(list)
    for item in gold:
        found = [row for row in rows.get(item.document, ()) if holds(row.text, item.cells)]
        if len(found) != 1:
            raise SystemExit(
                f"{item.question}: {len(found)} rows of {item.document} match its gold row"
            )
        row, group = name_of(item.document, found[0])
        header = has_header(texts.get(group, ""), item.cells)
        places[item.question].append(Place(row, group, header))
    return dict(places)


def can_count(places: Sequence[Place]) -> bool:
    """Whether all rows fit in one prompt: one hit of each text chunk, two chunks of a document."""
    per_document = Counter(place.row.rsplit("/", 1)[0] for place in places)
    return (
        len({place.group for place in places}) == len(places) <= SOURCES
        and max(per_document.values()) <= PER_DOCUMENT
    )


STATES = ("row", "text", "text, no column names", "other row", "none")


def state(place: Place, sources: Mapping[str, str]) -> str:
    """Where a gold row is in the prompt. `sources`: chunk -> its text chunk."""
    if place.row in sources:
        return "row"
    if place.group in sources:
        return "text" if place.header else "text, no column names"
    return "other row" if place.group in sources.values() else "none"


def right_rows(places: Sequence[Place], sources: Mapping[str, str]) -> bool:
    return all(place.row in sources for place in places)


# --- the candidate lists C1 and C2 ---------------------------------------------------------------

_kind: contextvars.ContextVar[str | None] = contextvars.ContextVar("kind", default=None)


def best_of_groups(search: Callable[..., Any]) -> Callable[..., Any]:
    """C2: the best hit of each group, then the cut."""
    from app.retrieval.fusion import one_per_group

    async def searched(session: Any, *, top_k: int, **kwargs: Any) -> Any:
        return one_per_group(await search(session, top_k=ALL, **kwargs))[:top_k]

    return searched


def two_lists(retrieve: Callable[..., Any]) -> Callable[..., Any]:
    """C1: text chunks and rows are searched, ranked and fused apart, then joined by score."""
    from app.retrieval.fusion import one_per_group

    async def retrieved(**kwargs: Any) -> Any:
        found = []
        for kind in ("TEXT", "TABLE_ROW"):
            token = _kind.set(kind)
            try:
                found.append(await retrieve(**kwargs))
            finally:
                _kind.reset(token)
        hits = sorted(
            (hit for result in found for hit in result.hits),
            key=lambda hit: (-hit.hybrid_score, hit.document_id.hex, hit.chunk_index),
        )
        kept = one_per_group(hits)[: found[0].requested_top_k]
        return replace(
            found[0],
            hits=kept,
            hit_count=len(kept),
            fused_candidate_count=sum(result.fused_candidate_count for result in found),
        )

    return retrieved


def _patch_app(leave_out: list[str]) -> None:
    """The two filters the configurations need: chunks of one kind, and rows of some roles."""
    from sqlalchemy import and_

    import app.document_processing.chunking.page_aware_chunker as chunker
    import app.retrieval.keyword_repository as keyword
    import app.retrieval.semantic_repository as semantic
    from app.models import DocumentChunk

    may_answer, with_rows = semantic.answer_document_filter, chunker.with_table_row_chunks

    def of_kind() -> Any:
        kind = _kind.get()
        if kind is None:
            return may_answer()
        return and_(may_answer(), DocumentChunk.chunk_kind == kind)

    def of_roles(result: Any, extraction: Any, count: Any) -> Any:
        pages = tuple(
            replace(p, table_rows=tuple(r for r in p.table_rows if r.role not in leave_out))
            for p in extraction.pages
        )
        return with_rows(result, replace(extraction, pages=pages), count)

    semantic.answer_document_filter = keyword.answer_document_filter = of_kind
    chunker.with_table_row_chunks = of_roles


# --- the corpora and their questions -------------------------------------------------------------


@dataclass(frozen=True)
class Doc:
    key: str
    code: str
    title: str
    scope: str
    readers: frozenset[str]  # from its description alone, not from the code under test
    file: Path | None = None
    source: Mapping[str, Any] | None = None  # a document written as text in a set
    grants: tuple[str, ...] = ()
    department: str | None = None
    fields: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Item:
    set: str
    id: str
    account: str
    question: str
    documents: Mapping[str, frozenset[int]] = field(default_factory=dict)  # pages; empty: any
    # Each with its other forms, or for TABLE_PARTS the texts one chunk must hold; none: the page
    # is asked.
    facts: tuple[tuple[str, ...], ...] = ()
    counted: bool = False
    as_of: date | None = None
    after_revoking: bool = False


@dataclass(frozen=True)
class Corpus:
    name: str
    accounts: Mapping[str, tuple[str, str | None]]
    documents: Sequence[Doc]
    items: Sequence[Item]
    gold: Sequence[GoldRow] = ()
    revoke: Sequence[tuple[str, str]] = ()  # (document, account), after the first questions


def _readers(scope: str, grants: Iterable[str]) -> frozenset[str]:
    if scope == "ORGANIZATION":
        return frozenset(ACCOUNTS)
    # The only DEPARTMENT document of these sets belongs to operations.
    return frozenset({"admin", *grants, *(("ops",) if scope == "DEPARTMENT" else ())})


def corpus_v2() -> Corpus:
    import yaml

    from app.models.enums import DocumentLifecycleStatus

    documents = []
    for d in json.loads(MANIFEST_V2.read_text(encoding="utf-8"))["documents"]:
        file = ROOT / "eval-data" / "corpus-v2" / Path(d["source"]).name
        if hashlib.sha256(file.read_bytes()).hexdigest() != d["sha256"]:
            raise SystemExit(f"{d['code']}: not the file of the manifest")
        grants = tuple(grant["user"].split(".")[0] for grant in d["required_grants"])
        lifecycle = DocumentLifecycleStatus(d.get("lifecycle_status", "ACTIVE"))
        documents.append(
            Doc(d["code"], d["code"], d["title"], d["visibility"],
                _readers(d["visibility"], grants), file, grants=grants,
                fields={"lifecycle_status": lifecycle})
        )  # fmt: skip
    gold = yaml.safe_load((ACCEPTANCE / f"{NATURAL}_gold.yaml").read_text(encoding="utf-8"))
    proxy = yaml.safe_load((ACCEPTANCE / f"{NATURAL}_proxy.yaml").read_text(encoding="utf-8"))
    items = [
        Item(
            NATURAL, i["id"], i["role"], i["question"],
            {c["document"]: frozenset(() if facts else c["pages"]) for c in i["gold_citations"]},
            facts, counted=True,
        )
        for i in gold["items"]
        for facts in [tuple(map(tuple, proxy["items"][i["id"]]["facts"]))]
    ]  # fmt: skip
    pages = json.loads((UAT / "retrieval-gold.json").read_text(encoding="utf-8"))["items"]
    for i in json.loads((UAT / "questions.json").read_text(encoding="utf-8"))["items"]:
        where: dict[str, set[int]] = defaultdict(set)
        for code, page in pages.get(i["id"], ()):
            where[code].add(page)
        items.append(
            Item("uat", i["id"], "staff", i["question"],
                 {code: frozenset(p) for code, p in where.items()}, counted=bool(where))
        )  # fmt: skip
    return Corpus("corpus-v2", ACCOUNTS, documents, items, natural_gold_rows())


def _forms(fact: Mapping[str, Any]) -> tuple[str, ...]:
    return (fact["fact"], *fact.get("fact_alternatives", ()))


def corpus_of_text(name: str) -> Corpus:
    """A dev set that brings its own documents, written as text."""
    import yaml

    data = yaml.safe_load((ACCEPTANCE / f"{name}.yaml").read_text(encoding="utf-8"))
    documents, revoke = [], []
    for d in data["documents"]:
        grants = [*d.get("grants", ())]
        if account := d.get("revocable_grant"):
            grants.append(account)
            revoke.append((d["code"], account))
        documents.append(
            Doc(d["code"], d["code"], d["title"], d["scope"], _readers(d["scope"], grants),
                source=d, grants=tuple(grants),
                department="UAT-OPS" if d["scope"] == "DEPARTMENT" else None)
        )  # fmt: skip
    items = []
    for i in data["items"]:
        gold = {i["document"]: frozenset()} if i.get("document") else {}
        facts = (_forms(i), *map(_forms, i.get("also_facts", ()))) if gold else ()
        # An RBAC question is asked twice: by the account that may read the document, and, once
        # the revocable grants are gone, by the one that may not.
        items.append(
            Item(name, i["id"], i.get("control", "staff"), i["question"], gold, facts, bool(gold))
        )
        if "control" in i:
            items.append(
                Item(name, f"{i['id']} blocked", i["account"], i["question"], after_revoking=True)
            )
    return Corpus(name, ACCOUNTS, documents, items, revoke=revoke)


def corpus_v3(set_path: Path, rows_path: Path, table_path: Path | None = None) -> Corpus:
    """The private sets, on the public corpus V3."""
    import yaml

    text = set_path.read_text(encoding="utf-8")  # first: nothing else is worth doing without it

    from app.models.enums import DocumentLifecycleStatus
    from scripts.diagnostics.layer_analysis import required_values
    from scripts.eval import bootstrap_corpus_v3 as v3
    from scripts.eval.corpus_v3_dev import load_set

    manifest = json.loads((v3.CORPUS / "manifest.json").read_text(encoding="utf-8"))["documents"]
    accounts = {"admin": ("ADMIN", None)}
    accounts |= {key: (a["role"], a["department"]) for key, a in v3.ACCOUNTS.items()}
    may_read = {key: v3.manifest_codes(manifest, key) for key in v3.ACCOUNTS}
    codes = {name: code for code, name in v3.DEPARTMENTS.items()}
    documents: list[Doc] = []
    keys: dict[tuple[str, str], str] = {}
    for d in sorted(manifest, key=lambda d: (d["code"], d["version"])):
        first = not any(other.code == d["code"] for other in documents)
        key = d["code"] if first else f"{d['code']}_v{d['version']}"
        keys[d["code"], d["version"]] = key
        previous = keys.get(v3.superseded_key(d["supersedes"]))
        documents.append(
            Doc(
                key,
                d["code"], d["title"], d["visibility"],
                frozenset({"admin", *(key for key, seen in may_read.items() if d["code"] in seen)}),
                v3.CORPUS / d["file"],
                grants=tuple(v3.grant_keys(d)),
                department=codes[d["department"]] if d["visibility"] == "DEPARTMENT" else None,
                fields={
                    "document_version": d["version"],
                    "supersedes_document_id": previous and fixed_id(previous),
                    "effective_from": date.fromisoformat(d["effective_from"]),
                    "effective_to": d["effective_to"] and date.fromisoformat(d["effective_to"]),
                    "lifecycle_status": DocumentLifecycleStatus(d["lifecycle_status"]),
                },
            )
        )  # fmt: skip
    table = load_set(table_path) if table_path else []
    asked = [(PRIVATE, i) for i in yaml.safe_load(text)["items"]]
    asked += [(TABLE_PARTS if i.get("parts") else TABLE, i) for i in table]
    items = [
        Item(name, i["id"], i["account"], i["question"],
             {code: frozenset() for code in i["documents"]},
             tuple(map(tuple, i.get("parts") or ((value,) for value in required_values(i)))),
             counted=bool(i.get("required")), as_of=date.fromisoformat(str(i["as_of"])))
        for name, i in asked
    ]  # fmt: skip
    as_of = {item.id: item.as_of for item in items}
    gold = [
        replace(row, document=in_force(documents, row.document, as_of[row.question]))
        for row in [
            *private_gold_rows(rows_path),
            *(GoldRow(i["id"], i["documents"][0], tuple(i["row"])) for i in table if "row" in i),
        ]
    ]
    return Corpus("corpus-v3", accounts, documents, items, gold)


def in_force(documents: Iterable[Doc], code: str, day: date) -> str:
    """The key of the version of a document that applies on a day; the only one if it has one."""
    versions = [d for d in documents if d.code == code]
    if len(versions) > 1:
        versions = [
            d
            for d in versions
            if d.fields["effective_from"] <= day
            and (d.fields["effective_to"] is None or day <= d.fields["effective_to"])
        ]
    (version,) = versions
    return version.key


def facts_in(item: Item, code: str, pages: Iterable[int], text: str) -> list[bool]:
    """Which facts of the item a chunk holds; for an item without facts, whether it is on a gold
    page. A chunk of another document holds none."""
    from scripts.diagnostics.layer_analysis import stated
    from scripts.eval.run_natural_dev import _says
    from scripts.eval.run_rbac_dev import _fold

    gold = item.documents.get(code, None if item.documents else frozenset())
    if gold is None or (gold and not gold & set(pages)):
        return [False] * max(1, len(item.facts))
    if not item.facts:
        return [True]
    if item.set == TABLE_PARTS:
        return [has_all(text, parts) for parts in item.facts]
    if item.set in (PRIVATE, TABLE):  # as the grader of that set reads a value
        return [stated(value, text, item.question) for (value,) in item.facts]
    folded = _fold(text)
    return [any(_says(form, folded) for form in forms) for forms in item.facts]


def ranks_of(item: Item, chunks: Iterable[tuple[str, Iterable[int], str]]) -> list[int | None]:
    """For each fact, the place of the first chunk (document code, pages, text) that holds it."""
    ranks: list[int | None] = [None] * max(1, len(item.facts))
    for place, chunk in enumerate(chunks, 1):
        for n, held in enumerate(facts_in(item, *chunk)):
            if held and ranks[n] is None:
                ranks[n] = place
    return ranks


# --- measure -------------------------------------------------------------------------------------


def fixed_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"eaka-table-rows/{name}")


class _Prompt(BaseException):
    """Raised where the first prompt would be built. Not an Exception: no handler swallows it."""


class _Vectors:
    """An embedding provider that embeds each text once. With a file it keeps the vectors, by the
    digest of the text."""

    def __init__(self, provider: Any, path: Path | None = None) -> None:
        self.provider, self.path = provider, path
        self.passages: dict[str, tuple[float, ...]] = {}
        self.queries: dict[str, tuple[float, ...]] = {}
        if path and path.exists():
            kept = json.loads(path.read_text(encoding="utf-8"))
            if kept["model"] != provider.model_name:
                raise SystemExit(f"{path} has the vectors of another model")
            self.passages, self.queries = (
                {key: tuple(values) for key, values in kept[kind].items()}
                for kind in ("passages", "queries")
            )

    def __getattr__(self, name: str) -> Any:
        return getattr(self.provider, name)

    def keep(self) -> None:
        if self.path:
            kept = {"passages": self.passages, "queries": self.queries}
            save(self.path, {"model": self.provider.model_name, **kept})

    def _vector(self, values: tuple[float, ...]) -> Any:
        from app.embeddings.models import EmbeddingVector

        return EmbeddingVector(values, len(values), True, self.provider.model_name)

    def embed_passages(self, texts: Sequence[str]) -> Any:
        from app.embeddings.models import EmbeddingBatch

        new = {_digest(text): text for text in texts if _digest(text) not in self.passages}
        if new:
            vectors = self.provider.embed_passages(list(new.values())).vectors
            self.passages |= {k: v.values for k, v in zip(new, vectors, strict=True)}
        vectors = tuple(self._vector(self.passages[_digest(text)]) for text in texts)
        one = vectors[0]
        return EmbeddingBatch(vectors, len(vectors), one.dimensions, one.normalized, one.model_name)

    def embed_query(self, text: str) -> Any:
        key = _digest(text)
        if key not in self.queries:
            self.queries[key] = self.provider.embed_query(text).values
        return self._vector(self.queries[key])


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Loaded:
    names: dict[UUID, tuple[str, str]] = field(default_factory=dict)  # chunk -> name, group
    rows: dict[str, list[Row]] = field(default_factory=lambda: defaultdict(list))
    texts: dict[str, str] = field(default_factory=dict)


async def _load(
    corpus: Corpus, users: Mapping[str, Any], settings: Any, vectors: _Vectors, folder: Path
) -> Loaded:
    """The corpus through the app's own pipeline, into a database without documents."""
    from sqlalchemy import select

    import app.repositories.document_chunk_repository as chunk_repository
    from app.db.session import async_session_factory
    from app.models import (
        Document,
        DocumentAccessScope,
        DocumentChunk,
        DocumentPermission,
        DocumentStatus,
    )
    from app.services.document_processing_pipeline import create_document_processing_pipeline
    from app.storage.local import LocalFileStorage
    from scripts.eval.run_rbac_dev import _render_pdf

    loaded = Loaded()
    for doc in corpus.documents:
        file = doc.file or _render_pdf(doc.source, folder)
        data, document_id = file.read_bytes(), fixed_id(doc.key)
        department = doc.department and fixed_id(f"{corpus.name}/{doc.department}")
        async with async_session_factory() as session:
            session.add(
                Document(
                    id=document_id,
                    title=doc.title,
                    document_code=doc.code,
                    original_filename=file.name,
                    storage_key=file.name,
                    mime_type="application/pdf",
                    file_size=len(data),
                    checksum_sha256=hashlib.sha256(data).hexdigest(),
                    status=DocumentStatus.PROCESSING,
                    access_scope=DocumentAccessScope(doc.scope),
                    department_id=department,
                    uploaded_by=users["admin"].id,
                    **doc.fields,
                )
            )
            await session.flush()
            session.add_all(
                DocumentPermission(
                    document_id=document_id, user_id=users[name].id, created_by=users["admin"].id
                )
                for name in doc.grants
            )
            await session.commit()
        ids = (fixed_id(f"{doc.key}/{number}") for number in itertools.count())
        chunk_repository.uuid4 = ids.__next__
        await create_document_processing_pipeline(
            settings, storage=LocalFileStorage(file.parent), embedding_provider=vectors
        ).process(document_id)
        async with async_session_factory() as session:
            chunks = list(
                await session.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.document_id == document_id)
                    .order_by(DocumentChunk.chunk_index)
                )
            )
        number = {chunk.id: chunk.chunk_index for chunk in chunks}
        if number != {fixed_id(f"{doc.key}/{n}"): n for n in range(len(chunks))} or not chunks:
            raise SystemExit(f"{doc.key}: its chunks do not have the fixed ids")
        for chunk in chunks:
            if chunk.chunk_kind == "TABLE_ROW":
                row = Row(number.get(chunk.parent_chunk_id), chunk.text)
                loaded.rows[doc.key].append(row)
                loaded.names[chunk.id] = name_of(doc.key, row)
            else:
                name = f"{doc.key}/{chunk.chunk_index}"
                loaded.names[chunk.id] = (name, name)
                loaded.texts[name] = chunk.text
    return loaded


async def _ask(
    corpus: Corpus, revoked: bool, users: Mapping[str, Any], variant: str, settings: Any,
    vectors: _Vectors, loaded: Loaded,
) -> dict[str, Any]:  # fmt: skip
    """Every question up to its prompt. `revoked`: those asked after the grants are taken back."""
    import app.retrieval.authority as authority
    import app.services.grounded_answer_service as gas
    from app.chat.follow_up_resolver import resolve_conversation_question
    from app.retrieval.factory import create_hybrid_retrieval_service
    from app.services.answer_service_factory import create_grounded_answer_service

    def no_provider() -> Any:
        raise RuntimeError("this measurement must not reach an LLM or the web")

    hybrid = create_hybrid_retrieval_service(settings)
    semantic, keyword = hybrid.semantic_retrieval_service, hybrid.keyword_retrieval_service
    semantic.embedding_provider = vectors
    if variant == "C2":
        for repository, name in (
            (semantic.repository, "search_permitted_chunks"),
            (keyword.repository, "search_permitted_chunks_by_keyword"),
        ):
            setattr(repository, name, best_of_groups(getattr(repository, name)))
    seen: dict[UUID, set[UUID]] = defaultdict(set)  # document -> chunks
    for layer in (semantic, keyword):
        _watch(layer, seen)
    if variant == "C1":
        hybrid.retrieve = two_lists(hybrid.retrieve)
    providers = SimpleNamespace(get_provider=no_provider)
    service = create_grounded_answer_service(
        settings=settings,
        llm_provider_manager=providers,
        web_search_provider_manager=providers,
        hybrid_retrieval_service=hybrid,
    )
    doc_of = {fixed_id(doc.key): doc for doc in corpus.documents}
    blocked = set(corpus.revoke) if revoked else set()
    ranked: list[Any] = []
    select_hits = gas._simple_select_hits

    def selected(hits: Sequence[Any], **kwargs: Any) -> Any:
        ranked[:] = hits
        return select_hits(hits, **kwargs)

    answers = {}
    gas._simple_select_hits = selected
    try:
        for item in corpus.items:
            if item.after_revoking is not revoked:
                continue
            seen.clear()
            ranked.clear()
            now = settings.model_copy(update={"eval_as_of_date": item.as_of})
            authority.get_settings = lambda now=now: now
            resolved = resolve_conversation_question(item.question, messages=())
            sources: Sequence[Any] = ()
            try:
                await service._prepare_answer_draft(
                    current_user=users[item.account],
                    question=item.question,
                    conversation_context=SimpleNamespace(resolved_question=resolved),
                )
            except _Prompt as stop:
                sources = stop.args[0].sources
            in_prompt, in_order = (
                ranks_of(
                    item, [(doc_of[c.document_id].code, c.page_numbers, c.text) for c in found]
                )
                for found in (sources, ranked)
            )
            documents = [doc_of[document_id] for document_id in seen]
            names = [loaded.names[chunk_id] for ids in seen.values() for chunk_id in ids]
            answers[item.id] = {
                "set": item.set,
                "counted": item.counted,
                "reached": item.counted and None not in in_prompt,
                "held": sum(rank is not None for rank in in_prompt),
                "ranks": in_order if item.counted else [],
                "sources": dict(loaded.names[source.chunk_id] for source in sources),
                "text": sorted(name for name, group in names if name == group),
                "leaks": sorted(
                    doc.key
                    for doc in documents
                    if item.account not in doc.readers or (doc.key, item.account) in blocked
                ),
                "found": any(doc.code in item.documents for doc in documents),
            }
    finally:
        gas._simple_select_hits = select_hits
    return answers


def save(path: Path, data: Mapping[str, Any]) -> None:
    """In one step: a run that is killed while it writes leaves the file as it was."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".tmp")
    draft.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    draft.replace(path)


def open_result(path: Path, number: int, inputs: str) -> dict[str, Any]:
    """The result to go on with, or a new one."""
    if not path.exists():
        return {"round": number, "inputs": inputs, "done": [], "gold": {}, "configs": {}}
    out = json.loads(path.read_text(encoding="utf-8"))
    if (out["round"], out.get("inputs")) != (number, inputs):
        raise SystemExit(f"{path} is of another round, script or set: give a new --out")
    return out


async def run(
    corpora: Sequence[Corpus], configs: Sequence[str], path: Path, out: dict[str, Any], bench: Any
) -> None:
    """Every configuration that `out` does not have yet; `out` is written after each."""
    for corpus in corpora:
        by_rows: dict[str, list[str]] = defaultdict(list)
        for config in configs:
            if f"{corpus.name} {config}" not in out["done"]:
                by_rows[config.partition("-")[0]].append(config)
        for rows, left in by_rows.items():
            stop_when_memory_is_low(corpus.items)
            loaded = await bench.load(corpus, rows)
            if rows == "R1":
                for question, places in places_of(corpus.gold, loaded.rows, loaded.texts).items():
                    out["gold"][question] = [[p.row, p.group, p.header] for p in places]
            for config in left:
                stop_when_memory_is_low(corpus.items)
                answers = await bench.ask(corpus, config.partition("-")[2] or "C0", loaded)
                if ROWS[rows] is None:
                    # Without rows C1 and C2 must give what C0 gives: a check of the two patches.
                    for variant in ("C1", "C2"):
                        same = await bench.ask(corpus, variant, loaded)
                        if moved := [q for q, answer in answers.items() if answer != same[q]]:
                            raise SystemExit(f"{variant} is not C0 without rows: {moved}")
                kept = out["configs"].setdefault(config, {"chunks": 0, "rows": 0, "items": {}})
                kept["chunks"] += len(loaded.names)
                kept["rows"] += sum(map(len, loaded.rows.values()))
                kept["items"] |= answers
                out["done"].append(f"{corpus.name} {config}")
                save(path, out)


class _Bench:
    """The app's own pipeline and search on a PostgreSQL that holds nothing else."""

    def __init__(self, settings: Any, vectors: _Vectors) -> None:
        import app.services.grounded_answer_service as gas

        def prompt(*, source_registry: Any, **_: Any) -> Any:
            raise _Prompt(source_registry)

        self.settings, self.vectors = settings, vectors
        self.leave_out: list[str] = []
        self.users: dict[str, Any] = {}
        _patch_app(self.leave_out)
        gas.build_simple_grounded_prompt = prompt

    async def load(self, corpus: Corpus, rows: str) -> Loaded:
        from app.db.session import async_session_factory
        from app.models import Department, User, UserRole

        started = perf_counter()
        await self.clear()
        self.users = {
            name: User(
                id=fixed_id(f"{corpus.name}/{name}"),
                email=f"{name}.{corpus.name}@example.test",
                full_name=name,
                hashed_password="!",  # nobody logs in
                role=UserRole(role),
                department_id=department and fixed_id(f"{corpus.name}/{department}"),
                is_active=True,
            )
            for name, (role, department) in corpus.accounts.items()
        }
        async with async_session_factory() as session:
            for code in sorted({d for _, d in corpus.accounts.values() if d}):
                name = f"{corpus.name}/{code}"
                session.add(Department(id=fixed_id(name), code=name, name=name))
            await session.flush()
            session.add_all(self.users.values())
            await session.commit()
        self.leave_out[:] = ROWS[rows] or ()
        flag = {"document_table_row_chunking_enabled": ROWS[rows] is not None}
        with tempfile.TemporaryDirectory() as folder:
            loaded = await _load(
                corpus,
                self.users,
                self.settings.model_copy(update=flag),
                self.vectors,
                Path(folder),
            )
        self.vectors.keep()
        print(f"{corpus.name} {rows}: loaded in {perf_counter() - started:.0f} s", flush=True)
        return loaded

    async def ask(self, corpus: Corpus, variant: str, loaded: Loaded) -> dict[str, Any]:
        started = perf_counter()
        rest = (self.users, variant, self.settings, self.vectors, loaded)
        answers = await _ask(corpus, False, *rest)
        if corpus.revoke:
            await self._grants(corpus, give=False)
            answers |= await _ask(corpus, True, *rest)
            await self._grants(corpus, give=True)
        self.vectors.keep()
        print(f"  {variant}: asked in {perf_counter() - started:.0f} s", flush=True)
        return answers

    async def _grants(self, corpus: Corpus, *, give: bool) -> None:
        """Takes back the grants that a set revokes, or gives them again."""
        from sqlalchemy import delete

        from app.db.session import async_session_factory
        from app.models import DocumentPermission

        async with async_session_factory() as session:
            for key, account in corpus.revoke:
                document_id, user_id = fixed_id(key), self.users[account].id
                if give:
                    session.add(
                        DocumentPermission(
                            document_id=document_id,
                            user_id=user_id,
                            created_by=self.users["admin"].id,
                        )
                    )
                else:
                    await session.execute(
                        delete(DocumentPermission).where(
                            DocumentPermission.document_id == document_id,
                            DocumentPermission.user_id == user_id,
                        )
                    )
            await session.commit()

    async def clear(self) -> None:
        from sqlalchemy import text

        from app.db.session import async_session_factory

        async with async_session_factory() as session:
            await session.execute(text("TRUNCATE documents, users, departments CASCADE"))
            await session.commit()


async def measure(
    corpora: Sequence[Corpus], configs: Sequence[str], path: Path, out: dict[str, Any]
) -> None:
    """Needs the project's libraries, a migrated and empty PostgreSQL, and e5."""
    from sqlalchemy import func, select

    from app.core.config import get_settings
    from app.db.session import async_session_factory, dispose_database_engine
    from app.embeddings.factory import create_embedding_provider
    from app.models import Document, User

    settings = get_settings()
    async with async_session_factory() as session:
        held = [
            await session.scalar(select(func.count()).select_from(table))
            for table in (Document, User)
        ]
    if settings.app_env != "test" or any(held):
        raise SystemExit("measure loads documents: it needs APP_ENV=test and an empty database")
    logging.disable(logging.WARNING)  # the searches log every query's timing as a warning
    private = any(item.set == PRIVATE for corpus in corpora for item in corpus.items)
    kept = path.with_name("vectors.json") if private else None
    bench = _Bench(settings, _Vectors(create_embedding_provider(settings), kept))
    try:
        await run(corpora, configs, path, out, bench)
    finally:
        await bench.clear()
        await dispose_database_engine()


def _watch(layer: Any, seen: dict[UUID, set[UUID]]) -> None:
    """Note the document and the chunk of every hit that a search returns."""
    original = layer.retrieve

    async def retrieve(**kwargs: Any) -> Any:
        result = await original(**kwargs)
        for hit in result.hits:
            seen[hit.document_id].add(hit.chunk_id)
        return result

    layer.retrieve = retrieve


# --- report --------------------------------------------------------------------------------------


def _count(result: Mapping[str, Any], config: str, name: str) -> tuple[set[str], set[str]]:
    """The questions of the set with all values, and those with all their right rows."""
    items = {q: a for q, a in result["configs"][config]["items"].items() if a["set"] == name}
    gold = {q: [Place(*place) for place in result["gold"].get(q, ())] for q in items}
    return (
        {q for q, a in items.items() if a["reached"]},
        {q for q, a in items.items() if gold[q] and right_rows(gold[q], a["sources"])},
    )


def _sets(result: Mapping[str, Any]) -> list[str]:
    return list(dict.fromkeys(a["set"] for a in result["configs"]["R0"]["items"].values()))


def verdict(results: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """Why each configuration is dropped; an empty list when these sets do not drop it."""
    why: dict[str, list[str]] = {name: [] for name in results[0]["configs"] if name != "R0"}
    for number, result in enumerate(results, 1):
        for config, reasons in why.items():
            if leaks := sum(len(a["leaks"]) for a in result["configs"][config]["items"].values()):
                reasons.append(f"{leaks} permission leak{'s' * (leaks > 1)} (round {number})")
            for name in _sets(result):
                before, _ = _count(result, "R0", name)
                now, right = _count(result, config, name)
                if name not in REPORTED_ONLY and len(now) < len(before):
                    reasons.append(
                        f"below R0 on {name} (round {number}: {len(now)}, R0 {len(before)})"
                    )
                if name == PRIVATE and len(right) < THRESHOLD:
                    reasons.append(
                        f"{len(right)} questions with the right rows (round {number}), "
                        f"{THRESHOLD} needed"
                    )
    return why


def render(results: Sequence[Mapping[str, Any]]) -> str:
    first = results[0]
    names = _sets(first)
    lines = ["# Table rows: retrieval, no LLM", ""]
    lines += ["| Set | Configuration | All values, round 1 | round 2 | Right rows, round 1 | "
              "round 2 |", "|---|---|---|---|---|---|"]  # fmt: skip
    for name in names:
        items = {q: a for q, a in first["configs"]["R0"]["items"].items() if a["set"] == name}
        total, listed = sum(a["counted"] for a in items.values()), len(items.keys() & first["gold"])
        for config in first["configs"]:
            counts = [_count(result, config, name) for result in results]
            cells = [f"{len(values)} / {total}" for values, _ in counts]
            cells += [f"{len(right)} / {listed}" if listed else "-" for _, right in counts]
            lines.append(f"| {name} | {config} | {' | '.join(cells)} |")
    lines += ["", "**Against R0 of the same round**", ""]
    for config in first["configs"]:
        for name in names if config != "R0" else ():
            for number, result in enumerate(results, 1):
                before, now = (_count(result, c, name)[0] for c in ("R0", config))
                if before != now:
                    gained = ", ".join(sorted(now - before)) or "none"
                    lost = ", ".join(sorted(before - now)) or "none"
                    lines.append(
                        f"- {name}, {config}, round {number}: gained {gained}; lost {lost}"
                    )
    if TABLE_PARTS in names:
        lines += ["", "**Parts of the answer in the prompt**, lower round", ""]
        lines += [f"| Question | {' | '.join(first['configs'])} |"]
        lines += ["|---" * (len(first["configs"]) + 1) + "|"]
        for q, a in first["configs"]["R0"]["items"].items():
            if a["set"] == TABLE_PARTS:
                held = [min(r["configs"][c]["items"][q].get("held", 0) for r in results)
                        for c in first["configs"]]  # fmt: skip
                lines.append(f"| {q} | {' | '.join(f'{n} / {len(a["ranks"])}' for n in held)} |")
    lines += ["", "**Where the gold rows are**, round 1", ""]
    lines += ["| Set | Configuration | " + " | ".join(STATES) + " |", "|---" * 7 + "|"]
    for name in names:
        for config, data in first["configs"].items():
            states = Counter(
                state(Place(*place), data["items"][q]["sources"])
                for q, places in first["gold"].items()
                if q in data["items"] and data["items"][q]["set"] == name
                for place in places
            )
            if states:
                cells = " | ".join(str(states[s]) for s in STATES)
                lines.append(f"| {name} | {config} | {cells} |")
    lines += ["", "**Ranks of the values in the 10 hits**, round 1", ""]
    lines += ["| Set | Configuration | Recall@5 | MRR@10 |", "|---|---|---|---|"]
    for name in names:
        for config, data in first["configs"].items():
            asked = [a for a in data["items"].values() if a["set"] == name and a["counted"]]
            ranks = [a["ranks"] for a in asked]
            recall = fmean(recall_at_k(r, 5) for r in ranks)
            mrr = fmean(reciprocal_rank(r, 10) for r in ranks)
            lines.append(f"| {name} | {config} | {recall:.3f} | {mrr:.3f} |")
    never = [q for q, places in first["gold"].items() if not can_count([Place(*p) for p in places])]
    lines += ["", f"Questions whose rows can never all be there: {', '.join(never) or 'none'}.", ""]
    lines += ["**Crowding**, round 1", "",
              "| Configuration | Chunks | of them rows | Text candidates of R0 lost, mean of a "
              "question | Questions that lose one | Text chunks of R0's prompts lost |",
              "|---|---|---|---|---|---|"]  # fmt: skip
    base = first["configs"]["R0"]["items"]
    for config, data in first["configs"].items():
        lost = [len(set(base[q]["text"]) - set(a["text"])) for q, a in data["items"].items()]
        gone = sum(
            len(set(base[q]["sources"].values()) - set(a["sources"].values()))
            for q, a in data["items"].items()
        )
        lines.append(
            f"| {config} | {data['chunks']} | {data['rows']} | "
            f"{sum(lost) / len(lost):.1f} | {sum(n > 0 for n in lost)} / {len(lost)} | {gone} |"
        )
    same = all(
        {q: a["sources"] for q, a in result["configs"][c]["items"].items()}
        == {q: a["sources"] for q, a in first["configs"][c]["items"].items()}
        for result in results
        for c in first["configs"]
    )
    lines += ["", f"The rounds send the same chunks for every question: {'yes' if same else 'no'}."]
    for number, result in enumerate(results, 1):
        pairs = [a for q, a in result["configs"]["R0"]["items"].items()
                 if a["set"] == RBAC and a["counted"]]  # fmt: skip
        if pairs:
            found = sum(a["found"] for a in pairs)
            lines.append(f"Permission pairs that can show a leak, round {number}: {found} of "
                         f"{len(pairs)}.")  # fmt: skip
    lines += ["", "**The rule on these sets**", ""]
    for config, reasons in verdict(results).items():
        lines.append(
            f"- {config}: " + ("; ".join(["dropped", *reasons]) if reasons else "not dropped")
        )
    return "\n".join([*lines, ""])


def _standing(places: Sequence[Sequence[Mapping[str, Any]]]) -> dict[str, dict[str, Any]]:
    """For rule 4, each configuration that every place has measured: why it is dropped, its right
    rows on corpus_v3_dev and its questions with all values on the dev sets of all places (both of
    its lower round), and its row chunks."""
    for results in places:
        if [result["round"] for result in results] != [1, 2]:
            raise SystemExit("each place needs its round 1 and round 2, in this order")
    if not any(PRIVATE in _sets(results[0]) for results in places):
        raise SystemExit(f"the choice needs the results of {PRIVATE}")
    dropped = [verdict(results) for results in places]
    standing = {}
    for config in dropped[0]:
        if not all(config in reasons for reasons in dropped):
            continue
        right = values = 0
        for results in places:
            names = [name for name in _sets(results[0]) if name not in REPORTED_ONLY]
            counts = [{name: _count(result, config, name) for name in names} for result in results]
            values += min(sum(len(reached) for reached, _ in c.values()) for c in counts)
            if PRIVATE in names:
                right += min(len(c[PRIVATE][1]) for c in counts)
        standing[config] = {
            "dropped": [reason for reasons in dropped for reason in reasons[config]],
            "right": right,
            "values": values,
            "rows": sum(results[0]["configs"][config]["rows"] for results in places),
        }
    return standing


def choose(places: Sequence[Sequence[Mapping[str, Any]]]) -> list[str]:
    """Rule 4: the most right rows, then the most questions with all values, then the fewest row
    chunks. Empty when none passes; more than one when the rule does not separate them."""
    order = {
        config: (-found["right"], -found["values"], found["rows"])
        for config, found in _standing(places).items()
        if not found["dropped"]
    }
    return [config for config in order if order[config] == min(order.values())]


def render_choice(places: Sequence[Sequence[Mapping[str, Any]]]) -> str:
    lines = [
        f"| Configuration | Right rows, {PRIVATE} | All values, dev sets | Row chunks | Rule |",
        "|---|---|---|---|---|",
    ]
    for config, found in _standing(places).items():
        why = "; ".join(["dropped", *found["dropped"]]) if found["dropped"] else "passes"
        lines.append(
            f"| {config} | {found['right']} | {found['values']} | {found['rows']} | {why} |"
        )
    best = choose(places)
    if not best:
        says = "None passes: the flag stays off and the work stops."
    elif len(best) == 1:
        says = f"Chosen: {best[0]}."
    else:
        says = f"A tie the rule does not break: {', '.join(best)}. The owner decides."
    return "\n".join([*lines, "", says])


def _results(paths: Iterable[Path]) -> list[dict[str, Any]]:
    results = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    if any(PRIVATE in _sets(result) for result in results):
        not_on_github()
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    steps = parser.add_subparsers(dest="step", required=True)
    step = steps.add_parser("measure")
    step.add_argument("--round", type=int, choices=(1, 2), required=True)
    step.add_argument("--out", type=Path, required=True)
    step.add_argument("--configs", default=STAGE_1)
    step.add_argument("--private-set", type=Path)
    step.add_argument("--gold-rows", type=Path)
    step.add_argument("--table-set", type=Path, help="reported beside the private set")
    step = steps.add_parser("report")
    step.add_argument("results", type=Path, nargs=2)
    step = steps.add_parser("choose")
    step.add_argument("--actions", type=Path, nargs=2, required=True)
    step.add_argument("--laptop", type=Path, nargs=2, required=True)
    args = parser.parse_args(argv)

    if args.step == "report":
        print(render(_results(args.results)))
        return 0
    if args.step == "choose":
        print(render_choice([_results(args.actions), _results(args.laptop)]))
        return 0
    inputs = hashlib.sha256(Path(__file__).read_bytes())
    if args.private_set or args.gold_rows or args.table_set:
        guard_private(args.out)
        if not (args.private_set and args.gold_rows):
            raise SystemExit("a private set needs both --private-set and --gold-rows")
        inputs.update(args.private_set.read_bytes())
        if hashlib.sha256(args.gold_rows.read_bytes()).hexdigest() != GOLD_ROWS_SHA256:
            raise SystemExit("--gold-rows is not the list fixed before any run")
        if args.table_set:
            inputs.update(args.table_set.read_bytes())
        corpora = [corpus_v3(args.private_set, args.gold_rows, args.table_set)]
    else:
        corpora = [corpus_v2(), *(corpus_of_text(name) for name in (RBAC, *PLAIN_TEXT))]
    configs = args.configs.split(",")
    known = all(re.fullmatch("R[1-4]-C[012]", config) for config in configs[1:])
    if not known or not args.configs.startswith("R0,R1-"):
        raise SystemExit("--configs starts with R0,R1-C<n>; then R1 to R4 with -C0, -C1 or -C2")
    out = open_result(args.out, args.round, inputs.hexdigest())
    asyncio.run(measure(corpora, configs, args.out, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
