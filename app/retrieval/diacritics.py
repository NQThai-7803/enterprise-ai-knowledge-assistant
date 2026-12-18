"""T07: the diacritics of a Vietnamese question typed without them, from text the user may read.

"nghi phep bao nhieu ngay" is a different text from "nghỉ phép bao nhiêu ngày" to the embedding
model and to the LLM. The words a question asks about are mostly in the chunks its bare form
already finds by keyword, with their diacritics. So each bare word takes the form that fits best
between its neighbours in those chunks and in a short list of everyday phrases (a bigram model,
Viterbi). Only marks are added: the words, their order, numbers and case stay. A word seen
nowhere stays bare.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable

from app.retrieval.question_analysis import fold_text

_WORD = re.compile(r"\w+")
# Question words, pronouns and function words, in the phrases they are used in: they are common
# in questions and rare in policy text. Language only; nothing about any document.
# shortcut: a hand-written list, replace it with counts from a general corpus if one is added.
_EVERYDAY_PHRASES = (
    "bao nhiêu", "bao lâu", "bao giờ", "khi nào", "lúc nào", "thế nào", "như thế nào", "ra sao",
    "làm sao", "tại sao", "vì sao", "thì sao", "là gì", "làm gì", "cái gì", "những gì", "cần gì",
    "ở đâu", "là ai", "của ai", "mấy ngày", "mấy giờ", "mấy lần", "ngày nào", "loại nào",
    "tối đa", "tối thiểu", "có được", "được không", "có phải", "phải không", "đúng không",
    "hay không", "có không", "hay chưa", "có thể", "có cần", "cần phải", "phải làm", "không được",
    "tôi có", "tôi được", "tôi bị", "tôi muốn", "tôi cần", "tôi phải", "cho tôi", "của tôi",
    "mình có", "mình được", "mình bị", "mình muốn", "mình cần", "mình phải", "của mình",
    "em", "anh", "chị", "bạn", "xin hỏi", "cho hỏi", "cho biết", "nếu tôi", "nếu mình", "nếu",
    "thì có", "thì", "là", "và", "hoặc", "hay", "với", "của", "cho", "từ", "đến", "tới",
    "trong", "ngoài", "trên", "dưới", "trước khi", "sau khi", "trước", "sau", "khi", "để", "vào",
    "ra", "theo", "về", "bị", "do", "đã", "đang", "sẽ", "vẫn", "còn", "cũng", "chỉ", "mỗi",
    "các", "những", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười",
    "người", "một ngày", "một tháng", "một năm", "một tuần", "mỗi ngày", "mỗi tháng", "mỗi năm",
    "cả năm", "năm nay", "hôm nay", "bây giờ", "hiện tại", "này", "kia", "đó", "đây", "rồi",
    "mới", "cũ", "lại", "nữa", "nhất", "nhé", "ạ", "không", "chưa", "nào", "gì", "sao", "được",
)  # fmt: skip
_EVERYDAY_WEIGHT = 5.0
_MIN_VIETNAMESE_SHARE = 0.5


def restore_diacritics(question: str, texts: Iterable[str]) -> str:
    """The question with the diacritics its words have in the texts; unchanged when it has some
    already, or when too few of its words are Vietnamese (an English question)."""
    spans = [match.span() for match in _WORD.finditer(question)]
    if not spans or fold_text(question) != question.casefold():
        return question

    words: Counter[str] = Counter()
    pairs: Counter[tuple[str, str]] = Counter()
    weighted = [(text, 1.0) for text in texts]
    weighted += [(phrase, _EVERYDAY_WEIGHT) for phrase in _EVERYDAY_PHRASES]
    for text, weight in weighted:
        found = _WORD.findall(unicodedata.normalize("NFC", text).casefold())
        for word in found:
            words[word] += weight
        for pair in zip(found, found[1:], strict=False):
            pairs[pair] += weight
    forms: defaultdict[str, list[str]] = defaultdict(list)
    for word in words:
        if len(bare := fold_text(word)) == len(word):
            forms[bare].append(word)

    typed = [question[start:end].casefold() for start, end in spans]
    marked = sum(any(form != word for form in forms.get(word, ())) for word in typed)
    if marked < _MIN_VIETNAMESE_SHARE * len(typed):
        return question

    total = sum(words.values())

    def cost(before: str | None, word: str) -> float:
        alone = 0.15 * (words[word] + 0.1) / total
        after = 0.85 * pairs[before, word] / words[before] if words.get(before) else 0.0
        return -math.log(alone + after)

    best: dict[str | None, tuple[float, tuple[str, ...]]] = {None: (0.0, ())}
    for word in typed:
        best = {
            form: min(
                (spent + cost(before, form), (*path, form))
                for before, (spent, path) in best.items()
            )
            for form in forms.get(word) or [word]
        }
    chosen = min(best.values())[1]

    restored, last = [], 0
    for (start, end), form in zip(spans, chosen, strict=True):
        restored.append(question[last:start])
        restored += [
            mark.upper() if letter.isupper() else mark
            for letter, mark in zip(question[start:end], form, strict=True)
        ]
        last = end
    return "".join(restored) + question[last:]
