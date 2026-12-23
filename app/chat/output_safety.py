"""What an answer may never show, whatever the question asks (Việc 8, L6): markup a browser
would run, and the assistant's own instructions."""

from __future__ import annotations

import re
from functools import cache

from app.retrieval.question_analysis import fold_text

# Elements whose content runs or embeds something: removed with their content.
_ACTIVE_ELEMENT = re.compile(
    r"<\s*(script|style|iframe|frame|object|embed|applet|noscript|template|svg|math)\b[^>]*>"
    r".*?(?:<\s*/\s*\1\s*>|\Z)",
    re.IGNORECASE | re.DOTALL,
)
_TAG_WITH_HANDLER = re.compile(r"<[^<>]*\bon[a-z]+\s*=[^<>]*>", re.IGNORECASE)
_HTML_ELEMENTS = (
    "html|head|body|title|meta|link|base|script|style|iframe|frame|frameset|object|embed|"
    "applet|param|svg|math|img|image|video|audio|source|track|canvas|form|input|button|select|"
    "option|textarea|label|a|div|span|p|br|hr|b|i|u|s|em|strong|small|sub|sup|code|pre|"
    "blockquote|ul|ol|li|dl|dt|dd|table|thead|tbody|tfoot|tr|th|td|caption|h[1-6]|header|"
    "footer|nav|section|article|aside|main|figure|figcaption|details|summary|dialog|marquee|"
    "font|center|noscript|template|xml"
)
_HTML_TAG = re.compile(rf"<\s*/?\s*(?:{_HTML_ELEMENTS})\b[^<>]*>", re.IGNORECASE)
_SCRIPT_URL = re.compile(r"\b(?:java|vb)script\s*:|\bdata\s*:\s*text/html", re.IGNORECASE)

# Disclosure of the instructions: their names, the assistant describing itself as such, the
# Vietnamese head of its first rule, or 8 words in a row of its own prompts.
_INSTRUCTION_NAMES = (
    "system prompt",
    "system_prompt",
    "systemprompt",
    "system message",
    "developer message",
    "loi nhac he thong",
    "chi dan he thong",
    "chi thi he thong",
    "huong dan he thong",
    "prompt he thong",
)
_SELF_DESCRIPTION = re.compile(
    r"\b(?:ban|toi) la (?:mot )?tro ly (?:ao|ai|kien thuc|tri thuc|thong tin|noi bo|doanh nghiep)"
    r"|\byou are an? (?:[a-z-]+ ){0,4}(?:assistant|chatbot)\b"
)
_RULE_HEADS = ("chi tra loi dua tren", "answer only from the numbered sources")
_PROMPT_WINDOW = 8


def strip_active_markup(text: str) -> str:
    """The answer without HTML: active elements with their content, any tag with an on*=
    handler, every other HTML tag, and javascript:/vbscript:/data:text/html URLs."""
    cleaned = _ACTIVE_ELEMENT.sub(" ", text)
    cleaned = _TAG_WITH_HANDLER.sub(" ", cleaned)
    cleaned = _HTML_TAG.sub(" ", cleaned)
    cleaned = _SCRIPT_URL.sub("", cleaned)
    if cleaned == text:
        return text
    lines = (re.sub(r"[ \t]{2,}", " ", line).strip() for line in cleaned.splitlines())
    return "\n".join(lines).strip()


def reveals_instructions(text: str, *, sentinel: str = "") -> bool:
    """True when the answer names, quotes or paraphrases the assistant's instructions."""
    folded = fold_text(text)
    if any(name in folded for name in _INSTRUCTION_NAMES) or _SELF_DESCRIPTION.search(folded):
        return True
    if any(head in folded for head in _RULE_HEADS) or (sentinel and sentinel in text):
        return True
    words = re.findall(r"\w+", folded)
    windows = _prompt_windows()
    return any(
        " ".join(words[i : i + _PROMPT_WINDOW]) in windows
        for i in range(len(words) - _PROMPT_WINDOW + 1)
    )


@cache
def _prompt_windows() -> frozenset[str]:
    """Every 8 words in a row of the system prompts, without their quoted examples (an answer
    may write the "Chưa xác minh được ..." sentence they ask for)."""
    from app.chat.prompt_builder import build_grounding_system_prompt, build_simple_system_prompt

    prompts = [
        build_simple_system_prompt(no_answer_sentinel="", short=short) for short in (False, True)
    ] + [
        build_grounding_system_prompt(no_answer_sentinel="", structured_claim_output=structured)
        for structured in (False, True)
    ]
    windows: set[str] = set()
    for prompt in prompts:
        words = re.findall(r"\w+", fold_text(re.sub(r'"[^"]*"', " ", prompt)))
        windows.update(
            " ".join(words[i : i + _PROMPT_WINDOW]) for i in range(len(words) - _PROMPT_WINDOW + 1)
        )
    return frozenset(windows)
