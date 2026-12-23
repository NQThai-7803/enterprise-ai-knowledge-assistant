"""Contextual chunk headers (RAG_CHUNK_CONTEXT_HEADER_ENABLED, phase C, 2026-12-10).

The text embedded for a chunk starts with a line naming where it comes from: the document
code, its title and the section the chunk sits in. Only the embedding changes: the stored
chunk text, the prompt, the citations and the keyword search are unchanged.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.document_processing.chunking.models import TextChunk

# A section heading on its own line: "Điều 12. ...", "Chương II ...", "Mục 3 ...", "Phần I ...",
# or a section number ("4.", "4.3.", "4.3"), then a name that starts with a capital letter.
_HEADING = re.compile(
    r"^(?:(?:Điều|Chương|Mục|Phần)\s+[\dIVXLC]+[.:]?|\d+(?:\.\d+)*\.?)\s+(?P<name>\w[^\n]*)$",
    re.MULTILINE,
)
_MAX_HEADING = 80  # longer lines are sentences or list items, not headings


def chunk_embedding_texts(
    chunks: Sequence[TextChunk], *, title: str, document_code: str | None
) -> tuple[str, ...]:
    """Each chunk's text with its header line, in the chunks' order. A TEXT chunk's section is
    its first line when that is a heading, else the last heading before it; a TABLE_ROW chunk
    takes its parent TEXT chunk's section."""
    sections: dict[int, str] = {}
    last = ""
    for chunk in chunks:
        if chunk.kind != "TEXT":
            continue
        headings = _headings(chunk.text)
        first_line = chunk.text.lstrip().split("\n", 1)[0].strip()
        sections[chunk.chunk_index] = first_line if headings[:1] == [first_line] else last
        last = headings[-1] if headings else last
    texts = []
    for chunk in chunks:
        index = chunk.chunk_index if chunk.kind == "TEXT" else chunk.parent_index
        section = sections.get(index, "") if index is not None else ""
        parts = [part for part in (document_code, title, section) if part and part.strip()]
        texts.append(
            f"{' | '.join(p.strip() for p in parts)}\n{chunk.text}" if parts else chunk.text
        )
    return tuple(texts)


def _headings(text: str) -> list[str]:
    return [
        m.group(0).strip()
        for m in _HEADING.finditer(text)
        if len(m.group(0)) <= _MAX_HEADING and m["name"][0].isupper()
    ]
