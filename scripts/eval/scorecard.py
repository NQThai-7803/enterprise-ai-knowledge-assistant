"""One Markdown page on where EAKA does well and badly, from the saved results of a run.

usage: python scripts/eval/scorecard.py <meta.json> [<meta.json> ...] [--out docs/eval/scorecard.md]

A meta file describes one run (META) and names its three result files, relative to itself:
the rows of retrieval_metrics.py --out, the output of corpus_v3_dev.py grade and the layers.json
of layer_analysis.py. They hold gold, so they stay outside the repository; the page holds
counts, scores and, for one note, item IDs. Nothing is measured here.

It refuses, naming fields and item IDs only:
- a meta file with a field missing;
- result files that disagree with it or with each other: the number of questions, the items,
  their category, the answers left to read, or what retrieval found;
- several runs, one column each, that differ in a field of SAME: numbers of two measurements or
  of two gradings (before and after DEC-067) are not set side by side.
A run with answers still to read is shown with the DEC-067 warning.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval import retrieval_scores as rs  # noqa: E402

DESCRIBES = {
    "set": "Question set",
    "questions": "Questions",
    "measured_on": "Measured on",
    "commit": "Commit",
    "configuration": "Configuration",
    "grading": "Grading rule",
    "graded_on": "Graded on",
    "graded_with_commit": "Commit of the grader",
    "to_read": "Answers a person still has to read",
}
META = ("run", *DESCRIBES, "retrieval_rows", "graded", "layers")
SAME = ("set", "questions", "measured_on", "commit", "grading")
# corpus_v3_dev.CATEGORIES and layer_analysis.LAYERS, which need the application's libraries to
# import. A name that is not here is refused, so a new one cannot go uncounted.
CATEGORIES = ("correct", "false_refusal", "false_answer", "wrong", "leak", "infra")
LAYERS = {
    "retrieval_recall": "Search: a needed value is not in the first 20 chunks.",
    "retrieval_selection": "Choice: every value was found, not every one reached the prompt.",
    "generation": "Writing: the prompt had what it takes, and the model refused, left something "
    "out or stated something wrong.",
    "verification": "Checking: a draft had every value, and the validator refused it.",
    "grading": "The answer has every value and is still not right: read by hand.",
    "gate": "Stopped before the search.",
}
READ_WITH = "Read it with `Refused wrongly`: a system that always refuses gets full marks here."
KINDS = {
    "ANSWER": ("questions the documents answer in full", "EAKA must answer and cite the source."),
    "PARTIAL": (
        "questions the documents answer only in part",
        "EAKA must give that part and say what is missing.",
    ),
    "REFUSE": (
        "questions to refuse",
        f"The documents have no answer, or this person may not read it. {READ_WITH}",
    ),
}
Item = Mapping[str, Any]
Line = tuple[str, str, str]  # metric, value, what it means


def load(path: Path) -> dict[str, Any]:
    """One run: its meta, graded items, the layer of each and the retrieval rows, consistent."""

    def need(ok: bool, problem: str) -> None:
        if not ok:
            raise SystemExit(f"{path.name}: {problem}")

    def no_item(checks: Mapping[str, Sequence[str]]) -> None:
        for problem, ids in checks.items():
            need(not ids, f"{problem}: {', '.join(ids)}")

    meta = json.loads(path.read_text(encoding="utf-8"))
    absent = [key for key in META if meta.get(key) in (None, "")]
    need(not absent, f"missing {', '.join(absent)}")
    rows, graded, layers = (
        json.loads((path.parent / meta[key]).read_text(encoding="utf-8"))
        for key in ("retrieval_rows", "graded", "layers")
    )
    need(meta["run"] in graded, f"the graded file has no run {meta['run']}")
    graded, items = graded[meta["run"]], {item["id"]: item for item in layers["items"]}

    counts = (meta["questions"], len(graded), len(layers["items"]))
    need(len(set(counts)) == 1, "questions in meta, graded and layers: {}, {}, {}".format(*counts))
    need(sorted(r["id"] for r in graded) == sorted(items), "graded and layers: different items")
    no_item(
        {
            "unknown category": [r["id"] for r in graded if r["category"] not in CATEGORIES],
            "graded and layers disagree on the category": [
                r["id"] for r in graded if r["category"] != items[r["id"]]["category"]
            ],
            "unknown layer": [
                n
                for n, i in items.items()
                if i["category"] != "correct" and i["layer"] not in LAYERS
            ],
        }
    )
    to_read = sum(r.get("conclusion") == "to_read" for r in graded)
    need(to_read == meta["to_read"], f"to_read is {meta['to_read']}, the graded file has {to_read}")

    needed = sorted(n for n, i in items.items() if i["required_count"])
    need(
        sorted(r["id"] for r in rows) == needed,
        f"{len(rows)} retrieval rows, {len(needed)} items with a value to find, or different items",
    )
    rs.check(rows)
    no_item(
        {
            "no value_ranks_applied": [r["id"] for r in rows if "value_ranks_applied" not in r],
            "retrieval rows and layers are not of one run": [
                r["id"] for r in rows if not _same_retrieval(r, items[r["id"]])
            ],
        }
    )
    return {"meta": meta, "graded": graded, "layers": list(items.values()), "rows": rows}


def _same_retrieval(row: Item, item: Item) -> bool:
    if "retrieval" not in item:  # stopped before the search
        return True
    found, needed = map(int, item["retrieval"]["values_top20"].split("/"))
    return row["required"] == needed and row["all_top20"] == (found == needed)


def _of(count: int, total: int) -> str:
    return f"{count} of {total}" if total else "not measured"


def _count(category: str, among: Sequence[Item]) -> str:
    return _of(sum(r["category"] == category for r in among), len(among))


def answers(graded: Sequence[Item]) -> list[Line]:
    done = [r for r in graded if r["category"] != "infra"]
    answerable = [r for r in done if r["expect"] != "REFUSE"]
    blocked = [r for r in done if "leak_reasons" in r]  # the grader looked for a leak
    unanswerable = [r for r in done if r["expect"] == "REFUSE" and "leak_reasons" not in r]
    return [
        ("**Right**", _count("correct", done), "EAKA did what the question calls for."),
        *(
            (f"- {name}", _count("correct", [r for r in done if r["expect"] == kind]), meaning)
            for kind, (name, meaning) in KINDS.items()
        ),
        (
            "**Refused wrongly**",
            _count("false_refusal", answerable),
            "The documents answer the question, and EAKA said they do not.",
        ),
        (
            "**Wrong**",
            _count("wrong", answerable),
            "EAKA answered, and a value, the conclusion or the source is wrong or missing.",
        ),
        (
            "**Answered without a basis**",
            _count("false_answer", unanswerable),
            "The documents do not have the answer, and EAKA gave one.",
        ),
        (
            "**Permission leaks**",
            _count("leak", blocked),
            "The person may not read the document, and the answer showed some of it. Must be 0.",
        ),
        (
            "Not graded",
            _count("infra", graded),
            "A technical failure. It is left out of the lines above.",
        ),
    ]


def failures(layers: Sequence[Item]) -> dict[str, int]:
    """Layer -> the items whose first failed layer it is."""
    return {layer: sum(i["layer"] == layer for i in layers) for layer in LAYERS}


def search(rows: Sequence[Item]) -> list[Line]:
    _, field, cutoffs, mrr = rs.RANKINGS[0]  # after the version filter: what the prompt gets
    lines = []
    for name, s in rs.score(rows, field, cutoffs, mrr).items():
        metric, k = name.split("@")
        meaning = "The mean of 1 / the rank of the first useful chunk: 1 if always first."
        if metric == "Recall":
            meaning = f"The share of a question's needed values within rank {k}, averaged."
        lines.append((name, f"{s['mean']:.3f} ({s['low']:.3f}-{s['high']:.3f})", meaning))
    return lines


def in_short(run: Mapping[str, Any], found: Sequence[Line]) -> list[str]:
    kinds = {}
    for kind, (name, _) in KINDS.items():
        asked = [r for r in run["graded"] if r["expect"] == kind and r["category"] != "infra"]
        if asked:
            kinds[name] = sum(r["category"] == "correct" for r in asked) / len(asked)
    value = {name.strip("*- "): cell for name, cell, _ in [*answers(run["graded"]), *found]}
    best, worst = max(kinds, key=kinds.__getitem__), min(kinds, key=kinds.__getitem__)
    failed = failures(run["layers"])
    layer = max(failed, key=failed.__getitem__)
    return [
        f"- **Right:** {value['Right']} questions. Refused wrongly: {value['Refused wrongly']}. "
        f"Wrong: {value['Wrong']}. Permission leaks: {value['Permission leaks']}.",
        f"- **Best at:** {best}, {value[best]} right."
        + (f" {READ_WITH}" if best == KINDS["REFUSE"][0] else ""),
        f"- **Worst at:** {worst}, {value[worst]} right.",
        f"- **Search:** Recall@5 {value['Recall@5']}, MRR@10 {value['MRR@10']}.",
        f"- **Fails most often at:** `{layer}`, {_of(failed[layer], sum(failed.values()))} "
        f"failures. {LAYERS[layer]}",
    ]


def notes(run: Mapping[str, Any]) -> list[str]:
    """What a reader would take the layer table wrongly for."""
    graded = {r["id"]: r for r in run["graded"]}
    found = sum(r["all_top20"] and not r["as_run"] for r in run["rows"])
    out = [
        f"- `retrieval_metrics.py` counts {found} questions found but not in the prompt: only the "
        "question's own documents count there, and right answers are included. In this table any "
        "document in the prompt counts, and only failed questions are included."
    ]
    # With no conflicting value and the right source, only the conclusion can have failed them
    # (corpus_v3_dev.grade_item, layer_analysis.layer_of).
    concluded = [
        i["id"]
        for i in run["layers"]
        if i["layer"] == "grading"
        and graded[i["id"]].get("conclusion")
        and graded[i["id"]]["documents_ok"]
        and not graded[i["id"]]["conflicting"]
    ]
    if concluded:
        out.append(
            f"- {', '.join(concluded)}: under `grading` because `layer_analysis.py` does not know "
            "the yes/no rule of DEC-067. The values are right, the conclusion is not."
        )
    return out


def table(first: str, names: Sequence[str], columns: Sequence[Sequence[Line]]) -> list[str]:
    head = [first, *names, "What it means"]
    out = ["", f"| {' | '.join(head)} |", "|---" * len(head) + "|"]
    for lines in zip(*columns, strict=True):
        cells = [lines[0][0], *(cell for _, cell, _ in lines), lines[0][2]]
        out.append(f"| {' | '.join(cells)} |")
    return out


def render(runs: Sequence[Mapping[str, Any]]) -> str:
    metas = [run["meta"] for run in runs]
    for key in SAME:
        if len({meta[key] for meta in metas}) > 1:
            raise SystemExit(f"these runs do not go side by side: they differ in {key}")
    first, names = metas[0], [meta["run"] for meta in metas]
    found = [search(run["rows"]) for run in runs]
    out = [
        f"# RAG scorecard: {first['set']}",
        "",
        "Written by `scripts/eval/scorecard.py` from saved results. Do not edit by hand.",
        "",
        f"> **Not today's `main`.** This is the saved trace of {first['measured_on']}, commit "
        f"`{first['commit']}`. The scores of `main` are NOT_VERIFIED.",
    ]
    for meta in metas:
        if meta["to_read"]:
            out += [
                "",
                f"> **Not for choosing a configuration (DEC-067):** `{meta['run']}` has "
                f"{meta['to_read']} answers that a person still has to read.",
            ]
    for name, run, lines in zip(names, runs, found, strict=True):
        out += ["", f"## In short: {name}", "", *in_short(run, lines)]
    out += ["", "## Answers"]
    out += table("Metric", names, [answers(run["graded"]) for run in runs])
    out += ["", "## Where the failed questions fail", ""]
    out += ["Each question counts once, at the first layer that failed."]
    failed = [failures(run["layers"]) for run in runs]
    out += table(
        "Layer",
        names,
        [[(f"`{k}`", _of(n, sum(f.values())), LAYERS[k]) for k, n in f.items()] for f in failed],
    )
    for name, run in zip(names, runs, strict=True):
        out += ["", f"Notes on {name}:", "", *notes(run)]
    out += ["", "## Search", ""]
    out += [
        f"The {len(runs[0]['rows'])} questions with a value to find, after the version filter. In "
        f"brackets: 95% bootstrap over questions, seed {rs.SEED}."
    ]
    out += table("Metric", names, found)
    out += ["", "## What was measured", ""]
    out += [f"| | {' | '.join(names)} |", "|---" * (len(names) + 1) + "|"]
    for key, label in DESCRIBES.items():
        out.append(f"| {label} | {' | '.join(str(meta[key]) for meta in metas)} |")
    out += [
        "",
        "## Limits",
        "",
        "- A development set: EAKA is tuned on it, so new questions may do worse.",
        "- 0 out of a few questions is no proof, only no case among them.",
        "- Not to be compared with numbers of another commit, day or grading rule. The script "
        "refuses to put them on one page.",
    ]
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("meta", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, help="write the page here instead of printing it")
    args = parser.parse_args(argv)
    page = render([load(path) for path in args.meta])
    if args.out:
        args.out.write_text(page, encoding="utf-8", newline="\n")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(page, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
