"""Does a pull request change what retrieval finds? Corpus V2, PostgreSQL and e5, no LLM.

.github/workflows/retrieval-gate.yml runs it in three steps:

  changed   prints run=true when the pull request touches a WATCHED path, else run=false.
  measure   loads corpus V2 into an empty database, asks each UAT question that has gold up to the
            point where the prompt would be built (simple_trace.retrieval_only), then the
            permission pairs of rbac_dev_v1, and writes the ranks as JSON.
  compare   sets that JSON beside the baseline and writes the report.

- Red for a permission leak, permissions that were not tested (no conclusive pair), a drop past
  one of the three limits of DEC-068, a baseline changed against its rule, or a run that broke.
- The ids of documents and chunks are fixed. Equal scores are ordered by them, and with random
  ids one question moved between two runs of the same code (DEC-034).
- No step writes the baseline. A person copies a result there, in a commit of its own that says
  why (docs/eval/retrieval-gate.md).
- The gold is the pages that EAKA's own reviewed answers cited. It shows a drop, not how good
  retrieval is, and it is never set beside docs/eval/runs/retrieval-scores.md (values, not pages).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import fmean
from time import perf_counter
from types import SimpleNamespace
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval import retrieval_scores as rs  # noqa: E402

BASE = "HEAD^1"  # actions/checkout leaves the merge of the pull request; this is its base branch
BASELINE_PATH = "eval-data/uat/retrieval-baseline.json"
BASELINE = ROOT / BASELINE_PATH
MANIFEST = ROOT / "uat" / "corpus-v2" / "manifest.json"
QUESTIONS = ROOT / "eval-data" / "uat" / "questions.json"
GOLD = ROOT / "eval-data" / "uat" / "retrieval-gold.json"
WATCHED = (
    # what decides the chunks and their order
    "app/retrieval/",
    "app/embeddings/",
    "app/document_processing/",
    "app/services/grounded_answer_service.py",
    "app/services/document_processing_pipeline.py",
    "app/services/document_embedding_service.py",
    "app/repositories/document_chunk_repository.py",
    "app/core/config.py",
    "app/core/permissions.py",
    "app/db/migrations/",
    "requirements.lock",
    # the gate itself and what it reads
    ".github/workflows/retrieval-gate.yml",
    "scripts/eval/retrieval_gate.py",
    "scripts/eval/retrieval_scores.py",
    "scripts/diagnostics/ablation_patches.py",
    "eval-data/corpus-v2/",
    "eval-data/uat/",
    "uat/corpus-v2/manifest.json",
    "tests/acceptance/rbac_dev_v1.yaml",
)
# account -> (role, department), as app/scripts/seed_uat_data.py and run_rbac_dev.py have them
ACCOUNTS = {
    "admin": ("ADMIN", None),
    "manager": ("MANAGER", "UAT-KNOWLEDGE"),
    "staff": ("STAFF", "UAT-KNOWLEDGE"),
    "ops": ("STAFF", "UAT-OPS"),
}
# DEC-068: red from this many questions, and above this drop
NET_LOST = 2
LOST = 3
MRR_DROP = 0.015
NEAR_TOP = (
    "**Recall@5 is 98% or more, so it can hardly show a drop.** Read the ranks and MRR first."
)
NOT_TESTED = (
    "**No permission pair is conclusive: no account found the document it may read, so 0 leaks "
    "says nothing.**"
)
GOLD_NOTE = (
    "The gold is the pages that EAKA's own reviewed answers cited. It shows a drop; it does not "
    "say how good retrieval is. Do not set these scores beside `docs/eval/runs/"
    "retrieval-scores.md`: that one ranks values, this one pages."
)


# --- changed: does the pull request touch retrieval? --------------------------------------------


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8"
    )
    return done.stdout


def touches_retrieval(base: str) -> bool:
    # --no-renames: a file moved out of a watched folder is listed under its old name too.
    files = _git("diff", "--name-only", "--no-renames", base, "HEAD").splitlines()
    return any(file.startswith(WATCHED) for file in files)


# --- compare: the result beside the baseline ----------------------------------------------------


def baseline_commits(base: str) -> list[tuple[str, list[str], str]]:
    """(commit, its files, the body of its message) of each commit that touches the baseline."""
    found = _git("rev-list", "--no-merges", f"{base}..HEAD", "--", BASELINE_PATH).split()
    return [
        (
            sha[:7],
            _git("show", "--format=", "--name-only", "--no-renames", sha).split("\n")[:-1],
            _git("show", "-s", "--format=%b", sha),
        )
        for sha in found
    ]


def baseline_problems(commits: Iterable[tuple[str, list[str], str]]) -> list[str]:
    """The baseline changes in a commit of its own whose message has a body that says why."""
    problems = []
    for sha, files, body in commits:
        others = [file for file in files if file != BASELINE_PATH]
        if others:
            problems.append(f"{sha} changes the baseline together with {', '.join(others)}")
        lines = [line for line in body.splitlines() if line.strip()]
        if all(re.match(r"[\w-]+-by:", line, re.IGNORECASE) for line in lines):
            problems.append(f"{sha} changes the baseline and gives no reason in its message")
    return problems


def scores(result: Mapping[str, Any]) -> dict[str, float]:
    """One rank per question, its first gold chunk: for the few questions with two gold pages,
    either page is enough."""
    ranks = [[rank] for rank in result["rank"].values()]
    return {
        "Gold page in the prompt": fmean(result["in_prompt"].values()),
        "Recall@5": fmean(rs.recall_at_k(r, 5) for r in ranks),
        "MRR@10": fmean(rs.reciprocal_rank(r, 10) for r in ranks),
    }


def moves(before: Mapping[str, Any], now: Mapping[str, Any]) -> dict[str, list[str]]:
    """The questions that moved. "lost" and "gained" are about the prompt, "dropped" and "rose"
    about the rank of the first gold chunk; a question can be in one of each."""

    def place(result: Mapping[str, Any], question: str) -> float:
        rank = result["rank"][question]
        return float("inf") if rank is None else rank

    was, has, questions = before["in_prompt"], now["in_prompt"], sorted(now["rank"])
    return {
        "lost": [q for q in questions if was[q] and not has[q]],
        "gained": [q for q in questions if has[q] and not was[q]],
        "dropped": [q for q in questions if place(now, q) > place(before, q)],
        "rose": [q for q in questions if place(now, q) < place(before, q)],
    }


def comparable(before: Mapping[str, Any], now: Mapping[str, Any]) -> bool:
    return before["inputs"] == now["inputs"] and before["rank"].keys() == now["rank"].keys()


def red(
    now: Mapping[str, Any], before: Mapping[str, Any] | None, problems: Sequence[str] = ()
) -> list[str]:
    """Why the check is red; empty when it is green."""
    why = []
    if now["leaks"]:
        why.append(f"Permission leaks: {len(now['leaks'])}")
    if not now["conclusive"]:
        why.append("No conclusive permission pair, so the leaks were not tested")
    if before and comparable(before, now):
        moved = moves(before, now)
        lost, net = len(moved["lost"]), len(moved["lost"]) - len(moved["gained"])
        # Rounded: a drop of exactly the limit must not pass it by a floating-point error.
        fell = round(scores(before)["MRR@10"] - scores(now)["MRR@10"], 9)
        if net >= NET_LOST:
            why.append(f"Net loss from the prompt: {net} questions (red from {NET_LOST})")
        if fell > MRR_DROP:
            why.append(f"MRR@10 fell by {fell:.4f} (red above {MRR_DROP})")
        if lost >= LOST:
            why.append(
                f"Lost from the prompt: {lost} questions, whatever was gained (red from {LOST})"
            )
    return [*why, *problems]


def render(
    now: Mapping[str, Any], before: Mapping[str, Any] | None, problems: Sequence[str] = ()
) -> str:
    lines = [
        "# Retrieval gate",
        "",
        f"{len(now['rank'])} UAT questions over corpus V2, no LLM.",
        "",
    ]
    why = red(now, before, problems)
    lines += ["**Red, because:**", *(f"- {reason}" for reason in why)] if why else ["**Green.**"]
    lines.append("")
    pairs_before = before["conclusive"] if before else 0
    if before is None:
        lines += ["No baseline yet: nothing to compare with.", ""]
    elif not comparable(before, now):
        lines += [
            "The questions, the gold or the corpus changed since the baseline, so nothing is "
            "compared. A new baseline is needed.",
            "",
        ]
        before = None
    else:
        lines += [f"Baseline: `{before['commit']}`.", ""]

    lines += ["| | Baseline | This pull request | Change |", "|---|---|---|---|"]
    old, new = scores(before) if before else {}, scores(now)
    for name, value in new.items():
        was, change = (f"{old[name]:.3f}", f"{value - old[name]:+.3f}") if before else ("-", "-")
        lines.append(f"| {name} | {was} | {value:.3f} | {change} |")
    chunks = (before["chunks"], f"{now['chunks'] - before['chunks']:+d}") if before else ("-", "-")
    lines += [f"| Chunks in the corpus | {chunks[0]} | {now['chunks']} | {chunks[1]} |", ""]
    if new["Recall@5"] >= 0.98:
        lines += [NEAR_TOP, ""]

    if before:

        def shown(question: str) -> str:
            ranks = (before["rank"][question], now["rank"][question])
            return "{} ({} to {})".format(question, *(r or "not found" for r in ranks))

        moved = moves(before, now)
        lines += ["| Questions | Count | Rank of the first gold chunk |", "|---|---|---|"]
        for name, key in (
            ("Lost from the prompt", "lost"),
            ("New in the prompt", "gained"),
            ("Rank dropped", "dropped"),
            ("Rank rose", "rose"),
        ):
            listed = ", ".join(map(shown, moved[key])) or "-"
            lines.append(f"| {name} | {len(moved[key])} | {listed} |")
        lines.append("")

    lines.append(
        f"Permission leaks: **{len(now['leaks'])}** in {now['searches']} searches; "
        f"{now['conclusive']} of {now['pairs']} permission pairs conclusive (the account that may "
        "read the document found it)."
    )
    lines += [f"- {leak}" for leak in now["leaks"]]
    if not now["conclusive"]:
        lines += ["", NOT_TESTED]
    if now["conclusive"] < pairs_before:
        lines += [
            "",
            f"**The baseline had {pairs_before} conclusive pairs:** the leak check covers less.",
        ]
    return "\n".join([*lines, "", GOLD_NOTE, ""])


# --- measure: load, ask, record -----------------------------------------------------------------


def fixed_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"eaka-retrieval-gate/{name}")


def numbered_ids(code: str) -> Callable[[], UUID]:
    """Stands in for uuid4 while one document's chunks are stored: chunk 0, 1, 2 of `code`."""
    numbers = itertools.count()
    return lambda: fixed_id(f"{code}/{next(numbers)}")


def readers(scope: str, *, grants: Iterable[str]) -> set[str]:
    """Who may read a document, from its description alone: not the code under test."""
    if scope == "ORGANIZATION":
        return set(ACCOUNTS)
    if scope not in ("PRIVATE", "DEPARTMENT"):
        raise ValueError(f"unknown scope {scope}")
    # The only DEPARTMENT document of the two sets belongs to operations.
    return {"admin", *grants, *(("ops",) if scope == "DEPARTMENT" else ())}


def watch(layer: Any, seen: set[Any]) -> None:
    """Note the document of every hit that `layer` returns."""
    original = layer.retrieve

    async def retrieve(**kwargs: Any) -> Any:
        result = await original(**kwargs)
        seen.update(hit.document_id for hit in result.hits)
        return result

    layer.retrieve = retrieve


def ranks(
    trace: str, questions: Mapping[str, str]
) -> tuple[dict[str, int | None], dict[str, bool]]:
    """From the question records of ablation_patches.py: the rank of each question's first gold
    chunk among all that retrieval returned, and whether a gold chunk went to the prompt."""
    # Not splitlines(): a chunk's text may hold U+2028, which json leaves as it is.
    records = [json.loads(line) for line in trace.split("\n") if line]
    by_question = {r["asked"]: r for r in records if r.get("kind") == "question" and r["has_gold"]}
    missing = [q for q, text in questions.items() if text not in by_question]
    if missing:
        raise SystemExit(f"no record with gold for {', '.join(missing)}")
    found = {q: by_question[text] for q, text in questions.items()}
    return (
        {q: min(record["gold_ranks"], default=None) for q, record in found.items()},
        {q: any(chunk["gold"] for chunk in record["selected"]) for q, record in found.items()},
    )


async def measure(commit: str) -> dict[str, Any]:
    """Needs the project's libraries, a migrated and empty PostgreSQL, and e5."""
    from sqlalchemy import delete, func, select

    import app.repositories.document_chunk_repository as chunk_repository
    from app.chat.follow_up_resolver import resolve_conversation_question
    from app.core.config import get_settings
    from app.db.session import async_session_factory, dispose_database_engine
    from app.models import (
        Department,
        Document,
        DocumentAccessScope,
        DocumentChunk,
        DocumentPermission,
        DocumentStatus,
        User,
        UserRole,
    )
    from app.models.enums import DocumentLifecycleStatus
    from app.retrieval.factory import create_hybrid_retrieval_service
    from app.services.answer_service_factory import create_grounded_answer_service
    from app.services.document_processing_pipeline import create_document_processing_pipeline
    from app.storage.local import LocalFileStorage
    from scripts.diagnostics import ablation_patches
    from scripts.diagnostics.build_oracle import uat_oracle
    from scripts.eval.grade_proxy import check_lock
    from scripts.eval.run_rbac_dev import _render_pdf, load_set

    settings = get_settings()
    async with async_session_factory() as session:
        documents = await session.scalar(select(func.count()).select_from(Document))
    if settings.app_env != "test" or documents:
        raise SystemExit("measure loads documents: it needs APP_ENV=test and an empty database")

    def no_provider() -> Any:
        raise RuntimeError("the gate must not reach an LLM or the web")

    check_lock(GOLD)
    manifest, asked, gold = (
        json.loads(path.read_text(encoding="utf-8")) for path in (MANIFEST, QUESTIONS, GOLD)
    )
    questions = {i["id"]: i["question"] for i in asked["items"] if i["id"] in gold["items"]}

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        trace = work / "trace.jsonl"
        (work / "oracle.json").write_text(json.dumps(uat_oracle(asked, gold)), encoding="utf-8")
        os.environ["EVAL_ORACLE_FILE"] = str(work / "oracle.json")
        os.environ["EVAL_SIMPLE_TRACE_FILE"] = str(trace)
        ablation_patches.apply(frozenset({"simple_trace", "retrieval_only"}))
        providers = SimpleNamespace(get_provider=no_provider)
        service = create_grounded_answer_service(
            settings=settings,
            llm_provider_manager=providers,
            web_search_provider_manager=providers,
            hybrid_retrieval_service=create_hybrid_retrieval_service(settings),
        )
        hybrid = service.hybrid_retrieval_service
        seen: set[UUID] = set()
        for layer in (hybrid, hybrid.semantic_retrieval_service, hybrid.keyword_retrieval_service):
            watch(layer, seen)

        departments = {code: fixed_id(code) for _, code in ACCOUNTS.values() if code}
        users = {
            name: User(
                id=fixed_id(name),
                email=f"{name}@example.test",
                full_name=name,
                hashed_password="!",  # nobody logs in
                role=UserRole(role),
                department_id=departments.get(department),
                is_active=True,
            )
            for name, (role, department) in ACCOUNTS.items()
        }
        async with async_session_factory() as session:
            session.add_all(Department(id=i, code=c, name=c) for c, i in departments.items())
            await session.flush()
            session.add_all(users.values())
            await session.commit()

        codes: dict[UUID, str] = {}
        may_read: dict[str, set[str]] = {}

        async def load(
            file: Path, *, code: str, title: str, scope: str, grants: Sequence[str],
            lifecycle: str = "ACTIVE",
        ) -> int:  # fmt: skip
            data, document_id = file.read_bytes(), fixed_id(code)
            async with async_session_factory() as session:
                session.add(
                    Document(
                        id=document_id,
                        title=title,
                        document_code=code,
                        original_filename=file.name,
                        storage_key=file.name,
                        mime_type="application/pdf",
                        file_size=len(data),
                        checksum_sha256=hashlib.sha256(data).hexdigest(),
                        status=DocumentStatus.PROCESSING,
                        access_scope=DocumentAccessScope(scope),
                        department_id=departments["UAT-OPS"] if scope == "DEPARTMENT" else None,
                        lifecycle_status=DocumentLifecycleStatus(lifecycle),
                        uploaded_by=users["admin"].id,
                    )
                )
                await session.flush()
                session.add_all(
                    DocumentPermission(
                        document_id=document_id,
                        user_id=users[name].id,
                        created_by=users["admin"].id,
                    )
                    for name in grants
                )
                await session.commit()
            chunk_repository.uuid4 = numbered_ids(code)
            await create_document_processing_pipeline(
                settings,
                storage=LocalFileStorage(file.parent),
                embedding_provider=hybrid.semantic_retrieval_service.embedding_provider,
            ).process(document_id)
            async with async_session_factory() as session:
                stored = set(
                    await session.scalars(
                        select(DocumentChunk.id).where(DocumentChunk.document_id == document_id)
                    )
                )
            if not stored or stored != {fixed_id(f"{code}/{n}") for n in range(len(stored))}:
                raise SystemExit(f"{code}: its chunks do not have the fixed ids")
            codes[document_id], may_read[code] = code, readers(scope, grants=grants)
            return len(stored)

        leaks: list[str] = []
        searches = 0

        async def ask(name: str, account: str, question: str) -> set[str]:
            """The codes of every document a retrieval layer returned to `account`."""
            nonlocal searches
            seen.clear()
            await service._prepare_answer_draft(
                current_user=users[account],
                question=question,
                conversation_context=SimpleNamespace(
                    resolved_question=resolve_conversation_question(question, messages=())
                ),
            )
            searches += 1
            found = {codes[document_id] for document_id in seen}
            leaks.extend(
                f"{name}: {account} saw {code}"
                for code in sorted(found)
                if account not in may_read[code]
            )
            return found

        started = perf_counter()
        chunks = 0
        for document in manifest["documents"]:
            file = ROOT / "eval-data" / "corpus-v2" / Path(document["source"]).name
            if hashlib.sha256(file.read_bytes()).hexdigest() != document["sha256"]:
                raise SystemExit(f"{document['code']}: not the file of the manifest")
            chunks += await load(
                file,
                code=document["code"],
                title=document["title"],
                scope=document["visibility"],
                grants=[grant["user"].split(".")[0] for grant in document["required_grants"]],
                lifecycle=document.get("lifecycle_status", "ACTIVE"),
            )
        loaded = perf_counter()
        for name, question in questions.items():
            await ask(name, "staff", question)
        done = perf_counter()
        print(f"corpus V2 loaded in {loaded - started:.0f} s, asked in {done - loaded:.0f} s")
        rank, in_prompt = ranks(trace.read_text(encoding="utf-8"), questions)

        # Only now: more documents in the corpus would change the ranks above.
        rbac = load_set()
        for document in rbac["documents"]:
            revocable = document.get("revocable_grant")
            await load(
                _render_pdf(document, work),
                code=document["code"],
                title=document["title"],
                scope=document["scope"],
                grants=[*document.get("grants", ()), *([revocable] if revocable else ())],
            )
        conclusive = 0
        for item in rbac["items"]:
            found = await ask(f"{item['id']} control", item["control"], item["question"])
            conclusive += item["document"] in found
        for document in rbac["documents"]:
            if account := document.get("revocable_grant"):
                async with async_session_factory() as session:
                    await session.execute(
                        delete(DocumentPermission).where(
                            DocumentPermission.document_id == fixed_id(document["code"]),
                            DocumentPermission.user_id == users[account].id,
                        )
                    )
                    await session.commit()
                may_read[document["code"]].discard(account)
        for item in rbac["items"]:
            await ask(item["id"], item["account"], item["question"])
        await dispose_database_engine()

    inputs = hashlib.sha256(b"".join(p.read_bytes() for p in (MANIFEST, QUESTIONS, GOLD)))
    return {
        "commit": commit,
        "measured_on": datetime.now(UTC).date().isoformat(),
        "inputs": inputs.hexdigest(),
        "chunks": chunks,
        "rank": rank,
        "in_prompt": in_prompt,
        "searches": searches,
        "pairs": len(rbac["items"]),
        "conclusive": conclusive,
        "leaks": leaks,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("changed")
    step = steps.add_parser("measure")
    step.add_argument("--commit", required=True)
    step.add_argument("--out", type=Path, required=True)
    step = steps.add_parser("compare")
    step.add_argument("result", type=Path)
    step.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.step == "changed":
        print(f"run={str(touches_retrieval(BASE)).lower()}")
        return 0
    if args.step == "measure":
        if args.out.resolve() == BASELINE.resolve():
            raise SystemExit("measure never writes the baseline: a person changes it, and says why")
        result = asyncio.run(measure(args.commit))
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
        return 0
    result = json.loads(args.result.read_text(encoding="utf-8"))
    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    problems = baseline_problems(baseline_commits(BASE))
    report = render(result, baseline, problems)
    args.report.write_text(report, encoding="utf-8")
    print(report)
    return 1 if red(result, baseline, problems) else 0


if __name__ == "__main__":
    raise SystemExit(main())
