"""Simple mode, RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED: what an accepted answer leaves out,
found without the LLM, named in a hint for one more draft (generation layer, 2026-12-10).

Each gap is general and read only from the question, the answer and the prompt's sources:
- verdict: a yes/no question whose answer does not open with a verdict word;
- quantity: a part asking "bao nhiêu" / "mấy" / "bao lâu" / ... and an answer with no number
  that does not name any part as unverified;
- unverified: the answer names a part as not in the sources, and a source holds two or more
  of that sentence's content words;
- same sentence: a value the answer states (a number with its unit, a time, a bound) sits in a
  source sentence that states other values of the same kind the answer leaves out.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.citations.models import PromptSource
from app.retrieval.question_analysis import analyze_question, fold_text
from app.retrieval.subclaims import information_need_queries

_MARKER = re.compile(r"\s*\[SOURCE_\d+\]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_VERDICT_STARTS = ("co", "khong", "duoc", "phai", "chua", "dung", "yes", "no")
# "mấy" is read with its diacritics: folded it is also "máy" (machine).
_QUANTITY_FOLDED = ("bao nhieu", "bao lau", "toi da", "toi thieu", "ty le", "phan tram",
                    "khi nao", "luc nao", "how many", "how much", "how long")  # fmt: skip
_QUANTITY_EXACT = re.compile(r"\bmấy\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(khong|chua|not)\b")  # folded "nó" is "no"
_UNVERIFIED = ("xac minh", "verified")
_NOT_IN_SOURCES = (("tai lieu", "nguon", "source", "document"), ("neu", "de cap", "thong tin",
                   "stated", "mention"))  # fmt: skip
# The words of an "unverified" sentence that are not its topic.
_BOILERPLATE = frozenset({
    "chua", "khong", "xac", "minh", "duoc", "tu", "tai", "lieu", "ban", "phep", "truy", "cap",
    "co", "neu", "trong", "ve", "cu", "the", "nao", "nguon", "de", "thong", "tin", "la", "cua",
    "cho", "va", "hoac", "thi", "nay", "do", "mot", "cac", "nhung", "theo", "phai", "could",
    "not", "be", "verified", "from", "documents", "you", "can", "access", "source", "stated",
    "mentioned", "in", "of", "to", "and", "or", "an", "is", "are",
})  # fmt: skip
_TIME = r"\d{1,2}:\d{2}"
_UNIT = r"%|ngày|tháng|năm|tuần|giờ|phút|đồng|đ|người|lần"
_VALUE = re.compile(
    rf"(?P<time>{_TIME})"
    rf"|(?P<number>\d+(?:[.,]\d+)*)\s*(?P<unit>{_UNIT})(?!\w)"
    # a bound only on a number with no unit ("dưới 2"): "tối đa 90 ngày" is the value "90 ngày"
    r"|(?P<bound>(?:trên|dưới|từ|tối đa|tối thiểu|không quá|ít nhất)\s+\d+(?:,\d+)?)"
    rf"(?!\d|[:.,]\d|\s*(?:{_UNIT})(?!\w))",
    re.IGNORECASE,
)
# A question that also asks what, who, which, how many... is not answered by a verdict first.
_WH_FOLDED = re.compile(r"\b(bao nhieu|bao lau|ai|gi|nao|dau|sao|what|who|which|when|how)\b")
_MAX_SHOWN = 6


def completeness_gaps(
    *, question: str, answer: str, sources: Sequence[PromptSource]
) -> tuple[str, ...]:
    """The hints for one more draft, empty when no gap is found."""
    text = _MARKER.sub("", answer)
    sentences = [s.strip() for s in _SENTENCE.split(text) if s.strip()]
    unverified = [s for s in sentences if _names_a_gap(s)]
    hints: list[str] = []
    if _asks_only_yes_no(question) and not _opens_with_verdict(sentences, unverified):
        hints.append(
            'The question asks yes or no: begin the answer with "Có" or "Không" ("Yes" or "No" '
            "for an English question) as the sources say, then the condition."
        )
    if not unverified and not re.search(r"\d", text):
        for need in information_need_queries(question) or (question,):
            if _QUANTITY_EXACT.search(need) or any(c in fold_text(need) for c in _QUANTITY_FOLDED):
                hints.append(
                    f'The question asks for a number or a time ("{need.strip()}") and the '
                    "answer gives none: give it from the sources with its marker, or name that "
                    "part as not verified."
                )
                break
    for sentence in unverified:
        topic = _content_words(sentence)
        for source in sources:
            shared = sorted(topic & _content_words(source.text))
            if len(shared) >= 2:
                hints.append(
                    f'The answer says this is not in the sources: "{sentence}". '
                    f"{source.marker} mentions {', '.join(shared[:4])}: if it answers that "
                    "part, answer it with that marker; if not, keep that sentence."
                )
                break
    hints.extend(_left_out_values(text, sources))
    return tuple(hints)


def takes_retry(*, first: str, retry: str, sources: Sequence[PromptSource]) -> bool:
    """A later draft is taken only if it still states every number the first one stated, and
    every number it adds is written in a source: the claim check lets some numbers through
    that no source states (a bound read as met), so a new one must be quoted."""
    before, after = _numbers(first), _numbers(retry)
    quoted = set().union(*(_numbers(source.text) for source in sources))
    return before <= after and after - before <= quoted


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,:]\d+)*", _MARKER.sub("", text)))


def _names_a_gap(sentence: str) -> bool:
    folded = fold_text(sentence)
    if any(cue in folded for cue in _UNVERIFIED):
        return True
    where, what = _NOT_IN_SOURCES
    return bool(
        _NEGATION.search(folded)
        and any(w in folded for w in where)
        and any(w in folded for w in what)
    )


def _asks_only_yes_no(question: str) -> bool:
    return (
        analyze_question(question).is_yes_no
        and len(information_need_queries(question)) < 2
        and not _WH_FOLDED.search(fold_text(question))
        and not _QUANTITY_EXACT.search(question)
    )


def _opens_with_verdict(sentences: Sequence[str], unverified: Sequence[str]) -> bool:
    claims = [s for s in sentences if s not in unverified]
    if not claims:
        return True  # nothing answered: not this check's gap
    first = re.findall(r"\w+", fold_text(claims[0]))
    return bool(first) and first[0] in _VERDICT_STARTS


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", fold_text(text)) if w not in _BOILERPLATE and len(w) > 1}


def _values(text: str) -> list[tuple[str, str]]:
    """(kind, value as written): kind is "time", the unit in lower case, or "bound"."""
    found = []
    for match in _VALUE.finditer(text):
        if match["time"]:
            found.append(("time", match["time"]))
        elif match["number"]:
            found.append((match["unit"].lower(), match.group(0)))
        else:
            found.append(("bound", match["bound"]))
    return found


def _key(value: str) -> str:
    return " ".join(fold_text(value).split())


def _left_out_values(answer: str, sources: Sequence[PromptSource]) -> list[str]:
    stated = {(kind, _key(value)) for kind, value in _values(answer)}
    if not stated:
        return []
    hints = []
    for source in sources:
        left_out: dict[str, None] = {}
        anchors: dict[str, None] = {}
        for sentence in _SENTENCE.split(source.text):
            values = _values(sentence)
            keys = {(kind, _key(value)) for kind, value in values}
            here = keys & stated
            if not here:
                continue
            kinds = {kind for kind, _ in here}
            for kind, value in values:
                if kind in kinds and (kind, _key(value)) not in stated:
                    left_out[value] = None
            anchors.update(
                dict.fromkeys(value for kind, value in values if (kind, _key(value)) in here)
            )
        if left_out:
            hints.append(
                f"{source.marker} states, in the same sentence as {', '.join(list(anchors)[:3])}: "
                f"{', '.join(list(left_out)[:_MAX_SHOWN])}. Include each one the question asks "
                "about, with that marker."
            )
    return hints
