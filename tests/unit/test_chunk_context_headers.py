"""Phase C: RAG_CHUNK_CONTEXT_HEADER_ENABLED, off by default. Invented documents only."""

from __future__ import annotations

from app.core.config import Settings
from app.document_processing.chunk_headers import chunk_embedding_texts
from app.document_processing.chunking.models import TextChunk


def _chunk(index: int, text: str, *, kind: str = "TEXT", parent: int | None = None) -> TextChunk:
    return TextChunk(
        chunk_index=index, text=text, token_count=1, character_count=len(text),
        page_numbers=(1,), start_page=1, end_page=1, overlap_token_count=0,
        content_sha256=f"{index:064x}", kind=kind, parent_index=parent,
        search_text=text if kind != "TEXT" else None,
    )  # fmt: skip


CHUNKS = (
    _chunk(0, "Điều 3. Gửi xe\nXe máy gửi ở tầng hầm B.\n4.2. Phí gửi xe\nXe máy 120.000 đồng."),
    _chunk(1, "tháng; ô tô 1.500.000 đồng mỗi tháng.\n1. xe đạp miễn phí"),
    _chunk(2, "Chương II Nghỉ phép\nNghỉ phép năm 12 ngày."),
    _chunk(3, "Xe máy | 120.000", kind="TABLE_ROW", parent=0),
)


def test_the_flag_is_off_by_default() -> None:
    assert not Settings.model_fields["rag_chunk_context_header_enabled"].default


def test_each_chunk_is_embedded_under_its_document_and_section() -> None:
    texts = chunk_embedding_texts(CHUNKS, title="Quy định gửi xe", document_code="QD-01")
    # a chunk that opens with a heading takes it; one that does not, the last heading before it
    assert texts[0] == f"QD-01 | Quy định gửi xe | Điều 3. Gửi xe\n{CHUNKS[0].text}"
    assert texts[1].startswith("QD-01 | Quy định gửi xe | 4.2. Phí gửi xe\n")  # not "1. xe đạp"
    assert texts[2].startswith("QD-01 | Quy định gửi xe | Chương II Nghỉ phép\n")
    assert texts[3].startswith("QD-01 | Quy định gửi xe | Điều 3. Gửi xe\n")  # its parent's
    assert all(text.endswith(chunk.text) for text, chunk in zip(texts, CHUNKS, strict=True))


def test_a_document_without_a_code_or_headings_gets_its_title() -> None:
    texts = chunk_embedding_texts(
        (_chunk(0, "Nội dung chung."),), title="Sổ tay", document_code=None
    )
    assert texts == ("Sổ tay\nNội dung chung.",)
