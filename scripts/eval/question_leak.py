"""Compare code and question sets through hashed word 4-grams, without any question text.

usage (repo root, project venv):
  python scripts/eval/question_leak.py build    # needs artifacts/ and docs/eval/; prints counts
  python scripts/eval/question_leak.py check [--base HEAD | --staged] [--path <pathspec> ...]
  python scripts/eval/question_leak.py overlap
  python scripts/eval/question_leak.py scan <folder>   # an artifact about to be uploaded (DEC-039)
  python scripts/eval/question_leak.py add corpus_v3_dev <set.yaml>   # a set kept outside the repo
  python scripts/eval/question_leak.py heldout <workbook.xlsx>   # run by the person who holds it

`build` reads only the question of each dev and held-out item and writes
scripts/eval/question_fingerprints.json: salted hashes, never question or gold text. `check` and
`overlap` read only that file, so they need neither artifacts/ nor docs/eval/.

`heldout` is for a held-out set that nobody on the development side may open. Its holder runs it on
their own machine: it writes the fingerprints beside the workbook, compares them with every set
here, and ends with the lines that may be sent. They name no held-out question. The fingerprints
stay with the holder: the salt is public, so anyone who has them can test a guessed phrase.

Exit codes: 0 clean, 1 match found, 2 no usable question source or a usage/git error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import runpy
import subprocess
import sys
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FINGERPRINTS = ROOT / "scripts" / "eval" / "question_fingerprints.json"
DEV_SOURCE = ROOT / "artifacts" / "rag-h5-1-stress-uat.py"
LOCK = ROOT / "docs" / "eval" / "heldout-v1.lock"
HELDOUT = ROOT / "docs" / "eval" / "heldout-v1.yaml"
LOCK_V2 = ROOT / "docs" / "eval" / "heldout-v2-questions.lock"
HELDOUT_V2 = ROOT / "docs" / "eval" / "heldout-v2-questions.yaml"
LOCK_V3 = ROOT / "docs" / "eval" / "heldout-v3.lock"
HELDOUT_V3 = ROOT / "docs" / "eval" / "heldout-v3.yaml"
LOCK_V31 = ROOT / "docs" / "eval" / "heldout-v3.1.lock"
HELDOUT_V31 = ROOT / "docs" / "eval" / "heldout-v3.1.yaml"
RBAC_SOURCE = ROOT / "tests" / "acceptance" / "rbac_dev_v1.yaml"
RELEVANCE_SOURCE = ROOT / "tests" / "acceptance" / "answer_relevance_dev_v1.yaml"
FALSE_REFUSAL_SOURCE = ROOT / "tests" / "acceptance" / "false_refusal_dev_v1.yaml"
FALSE_REFUSAL_LOCK = ROOT / "tests" / "acceptance" / "false_refusal_dev_v1.lock"
FALSE_REFUSAL_V2_SOURCE = ROOT / "tests" / "acceptance" / "false_refusal_dev_v2.yaml"
FALSE_REFUSAL_V2_LOCK = ROOT / "tests" / "acceptance" / "false_refusal_dev_v2.lock"
COMPOUND_SOURCE = ROOT / "tests" / "acceptance" / "compound_partial_dev_v1.yaml"
COMPOUND_LOCK = ROOT / "tests" / "acceptance" / "compound_partial_dev_v1.lock"
NATURAL_SOURCE = ROOT / "tests" / "acceptance" / "natural_dev_v1.yaml"
NATURAL_LOCK = ROOT / "tests" / "acceptance" / "natural_dev_v1.lock"
SALT = b"eaka-question-fingerprint-v1"
GRAM_SIZE = 4
EXPECTED_COUNTS = {
    "dev": 100,
    "heldout": 40,
    "rbac": 18,
    "relevance": 25,
    "heldout_v2": 20,
    "false_refusal": 20,
    "false_refusal_v2": 24,
    "compound_partial": 12,
    "natural_dev": 20,
    "heldout_v3": 20,
    "heldout_v3_1": 17,
    "corpus_v3_dev": 80,
    "repro_hv4_dev": 11,
    "table_dev_v1": 15,
}
# Sets whose text stays outside the public repository (corpus_v3_dev.py): `add` fingerprints
# them from the private file, and `build`, which cannot read them, keeps their fingerprints.
# repro_hv4_dev (2026-12-03) is in the repository but fingerprinted with `add` too, so adding it
# did not need `build`, which reads the held-out files.
PRIVATE_SOURCES = ("corpus_v3_dev", "repro_hv4_dev", "table_dev_v1")
OVERLAP_LIMIT = 0.60
# What `check` reads: the code and every Markdown file, but not the corpus documents, whose
# sentences share words with the questions about them.
CHECKED_PATHS = ("app", "*.md", ":(exclude)eval-data")
ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
WORD = re.compile(r"\w+")


class QuestionSourceError(RuntimeError):
    """No usable question source: a check on it would prove nothing."""


def words(text: str) -> list[str]:
    """Fold case and diacritics, decoding \\uXXXX so escaped Vietnamese compares too."""
    decoded = ESCAPE.sub(lambda match: chr(int(match.group(1), 16)), text)
    stripped = "".join(
        ch for ch in unicodedata.normalize("NFD", decoded) if unicodedata.category(ch) != "Mn"
    )
    return WORD.findall(stripped.replace("đ", "d").replace("Đ", "D").casefold())


def _hash(gram: str) -> str:
    return hashlib.blake2b(gram.encode("utf-8"), digest_size=8, key=SALT).hexdigest()


def fingerprint(text: str) -> list[str]:
    tokens = words(text)
    if len(tokens) < GRAM_SIZE:
        return [_hash(" ".join(tokens))] if tokens else []
    grams = {" ".join(tokens[i : i + GRAM_SIZE]) for i in range(len(tokens) - GRAM_SIZE + 1)}
    return sorted(_hash(gram) for gram in grams)


def build_payload(
    dev: Iterable[tuple[str, str]],
    heldout: Iterable[tuple[str, str]],
    lock_sha256: str,
    rbac: Iterable[tuple[str, str]] = (),
    relevance: Iterable[tuple[str, str]] = (),
    heldout_v2: Iterable[tuple[str, str]] = (),
    lock_v2_sha256: str = "",
    false_refusal: Iterable[tuple[str, str]] = (),
    false_refusal_v2: Iterable[tuple[str, str]] = (),
    compound_partial: Iterable[tuple[str, str]] = (),
    natural_dev: Iterable[tuple[str, str]] = (),
    heldout_v3: Iterable[tuple[str, str]] = (),
    lock_v3_sha256: str = "",
    heldout_v3_1: Iterable[tuple[str, str]] = (),
    lock_v3_1_sha256: str = "",
) -> dict[str, Any]:
    dev_items = {case_id: fingerprint(question) for case_id, question in dev}
    heldout_items = {case_id: fingerprint(question) for case_id, question in heldout}
    rbac_items = {case_id: fingerprint(question) for case_id, question in rbac}
    relevance_items = {case_id: fingerprint(question) for case_id, question in relevance}
    v2_items = {case_id: fingerprint(question) for case_id, question in heldout_v2}
    false_refusal_items = {case_id: fingerprint(question) for case_id, question in false_refusal}
    fr_v2_items = {case_id: fingerprint(question) for case_id, question in false_refusal_v2}
    compound_items = {case_id: fingerprint(question) for case_id, question in compound_partial}
    natural_items = {case_id: fingerprint(question) for case_id, question in natural_dev}
    v3_items = {case_id: fingerprint(question) for case_id, question in heldout_v3}
    v31_items = {case_id: fingerprint(question) for case_id, question in heldout_v3_1}
    return {
        "version": 1,
        "gram_size": GRAM_SIZE,
        "sources": {
            "dev": {"count": len(dev_items), "items": dev_items},
            "heldout": {
                "count": len(heldout_items),
                "lock_sha256": lock_sha256,
                "items": heldout_items,
            },
            "rbac": {"count": len(rbac_items), "items": rbac_items},
            "relevance": {"count": len(relevance_items), "items": relevance_items},
            "false_refusal": {"count": len(false_refusal_items), "items": false_refusal_items},
            "false_refusal_v2": {"count": len(fr_v2_items), "items": fr_v2_items},
            "compound_partial": {"count": len(compound_items), "items": compound_items},
            "natural_dev": {"count": len(natural_items), "items": natural_items},
            "heldout_v2": {
                "count": len(v2_items),
                "lock_sha256": lock_v2_sha256,
                "items": v2_items,
            },
            "heldout_v3": {
                "count": len(v3_items),
                "lock_sha256": lock_v3_sha256,
                "items": v3_items,
            },
            "heldout_v3_1": {
                "count": len(v31_items),
                "lock_sha256": lock_v3_1_sha256,
                "items": v31_items,
            },
        },
    }


def load_fingerprints(
    path: Path = FINGERPRINTS,
    lock: Path = LOCK,
    expected: Mapping[str, int] = EXPECTED_COUNTS,
    lock_v2: Path = LOCK_V2,
    lock_v3: Path = LOCK_V3,
    lock_v3_1: Path = LOCK_V31,
) -> dict[str, Any]:
    """Return the fingerprints, or refuse when they cannot stand for the question sets."""
    if not path.is_file():
        raise QuestionSourceError(f"fingerprint file missing: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        sources = payload["sources"]
        counts = {name: len(sources[name]["items"]) for name in expected}
    except (ValueError, KeyError, TypeError) as exc:
        raise QuestionSourceError(f"fingerprint file unreadable: {exc}") from exc
    for name, count in expected.items():
        if counts[name] != count:
            raise QuestionSourceError(f"source {name} has {counts[name]} questions, not {count}")
        if not any(sources[name]["items"].values()):
            raise QuestionSourceError(f"source {name} has no fingerprints")
    if not lock.is_file():
        raise QuestionSourceError(f"held-out lock missing: {lock}")
    if json.loads(lock.read_text(encoding="utf-8"))["sha256"] != sources["heldout"]["lock_sha256"]:
        raise QuestionSourceError("fingerprints were built from another held-out file; rebuild")
    if "heldout_v2" in expected and (
        not lock_v2.is_file()
        or json.loads(lock_v2.read_text(encoding="utf-8"))["sha256"]
        != sources["heldout_v2"]["lock_sha256"]
    ):
        raise QuestionSourceError("fingerprints do not match the held-out v2 lock; rebuild")
    if "heldout_v3" in expected and (
        not lock_v3.is_file()
        or json.loads(lock_v3.read_text(encoding="utf-8"))["sha256"]
        != sources["heldout_v3"]["lock_sha256"]
    ):
        raise QuestionSourceError("fingerprints do not match the held-out v3 lock; rebuild")
    if "heldout_v3_1" in expected and (
        not lock_v3_1.is_file()
        or json.loads(lock_v3_1.read_text(encoding="utf-8"))["sha256"]
        != sources["heldout_v3_1"]["lock_sha256"]
    ):
        raise QuestionSourceError("fingerprints do not match the held-out v3.1 lock; rebuild")
    return payload


def find_hits(
    payload: Mapping[str, Any], lines: Iterable[tuple[str, int, str]]
) -> list[tuple[str, int, str, str]]:
    """Return (file, line, source, question id) for each added line sharing a question 4-gram."""
    index: dict[str, tuple[str, str]] = {}
    for source, data in payload["sources"].items():
        for case_id, hashes in data["items"].items():
            for value in hashes:
                index.setdefault(value, (source, case_id))
    hits = []
    for file, number, text in lines:
        tokens = words(text)
        # A question shorter than GRAM_SIZE is fingerprinted whole, so look for shorter runs too.
        grams = (
            " ".join(tokens[i : i + size])
            for size in range(GRAM_SIZE, 0, -1)
            for i in range(len(tokens) - size + 1)
        )
        for gram in grams:
            match = index.get(_hash(gram))
            if match:
                hits.append((file, number, *match))
                break
    return hits


def added_lines(root: Path, base: str, staged: bool, *paths: str) -> list[tuple[str, int, str]]:
    command = ["git", "-C", str(root), "diff", "--unified=0", "--no-color"]
    command += ["--cached"] if staged else [base]
    command += ["--", *paths]
    diff = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    result: list[tuple[str, int, str]] = []
    current, number = "?", 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            number = int(match.group(1)) if match else 0
        elif line.startswith("+"):
            result.append((current, number, line[1:]))
            number += 1
    return result


def max_overlap(payload: Mapping[str, Any]) -> tuple[float, str | None, str | None]:
    """Largest Jaccard similarity of any dev question with any held-out question."""
    best: tuple[float, str | None, str | None] = (0.0, None, None)
    sources = payload["sources"]
    development = {
        **sources["dev"]["items"],
        **sources.get("rbac", {}).get("items", {}),
        **sources.get("relevance", {}).get("items", {}),
        **sources.get("false_refusal", {}).get("items", {}),
        **sources.get("false_refusal_v2", {}).get("items", {}),
        **sources.get("compound_partial", {}).get("items", {}),
        **sources.get("natural_dev", {}).get("items", {}),
    }
    for dev_id, dev_hashes in development.items():
        left = set(dev_hashes)
        for heldout_id, heldout_hashes in sources["heldout"]["items"].items():
            right = set(heldout_hashes)
            union = left | right
            value = len(left & right) / len(union) if union else 0.0
            if value > best[0]:
                best = (value, dev_id, heldout_id)
    return best


def relevance_uat_overlap(payload: Mapping[str, Any]) -> tuple[float, str | None, str | None]:
    """Largest Jaccard similarity of a relevance dev question with a Q001-Q100 question."""
    best: tuple[float, str | None, str | None] = (0.0, None, None)
    sources = payload["sources"]
    for left_id, left_hashes in sources.get("relevance", {}).get("items", {}).items():
        left = set(left_hashes)
        for right_id, right_hashes in sources["dev"]["items"].items():
            right = set(right_hashes)
            union = left | right
            value = len(left & right) / len(union) if union else 0.0
            if value > best[0]:
                best = (value, left_id, right_id)
    return best


def source_overlap(
    payload: Mapping[str, Any], name: str, others: Iterable[str]
) -> dict[str, tuple[float, str | None, str | None]]:
    """Largest Jaccard similarity of one source with each of the others."""
    sources = payload["sources"]
    result = {}
    for other in others:
        best: tuple[float, str | None, str | None] = (0.0, None, None)
        for left_id, left_hashes in sources.get(name, {}).get("items", {}).items():
            left = set(left_hashes)
            for right_id, right_hashes in sources[other]["items"].items():
                union = left | set(right_hashes)
                value = len(left & set(right_hashes)) / len(union) if union else 0.0
                if value > best[0]:
                    best = (value, left_id, right_id)
        result[other] = best
    return result


def _heldout(workbook: Path) -> int:
    """The sheet "Cau hoi" of the corpus v3 template; a row whose ID does not start with HO is an
    example."""
    if not workbook.is_file():
        raise QuestionSourceError("the workbook is not there")
    if ROOT in workbook.resolve().parents:
        raise QuestionSourceError("move the workbook out of the repository first")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.eval import heldout_v3

    try:
        head, *rows = heldout_v3.read_sheet(workbook, "Cau hoi")
        case_id, question = head.index("ID"), head.index("Câu hỏi")
    except (StopIteration, ValueError) as exc:
        raise QuestionSourceError(
            'no sheet "Cau hoi" with the columns ID and Câu hỏi in row 1'
        ) from exc
    items = {
        row[case_id]: fingerprint(row[question])
        for row in rows
        if len(row) > question and row[case_id].startswith("HO") and row[question].strip()
    }
    if not items:
        raise QuestionSourceError("no question whose ID starts with HO")
    sources = load_fingerprints()["sources"]
    workbook.with_suffix(".fingerprints.json").write_text(
        json.dumps({"gram_size": GRAM_SIZE, "count": len(items), "items": items}, indent=0) + "\n",
        encoding="utf-8",
    )
    print(f"{len(items)} questions; fingerprints written beside the workbook")
    lines, clean = [], True
    for name, data in sources.items():
        pairs = [
            (len(set(left) & set(right)) / (len(set(left) | set(right)) or 1), left_id, right_id)
            for left_id, left in items.items()
            for right_id, right in data["items"].items()
        ]
        repeated = [pair for pair in pairs if pair[0] >= OVERLAP_LIMIT]
        for value, left_id, right_id in repeated:
            clean = False
            print(f"  {left_id} {name} {right_id} {value:.3f}")
        ids = ", ".join(sorted({right_id for _, _, right_id in repeated})) or "none"
        lines.append(
            f"{name}: largest overlap {max(pairs, default=(0.0,))[0]:.3f}, repeated: {ids}"
        )
    print("Send only the lines below; keep the workbook, the .json file and the lines above.")
    print("\n".join(lines))
    return 0 if clean else 1


def _build(output: Path) -> int:
    import yaml

    if not DEV_SOURCE.is_file() or not HELDOUT.is_file() or not LOCK.is_file():
        raise QuestionSourceError("build needs artifacts/ and docs/eval/ on this machine")
    lock_sha = json.loads(LOCK.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(HELDOUT.read_bytes()).hexdigest() != lock_sha:
        raise QuestionSourceError("held-out file does not match its lock")
    dev = [(row[0], row[2]) for row in runpy.run_path(str(DEV_SOURCE))["CORE"]]
    items = yaml.safe_load(HELDOUT.read_text(encoding="utf-8"))["items"]
    heldout = [(item["id"], item["question"]) for item in items]
    rbac_items = yaml.safe_load(RBAC_SOURCE.read_text(encoding="utf-8"))["items"]
    rbac = [(item["id"], item["question"]) for item in rbac_items]
    relevance_items = yaml.safe_load(RELEVANCE_SOURCE.read_text(encoding="utf-8"))["items"]
    relevance = [(item["id"], item["question"]) for item in relevance_items]
    if not HELDOUT_V2.is_file() or not LOCK_V2.is_file():
        raise QuestionSourceError("build needs the frozen held-out v2 questions")
    lock_v2_sha = json.loads(LOCK_V2.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(HELDOUT_V2.read_bytes()).hexdigest() != lock_v2_sha:
        raise QuestionSourceError("held-out v2 questions do not match their lock")
    v2_items = yaml.safe_load(HELDOUT_V2.read_text(encoding="utf-8"))["items"]
    v2 = [(item["id"], item["question"]) for item in v2_items]
    fr_lock_sha = json.loads(FALSE_REFUSAL_LOCK.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(FALSE_REFUSAL_SOURCE.read_bytes()).hexdigest() != fr_lock_sha:
        raise QuestionSourceError("false-refusal dev set does not match its lock")
    fr_items = yaml.safe_load(FALSE_REFUSAL_SOURCE.read_text(encoding="utf-8"))["items"]
    false_refusal = [(item["id"], item["question"]) for item in fr_items]
    fr_v2_lock_sha = json.loads(FALSE_REFUSAL_V2_LOCK.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(FALSE_REFUSAL_V2_SOURCE.read_bytes()).hexdigest() != fr_v2_lock_sha:
        raise QuestionSourceError("false-refusal dev v2 does not match its lock")
    fr_v2_items = yaml.safe_load(FALSE_REFUSAL_V2_SOURCE.read_text(encoding="utf-8"))["items"]
    false_refusal_v2 = [(item["id"], item["question"]) for item in fr_v2_items]
    compound_lock_sha = json.loads(COMPOUND_LOCK.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(COMPOUND_SOURCE.read_bytes()).hexdigest() != compound_lock_sha:
        raise QuestionSourceError("compound-partial dev set does not match its lock")
    compound_items = yaml.safe_load(COMPOUND_SOURCE.read_text(encoding="utf-8"))["items"]
    compound = [(item["id"], item["question"]) for item in compound_items]
    natural_lock_sha = json.loads(NATURAL_LOCK.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(NATURAL_SOURCE.read_bytes()).hexdigest() != natural_lock_sha:
        raise QuestionSourceError("natural dev set does not match its lock")
    natural_items = yaml.safe_load(NATURAL_SOURCE.read_text(encoding="utf-8"))["items"]
    natural = [(item["id"], item["question"]) for item in natural_items]
    if not HELDOUT_V3.is_file() or not LOCK_V3.is_file():
        raise QuestionSourceError("build needs the frozen held-out v3")
    lock_v3_sha = json.loads(LOCK_V3.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(HELDOUT_V3.read_bytes()).hexdigest() != lock_v3_sha:
        raise QuestionSourceError("held-out v3 does not match its lock")
    v3_items = yaml.safe_load(HELDOUT_V3.read_text(encoding="utf-8"))["items"]
    v3 = [(item["id"], item["question"]) for item in v3_items]
    if not HELDOUT_V31.is_file() or not LOCK_V31.is_file():
        raise QuestionSourceError("build needs the frozen held-out v3.1")
    lock_v31_sha = json.loads(LOCK_V31.read_text(encoding="utf-8"))["sha256"]
    if hashlib.sha256(HELDOUT_V31.read_bytes()).hexdigest() != lock_v31_sha:
        raise QuestionSourceError("held-out v3.1 does not match its lock")
    v31_items = yaml.safe_load(HELDOUT_V31.read_text(encoding="utf-8"))["items"]
    v31 = [(item["id"], item["question"]) for item in v31_items]
    payload = build_payload(
        dev,
        heldout,
        lock_sha,
        rbac,
        relevance,
        v2,
        lock_v2_sha,
        false_refusal,
        false_refusal_v2,
        compound,
        natural,
        v3,
        lock_v3_sha,
        v31,
        lock_v31_sha,
    )
    if output.is_file():
        previous = json.loads(output.read_text(encoding="utf-8"))["sources"]
        for name in PRIVATE_SOURCES:
            if name in previous:
                payload["sources"][name] = previous[name]
    output.write_text(json.dumps(payload, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"dev: {len(dev)}; held-out: {len(heldout)}; rbac dev: {len(rbac)}; "
        f"relevance dev: {len(relevance)}; held-out v2: {len(v2)}; "
        f"false-refusal dev: {len(false_refusal)}; false-refusal dev v2: {len(false_refusal_v2)}; "
        f"compound dev: {len(compound)}; natural dev: {len(natural)}; held-out v3: {len(v3)}; "
        f"held-out v3.1: {len(v31)}"
    )
    return 0


def _add(name: str, source: Path, output: Path = FINGERPRINTS) -> int:
    """Fingerprint a private set (YAML ``items`` with ``id`` and ``question``) into the file."""
    import yaml

    if name not in PRIVATE_SOURCES:
        raise QuestionSourceError(f"{name} is not a private source: {PRIVATE_SOURCES}")
    items = yaml.safe_load(source.read_text(encoding="utf-8"))["items"]
    payload = json.loads(output.read_text(encoding="utf-8"))
    fingerprints = {item["id"]: fingerprint(item["question"]) for item in items}
    payload["sources"][name] = {"count": len(fingerprints), "items": fingerprints}
    output.write_text(json.dumps(payload, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{name}: {len(fingerprints)}")
    return 0


def _check(args: argparse.Namespace) -> int:
    payload = load_fingerprints()
    lines = added_lines(Path(args.root).resolve(), args.base, args.staged, *args.path)
    hits = find_hits(payload, lines)
    counts = {name: data["count"] for name, data in payload["sources"].items()}
    print(f"checked {len(lines)} added line(s) against {counts}")
    if not hits:
        print("OK: no question 4-gram found in added lines")
        return 0
    print(f"POSSIBLE LEAK: {len(hits)} line(s)")
    for file, number, source, case_id in hits:
        print(f"  {file}:{number}: shares a 4-gram with {source} {case_id}")
    return 1


def scan_files(
    payload: Mapping[str, Any], root: Path
) -> tuple[int, list[tuple[str, int, str, str]]]:
    """find_hits over every line of every file under root, binary files included (DEC-039)."""
    files = sorted(p for p in root.rglob("*") if p.is_file())
    lines = [
        (path.relative_to(root).as_posix(), number, text)
        for path in files
        for number, text in enumerate(path.read_bytes().decode("utf-8", "replace").splitlines(), 1)
    ]
    return len(files), find_hits(payload, lines)


def _scan(root: Path) -> int:
    """Exit 1 when a file about to be uploaded shares a 4-gram with any question set; ids only."""
    if not root.is_dir():
        print(f"[error] {root} is not a folder", file=sys.stderr)
        return 2
    count, hits = scan_files(load_fingerprints(), root)
    if not hits:
        print(f"OK: no question 4-gram in {count} file(s) under {root}")
        return 0
    print(f"LEAK: {len(hits)} line(s) under {root} share a question 4-gram; nothing is uploaded")
    for file, number, source, case_id in hits:
        print(f"  {file}:{number}: {source} {case_id}")
    return 1


def _overlap() -> int:
    payload = load_fingerprints()
    value, dev_id, heldout_id = max_overlap(payload)
    print(f"max dev/held-out Jaccard: {value:.3f} ({dev_id}, {heldout_id}); limit {OVERLAP_LIMIT}")
    uat_value, relevance_id, uat_id = relevance_uat_overlap(payload)
    print(f"max relevance/Q001-Q100 Jaccard: {uat_value:.3f} ({relevance_id}, {uat_id})")
    # Reported only: the owner reviews these numbers, they block nothing.
    others = (
        "dev",
        "heldout",
        "relevance",
        "rbac",
        "false_refusal",
        "false_refusal_v2",
        "compound_partial",
    )
    for other, (found, left, right) in source_overlap(payload, "heldout_v2", others).items():
        print(f"held-out v2/{other} word 4-gram Jaccard: {found:.3f} ({left}, {right})")
    v3_others = (*others, "heldout_v2", "natural_dev")
    for other, (found, left, right) in source_overlap(payload, "heldout_v3", v3_others).items():
        print(f"held-out v3/{other} word 4-gram Jaccard: {found:.3f} ({left}, {right})")
    return 1 if max(value, uat_value) >= OVERLAP_LIMIT else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    build = sub.add_parser("build")
    build.add_argument("--output", type=Path, default=FINGERPRINTS)
    check = sub.add_parser("check")
    check.add_argument("--root", default=str(ROOT))
    check.add_argument("--base", default="HEAD")
    check.add_argument("--staged", action="store_true")
    check.add_argument("--path", nargs="+", default=CHECKED_PATHS)
    sub.add_parser("overlap")
    add = sub.add_parser("add", help="fingerprint a set kept outside the repository")
    add.add_argument("name")
    add.add_argument("source", type=Path)
    sub.add_parser("scan", help="an artifact folder about to be uploaded").add_argument(
        "folder", type=Path
    )
    sub.add_parser("heldout", help="for the holder of a held-out set").add_argument(
        "workbook", type=Path
    )
    args = parser.parse_args(argv)
    try:
        if args.mode == "build":
            return _build(args.output)
        if args.mode == "heldout":
            return _heldout(args.workbook)
        if args.mode == "scan":
            return _scan(args.folder)
        if args.mode == "add":
            return _add(args.name, args.source)
        return _check(args) if args.mode == "check" else _overlap()
    except QuestionSourceError as exc:
        print(f"[error] {exc}", file=sys.stderr)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"[error] git diff failed: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
