"""T10 (DEC-064): after a refusal, up to four sections of the retrieved chunks that the user may
ask about instead (docs/design/clarifying-questions.md). The chunks are the ones retrieval
already returned, after the permission filter; there is no new search and no LLM call."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.document_processing.chunk_headers import _HEADING, _headings
from app.retrieval.models import HybridRetrievalHit

MAX_CHUNKS = 20
MAX_SUGGESTIONS = 4
MIN_SUGGESTIONS = 2
MAX_LABEL_CHARACTERS = 80  # a heading is untrusted document text, shown as plain text
FORM_HEADING_DOCUMENTS = 3  # a heading in this many documents is a form one ("Phạm vi áp dụng")


def clarify_suggestions(
    hits: Sequence[HybridRetrievalHit], *, question: str
) -> tuple[dict[str, str], ...]:
    """One option per document and section, in retrieval order: the first heading of each chunk
    without its number. Empty when fewer than two remain."""
    firsts: list[tuple[HybridRetrievalHit, str]] = []
    for hit in hits[:MAX_CHUNKS]:
        headings = _headings(hit.text)
        if headings:
            name = " ".join(_HEADING.match(headings[0])["name"].split())
            firsts.append((hit, name[:MAX_LABEL_CHARACTERS]))
    documents = Counter(
        name for name, _ in {(name.casefold(), hit.document_id) for hit, name in firsts}
    )
    asked = question.strip().rstrip("?.!").strip()
    options: dict[tuple[object, str], dict[str, str]] = {}
    for hit, name in firsts:
        key = (hit.document_id, name.casefold())
        if key in options or documents[name.casefold()] >= FORM_HEADING_DOCUMENTS:
            continue
        options[key] = {
            "label": name,
            "document_id": str(hit.document_id),
            "document_title": hit.document_title,
            "question": f"{asked}: {name}",
        }
        if len(options) == MAX_SUGGESTIONS:
            break
    return tuple(options.values()) if len(options) >= MIN_SUGGESTIONS else ()
