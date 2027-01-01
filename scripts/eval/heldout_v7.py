"""Held-out v7 (docs/ops/heldout-v7.md): the parts of heldout_v7.ps1 that decide something.

Everything of the set lives in /private, a volume in memory of the stack eaka-heldout7. The
commands run in one-off containers without a log; what they print is what the owner may see.

usage (from heldout_v7.ps1):
  heldout_v7.py lock --sha256 S --items N --recipient age1... --model-digest D --chunks "N H"
      stdin: `docker inspect` of the demo's api. Prints the lock.
  heldout_v7.py check <lock>    stdin: `docker inspect` of the stack's containers and volumes.
  heldout_v7.py chunks-sql      the count and the hash of corpus v3's text chunks, as SQL.
  heldout_v7.py save-env        the stack's throwaway passwords, from the environment to /private.
  heldout_v7.py call <corpus_v3_dev arguments>
      an error shows its type and item ids; its text goes to /private/errors.txt.
  heldout_v7.py dates <set>     exit 1 unless every item has one of the two reference dates.
  heldout_v7.py pack            /private/results-v7.tar.gz; prints its size in bytes.
  heldout_v7.py fake <xlsx> [--wrong-date]   the made-up workbook of a rehearsal; prints its word.
      --wrong-date: HO7-003 has a date that the import accepts and `dates` refuses.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import tarfile
import traceback
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval import corpus_v3_dev  # noqa: E402

PRIVATE = Path("/private")
BOOK = "heldout_v7.xlsx"
SEALED = "results-v7.tar.gz"
MODEL_CACHE = "eaka-pilot_model_cache"  # the e5 files: on disk, no text of the run, read-only
AS_OF = {"2026-12-15", "2027-01-15"}
_CHANGES_AN_ANSWER = re.compile(
    r"(?:CHAT|CHUNK|CITATION|CLAIM|EMBEDDING|HYBRID|KEYWORD|LLM|MIN_RELEVANCE|OCR|PDF|RAG|RERANKER"
    r"|RETRIEVAL|TOKENIZER|WEB_SEARCH)_"
)
_PRIVATE_NAME = re.compile(r"(?:KEY|SECRET|TOKEN|PASSWORD|URL|ENDPOINT|CX)$")
_SAFE = re.compile(r"HO7-\d+|\b\d+ items \(expected \d+|\b[A-Z]\w*(?:Error|Exception|Exit)\b")


def settings(env: Iterable[str]) -> dict[str, str]:
    """The settings that change an answer, without any secret or address."""
    pairs = dict(line.split("=", 1) for line in env)
    return {
        name: pairs[name]
        for name in sorted(pairs)
        if _CHANGES_AN_ANSWER.match(name) and not _PRIVATE_NAME.search(name)
    }


def make_lock(
    api: Mapping[str, Any],
    *,
    sha256: str,
    items: int,
    recipient: str,
    model_digest: str,
    chunks: str,
) -> dict[str, Any]:
    count, digest = chunks.split()
    return {
        "version": "heldout_v7",
        "sha256": sha256,
        "items": items,
        "age_recipient": recipient,
        "image": api["Config"]["Image"],
        "image_id": api["Image"],
        "model_digest": model_digest,
        "chunks": {"count": int(count), "sha256": digest},
        "settings": settings(api["Config"]["Env"]),
        "frozen_at": datetime.now(UTC).date().isoformat(),
        "rule": "runs once (docs/ops/heldout-v7.md); a changed workbook needs a new lock commit",
    }


def problems(inspected: Sequence[Mapping[str, Any]], lock: Mapping[str, Any]) -> list[str]:
    """What would let a text of the run reach a disk, a log or a browser, or is not the lock's."""
    containers = [i for i in inspected if "HostConfig" in i]
    in_memory = {
        volume["Name"]
        for volume in inspected
        if "HostConfig" not in volume
        and (options := volume.get("Options") or {}).get("type") == "tmpfs"
        and "noswap" in options.get("o", "").split(",")
    }
    found = []
    services = {}
    for container in containers:
        name = container["Config"]["Labels"]["com.docker.compose.service"]
        services[name] = container
        host = container["HostConfig"]
        if host["LogConfig"]["Type"] != "none":
            found.append(f"{name}: log driver {host['LogConfig']['Type']}, not none")
        if not host["Memory"] or host["MemorySwap"] != host["Memory"]:
            found.append(f"{name}: it can swap")
        if host["PortBindings"]:
            found.append(f"{name}: a port is published")
        for mount in container["Mounts"]:
            what = mount.get("Name") or mount.get("Source")
            if mount["Type"] == "volume" and what in in_memory:
                continue
            if mount["Type"] == "tmpfs" or (
                not mount["RW"] and (mount["Type"] == "bind" or what == MODEL_CACHE)
            ):
                continue
            found.append(f"{name}: {what} is on disk")
    for name in ("api", "vault"):
        if name not in services:
            found.append(f"{name}: not running")
        elif services[name]["Image"] != lock["image_id"]:
            found.append(f"{name}: not the image of the lock")
    if "api" in services:
        got, want = settings(services["api"]["Config"]["Env"]), lock["settings"]
        differ = sorted(k for k in {*got, *want} if got.get(k) != want.get(k))
        if differ:
            found.append(f"api: settings that are not the lock's: {', '.join(differ)}")
    return found


def chunks_sql() -> str:
    """Corpus v3 only: the demo may hold other documents as well."""
    from scripts.eval import bootstrap_corpus_v3 as v3

    names = ", ".join(f"'{d['code']} {d['version']}'" for d in v3.load_manifest())
    return (
        "select count(*) || ' ' || encode(sha256(convert_to(string_agg(c.content_sha256, ',' "
        "order by d.document_code, d.document_version, c.chunk_index), 'UTF8')), 'hex') "
        "from document_chunks c join documents d on d.id = c.document_id "
        f"where d.document_code || ' ' || d.document_version in ({names})"
    )


def call(argv: Sequence[str], private: Path = PRIVATE) -> int:
    """corpus_v3_dev, with the stack's passwords, and without the text of an error."""
    os.environ.update(json.loads((private / "env.json").read_text(encoding="utf-8")))
    try:
        return corpus_v3_dev.main(argv)
    except (Exception, SystemExit) as error:
        text = f"{traceback.format_exc()}\n"
        with (private / "errors.txt").open("a", encoding="utf-8") as errors:
            errors.write(text)
        shown = dict.fromkeys(_SAFE.findall(f"{type(error).__name__} {error}"))
        print(f"STOPPED ({', '.join(shown)}): the text is in the sealed results", flush=True)
        return 1


def pack(private: Path = PRIVATE) -> Path:
    """The set, the answers and the grades. Not the workbook, and not the passwords."""
    out = private / SEALED
    out.unlink(missing_ok=True)
    files = sorted(p for p in private.iterdir() if p.name not in ("env.json", BOOK, SEALED))
    with tarfile.open(out, "w:gz") as tar:
        for path in files:
            tar.add(path, arcname=f"heldout-v7/{path.name}")
    return out


# id, group, account, expected, documents, required, date, question
FAKE_ITEMS = (
    ("HO7-001", "A-MOT-TL", "staff", "ANSWER", "ND-CORP-001", "2026", "",
     "Nhân viên {word} muốn biết Nova Digital làm về lĩnh vực gì"),
    ("HO7-002", "C-NGOAI-CORPUS", "hr", "REFUSE", "", "", "2026-12-15",
     "Bể bơi {word} trên sân thượng mở cửa đến khi nào"),
    ("HO7-003", "C-NGOAI-CORPUS", "staff", "REFUSE", "", "", "2027-01-15",
     "Thực đơn {word} của tàu vũ trụ gồm những món nào"),
)  # fmt: skip
_FAKE_COLUMNS = (
    "ID", "Nhóm", "Tài khoản hỏi", "Hành vi kỳ vọng", "Mã tài liệu nguồn", "Giá trị bắt buộc",
    "Ngày tham chiếu", "Câu hỏi",
)  # fmt: skip


def fake_workbook(path: Path, wrong_date: bool = False) -> str:
    """The rehearsal's workbook: each question holds a word that exists nowhere else."""
    word = "zq" + "".join(secrets.choice("bcdfghjklmnpqrstvwxz") for _ in range(14))
    rows = [_FAKE_COLUMNS, *([c.format(word=word) for c in item] for item in FAKE_ITEMS)]
    if wrong_date:
        rows[-1][_FAKE_COLUMNS.index("Ngày tham chiếu")] = "2027-01-16"
    cells = "".join(
        f'<row r="{r}">'
        + "".join(
            f'<c r="{chr(65 + c)}{r}" t="inlineStr"><is><t>{escape(text)}</t></is></c>'
            for c, text in enumerate(row)
        )
        + "</row>"
        for r, row in enumerate(rows, start=1)
    )
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="Cau hoi" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{package}"><Relationship Id="rId1" Type="{rel}/worksheet" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData>{cells}</sheetData></worksheet>',
        )
    return word


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["call"]:  # its arguments are corpus_v3_dev's
        return call(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("lock")
    p.add_argument("--sha256", required=True)
    p.add_argument("--items", type=int, required=True)
    p.add_argument("--recipient", required=True)
    p.add_argument("--model-digest", required=True)
    p.add_argument("--chunks", required=True)
    sub.add_parser("check").add_argument("lock", type=Path)
    sub.add_parser("chunks-sql")
    sub.add_parser("save-env")
    sub.add_parser("dates").add_argument("set", type=Path)
    sub.add_parser("pack")
    p = sub.add_parser("fake")
    p.add_argument("workbook", type=Path)
    p.add_argument("--wrong-date", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "lock":
        lock = make_lock(
            json.load(sys.stdin)[0],
            sha256=args.sha256,
            items=args.items,
            recipient=args.recipient,
            model_digest=args.model_digest,
            chunks=args.chunks,
        )
        print(json.dumps(lock, ensure_ascii=False, indent=1))
    elif args.command == "check":
        found = problems(json.load(sys.stdin), json.loads(args.lock.read_text(encoding="utf-8")))
        for problem in found:
            print(f"FAIL  {problem}")
        print(f"{len(found)} problem(s)" if found else "stack: in memory, and as in the lock")
        return 1 if found else 0
    elif args.command == "chunks-sql":
        print(chunks_sql())
    elif args.command == "save-env":
        kept = {k: v for k, v in os.environ.items() if re.fullmatch(r"(?:V3|UAT)_\w+_PASSWORD", k)}
        (PRIVATE / "env.json").write_text(json.dumps(kept), encoding="utf-8")
    elif args.command == "dates":
        bad = [i["id"] for i in corpus_v3_dev.load_set(args.set) if i["as_of"] not in AS_OF]
        if bad:
            print(f"another reference date than {sorted(AS_OF)}: {bad}")
            return 1
    elif args.command == "pack":
        print(pack().stat().st_size)
    elif args.command == "fake":
        print(fake_workbook(args.workbook, args.wrong_date))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
