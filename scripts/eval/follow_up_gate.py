"""DEC-063 offline gate: the follow-up resolver with RAG_FOLLOW_UP_STRICT_CUES_ENABLED off and on.

usage: python scripts/eval/follow_up_gate.py [--dev <set.yaml>...] [--sessions <sessions.yaml>]

Gate 1, the single-question dev sets (each item is asked in a session of its own, as the eval
runners do): every question must resolve identically with the flag on. Also printed, as
information: each question asked right after the item before it in the same set.

Gate 2, two-question sessions written by the test team (outside the repository):

  sessions:
    - id: S001
      kind: unrelated        # or follow_up
      turns: ["first question", "second question"]   # the last turn is the one resolved

The team's own format is read too: ``type: independent`` for ``kind: unrelated``, and each turn a
mapping with its ``question`` (other keys, ``rewritten`` among them, are not read).

With the flag on, at least 95% of the unrelated last turns must stay as typed, and no fewer
follow-ups may be recognised than with it off. No LLM, no database. Prints counts and IDs only.
Exit 0 when every gate that ran passes, 1 when one fails, 2 when there is nothing to check.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.chat.follow_up_resolver import resolve_conversation_question  # noqa: E402
from app.models import ChatMessageRole  # noqa: E402

DEV_SETS = (
    "answer_relevance_dev_v1",
    "compound_partial_dev_v1",
    "false_refusal_dev_v1",
    "false_refusal_dev_v2",
    "natural_dev_v1",
    "rbac_dev_v1",
    "repro_hv4_dev_v1",
)  # the eighth, corpus v3 dev, is private: pass it with --dev
UNRELATED_KEPT = 0.95


def _questions(node: Any) -> Iterator[tuple[str, str]]:
    if isinstance(node, dict):
        if isinstance(node.get("question"), str):
            yield str(node.get("id") or "?"), node["question"]
            return
        for value in node.values():
            yield from _questions(value)
    elif isinstance(node, list):
        for value in node:
            yield from _questions(value)


def _resolve(turns: Sequence[str], strict: bool) -> Any:
    history = [
        SimpleNamespace(id=uuid4(), role=ChatMessageRole.USER, content=turn) for turn in turns[:-1]
    ]
    return resolve_conversation_question(turns[-1], messages=history, strict_cues=strict)


def dev_gate(path: Path) -> tuple[bool, dict[str, Any]]:
    items = list(_questions(yaml.safe_load(path.read_text(encoding="utf-8"))))
    alone = [i for i, q in items if _resolve([q], False) != _resolve([q], True)]
    after = [
        ident
        for (_, before), (ident, question) in zip(items, items[1:], strict=False)
        if _resolve([before, question], False).standalone_question
        != _resolve([before, question], True).standalone_question
    ]
    return not alone, {"items": len(items), "alone_differs": alone, "after_previous_differs": after}


def _session(raw: dict[str, Any]) -> dict[str, Any]:
    kind = raw.get("kind") or {"independent": "unrelated"}.get(raw.get("type"), raw.get("type"))
    turns = [t["question"] if isinstance(t, dict) else t for t in raw["turns"]]
    return {"id": raw["id"], "kind": kind, "turns": turns}


def session_gate(sessions: Sequence[dict[str, Any]]) -> tuple[bool, dict[str, Any]]:
    sessions = [_session(s) for s in sessions]
    unrelated = [s for s in sessions if s["kind"] == "unrelated"]
    follow_ups = [s for s in sessions if s["kind"] == "follow_up"]
    if len(unrelated) + len(follow_ups) != len(sessions) or not unrelated or not follow_ups:
        raise SystemExit("every session needs kind unrelated or follow_up, and both kinds needed")

    def changed(session: dict[str, Any], strict: bool) -> bool:
        return _resolve(session["turns"], strict).standalone_question != session["turns"][-1]

    def recognised(strict: bool) -> list[str]:
        return [s["id"] for s in follow_ups if _resolve(s["turns"], strict).context_dependent]

    report = {
        "unrelated": len(unrelated),
        "unrelated_changed_off": [s["id"] for s in unrelated if changed(s, False)],
        "unrelated_changed_on": [s["id"] for s in unrelated if changed(s, True)],
        "follow_ups": len(follow_ups),
        "recognised_off": recognised(False),
        "recognised_on": recognised(True),
    }
    kept = 1 - len(report["unrelated_changed_on"]) / len(unrelated)
    report["unrelated_kept_on"] = round(kept, 3)
    passed = kept >= UNRELATED_KEPT and len(recognised(True)) >= len(recognised(False))
    return passed, report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--dev", type=Path, nargs="*", help="dev sets (default: the 7 public ones)")
    parser.add_argument("--sessions", type=Path, help="the test team's two-question sessions")
    args = parser.parse_args(argv)
    dev = args.dev if args.dev is not None else []
    dev = [*(ROOT / f"tests/acceptance/{name}.yaml" for name in DEV_SETS), *dev]
    results = []
    for path in dev:
        passed, report = dev_gate(path)
        results.append(passed)
        print(f"gate 1 {'PASS' if passed else 'FAIL'} {path.stem}: {report}")
    if args.sessions:
        data = yaml.safe_load(args.sessions.read_text(encoding="utf-8"))
        passed, report = session_gate(data["sessions"])
        results.append(passed)
        print(f"gate 2 {'PASS' if passed else 'FAIL'}: {report}")
    if not results:
        return 2
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
