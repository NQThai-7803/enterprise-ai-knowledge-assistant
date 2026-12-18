"""T23: a citation shows the page its evidence is on, not the first page of its chunk.
Invented documents only."""

from __future__ import annotations

import asyncio

import pytest

from app.citations.evidence import evidence_page
from app.citations.registry import build_prompt_source_registry
from app.core.config import Settings
from app.document_processing.chunking.page_aware_chunker import PageAwareTokenChunker
from app.document_processing.tokenization import TiktokenTokenCounter
from app.repositories.citation_source_repository import _page_texts
from app.services.citation_validation_service import CitationValidationService
from tests.unit.test_citation_mapping import item
from tests.unit.test_citation_validation_service import (
    FakeSessionProvider,
    FakeSourceRepository,
    user,
)
from tests.unit.test_page_aware_chunker import make_chunker, make_extraction

COVER = "Công ty Thử Nghiệm\n\nQuy định mượn thiết bị trình chiếu\n\nMã tài liệu: TN-01"
RULES = (
    "Nhân viên đăng ký mượn máy chiếu trước 2 ngày làm việc.\n\n"
    "Trưởng nhóm hành chính giữ chìa khóa kho thiết bị."
)


def parts(chunk) -> tuple[tuple[int, str], ...]:
    return _page_texts(chunk.text, chunk.page_numbers, chunk.page_offsets)


def test_each_page_part_holds_its_own_text() -> None:
    chunk = (
        make_chunker(target=400, max_tokens=500)
        .chunk(make_extraction((1, COVER), (2, RULES)))
        .chunks[0]
    )

    assert chunk.page_numbers == (1, 2)
    assert dict(parts(chunk)) == {1: COVER + "\n\n", 2: RULES}


@pytest.mark.parametrize("overlap", [5, 30, 60])
def test_overlap_from_the_page_before_keeps_its_page(overlap: int) -> None:
    pages = {n: f"Trang {n} " + " ".join(f"p{n}w{i}" for i in range(12)) for n in range(1, 7)}
    result = make_chunker(target=90, max_tokens=130, overlap=overlap).chunk(
        make_extraction(*pages.items())
    )

    assert any(len(chunk.page_numbers) > 1 for chunk in result.chunks)
    for chunk in result.chunks:
        assert "".join(text for _, text in parts(chunk)) == chunk.text
        for page, text in parts(chunk):
            assert all(f"p{other}w" not in text for other in pages if other != page)


def test_real_tokenizer_overlap_keeps_its_page() -> None:
    chunker = PageAwareTokenChunker(
        token_counter=TiktokenTokenCounter("cl100k_base"),
        target_tokens=60,
        max_tokens=90,
        overlap_tokens=25,
        min_tokens=0,
    )
    first = " ".join(f"Điều {i} nói về việc nghỉ giữa ca." for i in range(5))
    second = " ".join(f"Khoản {i} nói về việc gửi xe máy." for i in range(5))
    result = chunker.chunk(make_extraction((3, first), (4, second)))

    spanning = [chunk for chunk in result.chunks if chunk.page_numbers == (3, 4)]
    assert spanning
    for chunk in spanning:
        by_page = dict(parts(chunk))
        assert "gửi xe" not in by_page[3]
        assert "giữa ca" not in by_page[4]


def test_page_of_the_claim_not_of_the_chunk() -> None:
    page_texts = ((1, COVER), (2, RULES))

    def page(answer: str) -> int | None:
        return evidence_page(answer=answer, marker="[SOURCE_1]", page_texts=page_texts)

    assert page("Phải đăng ký mượn máy chiếu trước 2 ngày làm việc [SOURCE_1].") == 2
    assert page("Đây là quy định mượn thiết bị trình chiếu, mã tài liệu TN-01 [SOURCE_1].") == 1
    assert page("Xin chào [SOURCE_1].") is None
    assert evidence_page(answer="A [SOURCE_1].", marker="[SOURCE_1]", page_texts=()) is None


@pytest.mark.parametrize(("offsets", "page"), [((0, len(COVER) + 2), 2), (None, 1)])
def test_citation_page_number(offsets: tuple[int, ...] | None, page: int) -> None:
    """Chunks stored before the offsets existed keep the chunk's first page."""
    from app.chat.models import SelectedContextItem
    from app.repositories.citation_source_repository import PermittedCitationSourceRow

    text = f"{COVER}\n\n{RULES}"
    source: SelectedContextItem = item(1, text=text)
    object.__setattr__(source, "page_numbers", (1, 2))
    object.__setattr__(source, "end_page", 2)
    row = PermittedCitationSourceRow(
        chunk_id=source.chunk_id,
        document_id=source.document_id,
        document_title="Quy định mượn thiết bị",
        page_texts=_page_texts(text, (1, 2), offsets),
    )
    service = CitationValidationService(
        settings=Settings(_env_file=None),
        session_provider=FakeSessionProvider(),
        source_repository=FakeSourceRepository((row,)),
    )
    validated = asyncio.run(
        service.validate_and_map(
            answer="Trưởng nhóm hành chính giữ chìa khóa kho thiết bị [SOURCE_1].",
            source_registry=build_prompt_source_registry(context_items=(source,), max_sources=8),
            current_user=user(),
        )
    )

    assert validated.citations[0].page_number == page
