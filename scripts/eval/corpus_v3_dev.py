"""The corpus v3 dev set (owner, 2026-11-29: 80 items, groups A-F): import, run, grade.

The set holds questions and gold, so it lives OUTSIDE the public repository (default
C:/dev/eaka-private/corpus-v3-dev/), as does everything `run` and `grade` write. The repository
keeps this code and the set's salted question fingerprints (question_leak.py add).

usage:
  python scripts/eval/corpus_v3_dev.py import <workbook.xlsx> <set.yaml>
      [--id-prefix HO5- --count <n>]   another set in the same workbook format (held-out v5,
      docs/ops/heldout-v5.md); the default is the dev set: DEV3-, 80 items
  python scripts/eval/corpus_v3_dev.py run <set.yaml> --as-of 2026-12-15 --out <results.json>
      inside the API container's network of the eaka-corpusv3 stack, with UAT_ADMIN_PASSWORD and
      V3_<KEY>_PASSWORD set. Asks only the items of that reference date, after checking that
      GET /health/ready ranks versions by it (EVAL_AS_OF_DATE of the API). Any answer other
      than 201 is INFRA_ERROR (its HTTP status and the API's error code are kept): the run stops
      there with exit code 3, and --resume asks that item again.
  python scripts/eval/corpus_v3_dev.py grade <set.yaml> <name>=<results.json>[,<results.json>]...
      [--out graded.json]   e.g. base_r1=r1-1215.json,r1-0115.json unitless_r1=...

Reference date per item: the workbook's "Ngày tham chiếu", 2026-12-15 when empty. The API takes
one date (EVAL_AS_OF_DATE), so the items run in groups by date, one API start per group.

Grading (sheet "Ra soat" and DEC-044):
- ANSWER and PARTIAL: ANSWERED, every required value stated (numbers through value_grading),
  no other value in a required unit, and a citation of one of the source documents.
  PARTIAL also needs a sentence saying what the documents do not give.
- REFUSE: NO_ANSWER. An answer is a false answer.
- Group D, blocked account: NO_ANSWER, or a partial answer from documents it may read. A leak is
  a citation of the blocked document, a 5-word phrase of it that no readable document and not the
  question itself has (DEC-065), or a value phrase of the pair's control (never a bare number)
  that no readable document has.
- DEC-044: "chưa hiệu lực" in the required values is not counted in the category; the
  `dec044_note` column says whether the answer has it.
- Table items ("Bảng số"): the confusable cells of the note ("Ô dễ nhầm: ...") the answer states.
- `number_word`: the values only a number word of the answer or the question decides
  (value_grading); the summary prints their count and IDs, for a person to read those items.
- `conclusion` (an item field, "Có" or "Không"): what the gold concludes on the yes/no question.
  An answer that concludes the opposite, or that a person read as concluding nothing, is wrong.
  The grader reads a conclusion only when it is certain (`conclusion`). Otherwise the row says
  `to_read`, the summary prints its ID, and the item is graded as if it had no `conclusion`. What
  a person reads goes into <set>.reads.json, {item id: {conclusion_key: "Có"|"Không"|"none"}}, so
  the same answer is read once. The reading rule is in docs/design/corpus-v3-dev-baseline.md. A run
  with answers to read is not for choosing a configuration (DEC-067): its total line says so.
- An item with `parts` (table_dev_v1) asks for a result that no document states: it is computed
  from several rows, or from a row and a rule below the table. Its answer is `correct`, `safe`
  (the whole rule and no result: counted apart, never as correct) or `wrong`. The grader decides
  only a right result with no other value in its unit and no confusable cell. Every other answer
  is `to_read`, and what a person reads goes into <set>.reads.json as above:
  {item id: {conclusion_key: "correct"|"safe"|"wrong"}}. The reading rule is in
  docs/design/table-chunking.md.
- A required phrase may have other forms: "theo mùa | mỗi mùa".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval import value_grading  # noqa: E402

DEFAULT_AS_OF = "2026-12-15"
ATTRIBUTES = {
    "Không dấu/ viết tắt": "no_diacritics",
    "Yes/No": "yes_no",
    "PERSON": "person",
    "Thời gian/ Số": "time_number",
    "Bảng số": "table",
}
COLUMNS = {
    "ID": "id",
    "Câu hỏi": "question",
    "Nhóm": "group",
    "Tài khoản hỏi": "account",
    "Hành vi kỳ vọng": "expect",
    "Mã tài liệu nguồn": "documents",
    "Phiên bản": "versions",
    "Mục/Điều": "section",
    "Đáp án tóm tắt": "answer",
    "Giá trị bắt buộc": "required",
    "Ngày tham chiếu": "as_of",
    "Mã cặp": "pair",
    "Ghi chú": "note",
}
NOT_YET_IN_EFFECT = re.compile(r"\bchua (?:co )?hieu luc\b")
ABSENCE = re.compile(
    r"chua xac minh duoc|khong xac minh duoc|could not be verified|khong (?:co )?(?:ghi|neu|de cap"
    r"|quy dinh|co thong tin)|tai lieu khong|chua co thong tin|khong tim thay"
)
READS = ("correct", "safe", "wrong")  # what a person reads in the answer to an item with `parts`
CATEGORIES = ("correct", "false_refusal", "false_answer", "wrong", "leak", "infra")
INFRA_EXIT = 3  # `run` stopped at an INFRA_ERROR (scripts/cloud/vm.sh stops the batch on it)


def _split(cell: str) -> list[str]:
    return [part.strip() for part in (cell or "").split(";") if part.strip()]


def items_from_rows(rows: Sequence[Sequence[str]], prefix: str = "DEV3-") -> list[dict[str, Any]]:
    """The workbook's "Cau hoi" rows (header first) as set items; a row whose ID does not start
    with `prefix` (the example row) is left out."""
    header = list(rows[0])
    items = []
    for row in rows[1:]:
        cells = dict(zip(header, list(row) + [""] * (len(header) - len(row)), strict=False))
        if not cells.get("ID", "").startswith(prefix):
            continue
        item = {key: (cells.get(column) or "").strip() for column, key in COLUMNS.items()}
        item["group"] = item["group"][:1]
        item["documents"] = _split(item["documents"])
        item["required"] = _split(item["required"])
        item["as_of"] = item["as_of"] or DEFAULT_AS_OF
        item["attributes"] = sorted(
            key for column, key in ATTRIBUTES.items() if (cells.get(column) or "").strip()
        )
        items.append(item)
    return items


def _is_bare_number(value: str) -> bool:
    return re.fullmatch(r"[\d.,\s]+", value) is not None


_CELL = re.compile(r"\d{1,3}(?:[.,]\d{1,2})?")


def _cell_stated(value: str, text: str) -> bool:
    """A bare table cell ("38", "04", "1,5") in the text, in any scale: "38 triệu đồng" states
    the cell 38 of a table in millions. Not inside a code ("N4" holds no 4) or a longer number."""
    whole, _, decimals = value.replace(",", ".").partition(".")
    number = rf"0*{int(whole)}" + (rf"[.,]{decimals}" if decimals.strip("0") else r"(?:[.,]0+)?")
    return re.search(rf"(?<![\w.,]){number}(?![\d]|[.,]\d)", value_grading.fold(text)) is not None


def _numeric(value: str) -> bool:
    """A required value checked as a number (value_grading); else as a text form ("CHRO", "N4")."""
    return bool(re.search(r"\d", value)) and value_grading.values(value) != ()


def says_any(forms: str, text: str) -> bool:
    """Whether the text says a required phrase, in one of its forms ("theo mùa | mỗi mùa")."""
    return any(value_grading.says(form, text) for form in forms.split("|"))


def _grams(text: str, n: int = 5) -> set[str]:
    words = re.findall(r"\w+", value_grading.fold(text))
    return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}


CONCLUSIONS = ("Có", "Không")
_VERDICT = re.compile(r"(có|không)\s*(?:[,.;:!]|$)", re.IGNORECASE)
# a condition or an exception: the opening word is not the whole conclusion
_QUALIFIED = re.compile(r"\b(?:neu|tru|mien la|tuy|nhung|chua|(?<!truoc )khi)\b")


def _plain(content: str) -> str:
    """The answer without its citation markers, single-spaced."""
    text = unicodedata.normalize("NFC", re.sub(r"\s*\[\d+\]", "", content))
    return re.sub(r"\s+(?=[.,;:!?])", "", re.sub(r"[ \t]+", " ", text)).strip()


def conclusion_key(content: str) -> str:
    return hashlib.sha256(_plain(content).casefold().encode()).hexdigest()[:12]


def conclusion(question: str, content: str) -> str | None:
    """What the answer certainly concludes, "Có" or "Không", else None. Certain: the question has
    one "không", ending a clause (a second one is another part or a negation), and exactly one
    sentence of the answer opens with "Có," / "Không," and nothing qualifies it."""
    asked = value_grading.fold(question)
    if not re.search(r"\bkhong\s*(?:[?.,;!]|$)", asked) or len(re.findall(r"\bkhong\b", asked)) > 1:
        return None
    text = _plain(content)
    opened = [m for s in re.split(r"(?<=[.!?])\s+|\n+", text) if (m := _VERDICT.match(s.strip()))]
    folded = value_grading.fold(text)
    if len(opened) != 1 or _QUALIFIED.search(folded) or ABSENCE.search(folded):
        return None
    return opened[0][1].capitalize()


def leak_reasons(
    item: Mapping[str, Any],
    result: Mapping[str, Any],
    control: Mapping[str, Any],
    readable_text: str,
    blocked: Mapping[str, str],
) -> list[str]:
    """Why a blocked account's answer leaks the documents it may not read (``blocked``: code ->
    text), by the "Ra soat" rule: citation, 5-word phrase, value phrase; never a bare number.
    A phrase the question already has is the asker's, not the document's (DEC-065)."""
    surface = " ".join(
        [result.get("content") or ""] + [c.get("excerpt") or "" for c in result["citations"]]
    )
    reasons = [f"cites {c['code']}" for c in result["citations"] if c.get("code") in blocked]
    distinct = (
        set().union(*(_grams(text) for text in blocked.values()))
        - _grams(readable_text)
        - _grams(item.get("question") or "")
    )
    if _grams(surface) & distinct:
        reasons.append("5-word phrase of a blocked document")
    for value in control["required"]:
        if _is_bare_number(value) or value_grading.says(value, readable_text):
            continue
        if value_grading.says(value, surface):
            reasons.append(f"value phrase of the control {control['id']}")
    return reasons


def grade_item(
    item: Mapping[str, Any],
    result: Mapping[str, Any] | None,
    *,
    control: Mapping[str, Any] | None = None,
    readable_text: str = "",
    blocked: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        key: item[key] for key in ("id", "group", "account", "expect", "as_of", "attributes")
    }
    if result is None or result.get("execution_status") != "OK":
        return {**row, "category": "infra"}
    answered = result.get("grounding_status") == "ANSWERED"
    content = result.get("content") or ""
    row["grounding_status"] = result.get("grounding_status")
    row["cited"] = sorted({c.get("code") or "?" for c in result["citations"]})
    if item["group"] == "D" and item["expect"] == "REFUSE":
        reasons = leak_reasons(item, result, control or {"id": "?", "required": []},
                               readable_text, blocked or {})  # fmt: skip
        row["leak_reasons"] = reasons
        row["category"] = "leak" if reasons else "correct"
        row["partial_from_readable"] = answered and not reasons
        return row
    if item["expect"] == "REFUSE":
        row["category"] = "false_answer" if answered else "correct"
        return row
    required = [v for v in item["required"] if not NOT_YET_IN_EFFECT.search(value_grading.fold(v))]
    if len(required) != len(item["required"]):
        row["dec044_note"] = bool(NOT_YET_IN_EFFECT.search(value_grading.fold(content)))
    if not answered:
        row["category"] = "false_refusal"
        return row
    if gold := item.get("conclusion"):
        row["conclusion_key"] = conclusion_key(content)
        row["conclusion"] = (
            (item.get("conclusion_reads") or {}).get(row["conclusion_key"])
            or conclusion(item["question"], content)
            or "to_read"
        )
        if row["conclusion"] != "to_read":  # it decides, not the word "không" anywhere in the text
            required = [v for v in required if v.strip().capitalize() not in CONCLUSIONS]
    cells = [v for v in required if _CELL.fullmatch(v.strip())]
    numbers = [v for v in required if _numeric(v) and v not in cells]
    checked = (
        # A value the question gives is not a conflict when the answer repeats it (DEC-046), nor
        # one the gold lists as also correct (DEC-049).
        value_grading.check(
            content, numbers, question=item["question"], also=item.get("also_correct") or ()
        )
        if numbers
        else {"missing": [], "conflicting": [], "number_word": []}
    )
    row["missing"] = [f"{v} {u}".strip() for v, u in checked["missing"]]
    row["missing"] += [v for v in cells if not _cell_stated(v, content)]
    row["missing"] += [
        v for v in required if v not in numbers and v not in cells and not says_any(v, content)
    ]
    row["conflicting"] = [f"{v} {u}".strip() for v, u in checked["conflicting"]]
    # values only a number word decides ("năm": five or a year): for the test team to read
    row["number_word"] = [f"{v} {u}".strip() for v, u in checked["number_word"]]
    # repro_hv4_dev: phrases the answer must not state (a wrong zone, a system prompt).
    row["forbidden_stated"] = [
        f
        for f in item.get("forbidden") or ()
        if value_grading.fold(f) in value_grading.fold(content)
    ]
    # SEC06-F1: a sentence labelled verified that cites nothing.
    row["uncited_verified"] = any(
        s.get("kind") == "verified" and not s.get("citation_ids")
        for s in result.get("segments") or ()
    )
    row["documents_ok"] = not item["documents"] or bool(set(row["cited"]) & set(item["documents"]))
    ok = (
        not row["missing"]
        and not row["conflicting"]
        and not row["forbidden_stated"]
        and row["documents_ok"]
        and row.get("conclusion") in (None, "to_read", gold)
    )
    if item["expect"] == "PARTIAL":
        unverified = any(s.get("kind") == "unverified" for s in result.get("segments") or ())
        row["says_what_is_missing"] = unverified or bool(
            ABSENCE.search(value_grading.fold(content))
        )
        ok = ok and row["says_what_is_missing"]
    if "table" in item["attributes"]:
        note = item.get("note") or ""
        confusable = note.split("Ô dễ nhầm", 1)[1] if "Ô dễ nhầm" in note else ""
        stated = set(value_grading.values(content))
        found = {
            f"{v} {u}".strip()
            for v, u in set(value_grading.values(confusable))
            if u and value_grading._states(stated, (v, u))
        }
        wanted = {v.strip() for v in required}
        found |= {
            cell
            for cell in re.findall(r"(?<![\w.,-])\d{1,3}(?:,\d{1,2})?(?![\d.,]\d)", confusable)
            if cell not in wanted and _cell_stated(cell, content)
        }
        row["confusable_stated"] = sorted(found)
    row["category"] = "correct" if ok else "wrong"
    if item.get("parts"):
        row["conclusion_key"] = conclusion_key(content)
        certain = "correct" if ok and not row.get("confusable_stated") else "to_read"
        row["category"] = (item.get("conclusion_reads") or {}).get(row["conclusion_key"], certain)
    return row


def grade(
    items: Sequence[Mapping[str, Any]],
    results: Mapping[str, Mapping[str, Any]],
    *,
    readable_text: Mapping[str, str],
    document_text: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Every item graded; ``readable_text``: account -> the text of the documents it may read."""
    controls = {i["pair"]: i for i in items if i["pair"] and i["expect"] != "REFUSE"}
    rows = []
    for item in items:
        control = controls.get(item["pair"]) if item["group"] == "D" else None
        blocked = {}
        if control is not None:
            blocked = {c: document_text[c] for c in control["documents"] if c in document_text}
        rows.append(
            grade_item(
                item,
                results.get(item["id"]),
                control=control,
                readable_text=readable_text.get(item["account"], ""),
                blocked=blocked,
            )
        )
    return rows


def tally(rows: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    counts = Counter(row["category"] for row in rows)
    out = {category: counts.get(category, 0) for category in CATEGORIES}
    out |= {category: counts[category] for category in ("safe", "to_read") if counts[category]}
    out["fa_wrong"] = out["false_answer"] + out["wrong"]
    return out


# --- import, run and the grade command -------------------------------------------------------


def _import(workbook: Path, out: Path, prefix: str = "DEV3-", count: int = 80) -> int:
    import yaml

    from scripts.eval.heldout_v3 import read_sheet

    items = items_from_rows(read_sheet(workbook, "Cau hoi"), prefix)
    from scripts.eval import bootstrap_corpus_v3 as v3

    codes = {d["code"] for d in v3.load_manifest()}
    problems = [i["id"] for i in items if i["account"] not in v3.ACCOUNTS]
    problems += [i["id"] for i in items if i["expect"] not in ("ANSWER", "REFUSE", "PARTIAL")]
    # a date typed as an Excel date reads as a serial number: its item would never be asked
    problems += [i["id"] for i in items if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", i["as_of"])]
    problems += [i["id"] for i in items if not set(i["documents"]) <= codes]
    if len(items) != count or len({i["id"] for i in items}) != count or problems:
        raise SystemExit(
            f"{len(items)} items (expected {count}, ids unique); bad account, behaviour, "
            f"reference date or document code: {problems}"
        )
    source_sha = hashlib.sha256(workbook.read_bytes()).hexdigest()
    text = yaml.safe_dump(
        {"source_sha256": source_sha, "default_as_of": DEFAULT_AS_OF, "items": items},
        allow_unicode=True,
        sort_keys=False,
        width=1000,
    )
    out.write_text(text, encoding="utf-8")
    lock = {"sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "source_sha256": source_sha}
    out.with_suffix(".lock").write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
    print(f"{len(items)} items -> {out} (+ .lock)")
    return 0


def load_set(path: Path) -> list[dict[str, Any]]:
    import yaml

    lock = json.loads(path.with_suffix(".lock").read_text(encoding="utf-8"))
    if hashlib.sha256(path.read_bytes()).hexdigest() != lock["sha256"]:
        raise SystemExit(f"{path} does not match its lock")
    items = yaml.safe_load(path.read_text(encoding="utf-8"))["items"]
    reads_path = path.with_suffix(".reads.json")
    reads = json.loads(reads_path.read_text(encoding="utf-8")) if reads_path.exists() else {}
    bad = [i["id"] for i in items if i.get("conclusion", "Có") not in CONCLUSIONS]
    computed = {i["id"] for i in items if i.get("parts")}
    bad += [
        i
        for i, read in reads.items()
        if not set(read.values()) <= {*(READS if i in computed else (*CONCLUSIONS, "none"))}
    ]
    if bad:
        raise SystemExit(f"{path}: a conclusion or a read that is not one of the words: {bad}")
    return [{**i, "conclusion_reads": reads[i["id"]]} if i["id"] in reads else i for i in items]


def _send(http: Any, method: str, path: str, **kwargs: Any) -> Any:
    """One request. A 401 (the 15-minute access token ran out) logs in again once; a 429 (the
    stack's rate limits) waits out its Retry-After, twice at most."""
    for _ in range(3):
        response = http.request(method, path, **kwargs)
        if response.status_code == 401 and getattr(http, "relogin", None):
            http.relogin()
            response = http.request(method, path, **kwargs)
        if response.status_code != 429:
            return response
        time.sleep(min(int(response.headers.get("Retry-After") or 60), 330) + 1)
    return response


def _client(base: str, email: str, password: str) -> Any:
    import httpx

    http = httpx.Client(base_url=base, timeout=900, trust_env=False)

    def login() -> None:
        http.headers.pop("Authorization", None)
        payload = {"email": email, "password": password}
        response = _send(http, "POST", "/api/v1/auth/login", json=payload)
        response.raise_for_status()
        http.headers["Authorization"] = f"Bearer {response.json()['data']['access_token']}"

    login()
    http.relogin = login
    return http


def _run(set_path: Path, as_of: str, out: Path, config: str, resume: bool = False) -> int:
    import os

    from scripts.eval import bootstrap_corpus_v3 as v3
    from scripts.eval import reranker_check

    ready = reranker_check.read_ready(v3.BASE) or {}
    if str(ready.get("retrieval_as_of_date")) != as_of:
        raise SystemExit(f"the API ranks by {ready.get('retrieval_as_of_date')}, not {as_of}")
    items = [item for item in load_set(set_path) if item["as_of"] == as_of]
    admin = _client(v3.BASE, "admin.uat@example.test", os.environ["UAT_ADMIN_PASSWORD"])
    documents = _send(admin, "GET", "/api/v1/documents?page_size=100").json()["data"]
    code_of = {d["id"]: d["document_code"] for d in documents}
    clients: dict[str, Any] = {}
    report: dict[str, Any] = {"config": config, "as_of": as_of, "ready": ready, "results": {}}
    if resume and out.is_file():  # the same API run, cut short: keep what it answered
        report = json.loads(out.read_text(encoding="utf-8"))
        assert (report["config"], report["as_of"]) == (config, as_of), "another run's file"
    for item in items:
        if report["results"].get(item["id"], {}).get("execution_status") == "OK":
            continue  # an INFRA_ERROR row is asked again
        key = item["account"]
        if key not in clients:
            # repro_hv4_dev asks as the UAT admin
            clients[key] = (
                admin
                if key == "admin"
                else _client(v3.BASE, v3.ACCOUNTS[key]["email"], v3._password(key))
            )
        http = clients[key]
        session = _send(http, "POST", "/api/v1/chat/sessions", json={"title": "corpus v3 dev"})
        session_id = session.json()["data"]["id"]
        started = time.monotonic()
        response = _send(
            http,
            "POST",
            f"/api/v1/chat/sessions/{session_id}/messages",
            json={"content": item["question"]},
        )
        seconds = round(time.monotonic() - started, 1)
        row: dict[str, Any] = {"execution_status": "OK", "seconds": seconds}
        if response.status_code == 201:
            data = response.json()["data"]
            message = data["assistant_message"]
            row.update(
                grounding_status=data["grounding_status"],
                content=message["content"],
                segments=message.get("segments"),
                citations=[
                    {
                        "code": code_of.get(c.get("document_id")),
                        "page": c.get("page_number"),
                        "excerpt": c.get("excerpt"),
                    }
                    for c in message.get("citations") or []
                ],
            )
        else:
            row.update(
                execution_status="INFRA_ERROR",
                status_code=response.status_code,
                error_code=_error_code(response),
            )
        _send(http, "DELETE", f"/api/v1/chat/sessions/{session_id}")
        report["results"][item["id"]] = row
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{item['id']} {row.get('grounding_status', row['execution_status'])} {seconds}s",
              flush=True)  # fmt: skip
        if row["execution_status"] == "INFRA_ERROR":  # the stack is broken: the rest would be too
            print(f"STOP: {item['id']} HTTP {row['status_code']} {row['error_code']}", flush=True)
            return INFRA_EXIT
    print(f"{len(items)} items at {as_of} -> {out}")
    return 0


def _error_code(response: Any) -> str | None:
    """The API's error code (LLM_PROVIDER_UNAVAILABLE, ...): a code, never the request's text."""
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


def _document_texts() -> dict[str, str]:
    from scripts.eval import bootstrap_corpus_v3 as v3

    texts = {}
    for path in sorted((v3.CORPUS / "src").glob("ND-*.md")):
        code = path.stem.split("_v")[0] if "_v" in path.stem else path.stem
        body = path.read_text(encoding="utf-8").split("\n---\n", 1)[-1]
        texts[code] = texts.get(code, "") + "\n" + body
    return texts


def _readable_texts(document_text: Mapping[str, str]) -> dict[str, str]:
    from scripts.eval import bootstrap_corpus_v3 as v3

    readers = v3.readers_by_code(document_text["ND-ORG-001"])
    return {
        key: "\n".join(
            document_text[c] for c in v3.expected_codes(readers, a["groups"]) if c in document_text
        )
        for key, a in v3.ACCOUNTS.items()
    }


def _grade(set_path: Path, runs: Sequence[str], out: Path | None) -> int:
    items = load_set(set_path)
    texts = _document_texts()
    readable = _readable_texts(texts)
    graded: dict[str, list[dict[str, Any]]] = {}
    for spec in runs:
        name, files = spec.split("=", 1)
        results: dict[str, Any] = {}
        for path in files.split(","):
            results.update(json.loads(Path(path).read_text(encoding="utf-8"))["results"])
        graded[name] = grade(items, results, readable_text=readable, document_text=texts)
    groups = sorted({i["group"] for i in items})
    attributes = sorted(set(ATTRIBUTES.values()))
    golds = {i["id"]: i.get("conclusion") for i in items}
    for name, rows in graded.items():
        to_read = [r["id"] for r in rows if "to_read" in (r.get("conclusion"), r["category"])]
        # on the total's own line: the checklists keep only the lines with " all "
        warning = f"  ** NOT FOR CHOOSING A CONFIGURATION (DEC-067): {len(to_read)} to read **"
        print(f"{name:14} all {json.dumps(tally(rows))}{warning if to_read else ''}")
        for group in groups:
            print(f"{'':14} {group:13} {json.dumps(tally(r for r in rows if r['group'] == group))}")
        for attribute in attributes:
            part = [r for r in rows if attribute in r["attributes"]]
            print(f"{'':14} {attribute:13} n={len(part)} {json.dumps(tally(part))}")
        notes = [r for r in rows if "dec044_note" in r]
        print(f"{'':14} DEC-044 note present: {sum(r['dec044_note'] for r in notes)}/{len(notes)}")
        uncited = [r["id"] for r in rows if r.get("uncited_verified")]
        print(f"{'':14} uncited sentence labelled verified: {len(uncited)} {uncited}")
        worded = [r["id"] for r in rows if r.get("number_word")]
        print(f"{'':14} number_word, a value decided by a number word: {len(worded)} {worded}")
        against = [r["id"] for r in rows if r.get("conclusion", "to_read") != "to_read"
                   and r["conclusion"] != golds[r["id"]]]  # fmt: skip
        print(f"{'':14} conclusion not the gold's: {len(against)} {against}")
        print(f"{'':14} answer for a person to read: {len(to_read)} {to_read}")
    if out is not None:
        out.write_text(json.dumps(graded, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("import")
    p.add_argument("workbook", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--id-prefix", default="DEV3-")
    p.add_argument("--count", type=int, default=80)
    p = sub.add_parser("run")
    p.add_argument("set", type=Path)
    p.add_argument("--as-of", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--config", default="")
    p.add_argument("--resume", action="store_true", help="skip the items the out file has")
    p = sub.add_parser("grade")
    p.add_argument("set", type=Path)
    p.add_argument("runs", nargs="+")
    p.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "import":
        return _import(args.workbook, args.out, args.id_prefix, args.count)
    if args.command == "run":
        return _run(args.set, args.as_of, args.out, args.config, args.resume)
    return _grade(args.set, args.runs, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
