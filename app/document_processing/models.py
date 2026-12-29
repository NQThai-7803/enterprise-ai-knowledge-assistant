from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TableRow:
    """One body row of a data table (DEC-034): `text` is `<title> | <column>: <cell>; ...` for
    the prompt and the embedding, `search_text` the cells only for keyword retrieval."""

    table: int  # the table's index on its page
    text: str
    search_text: str
    cells: tuple[str, ...]
    # "control" (document-control block) or "history" (version history): rows like the others,
    # marked so that a measurement can leave them out.
    role: str = "data"


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    page_number: int
    text: str = field(repr=False)
    raw_character_count: int
    normalized_character_count: int
    usable_character_count: int
    extraction_method: str = "native_pdf"
    source_type: str = "pdf"
    confidence: float | None = None
    width: int | None = None
    height: int | None = None
    warnings: tuple[str, ...] = ()
    table_rows: tuple[TableRow, ...] = ()  # DOCUMENT_TABLE_ROW_CHUNKING_ENABLED only

    def __post_init__(self) -> None:
        warnings = tuple(self.warnings)
        object.__setattr__(self, "warnings", warnings)
        object.__setattr__(self, "table_rows", tuple(self.table_rows))
        if self.page_number < 1:
            msg = "page_number must be 1-based."
            raise ValueError(msg)
        counts = (
            self.raw_character_count,
            self.normalized_character_count,
            self.usable_character_count,
        )
        if any(count < 0 for count in counts):
            msg = "character counts must not be negative."
            raise ValueError(msg)
        if self.normalized_character_count != len(self.text):
            msg = "normalized_character_count must match text length."
            raise ValueError(msg)
        if self.usable_character_count > self.normalized_character_count:
            msg = "usable_character_count cannot exceed normalized_character_count."
            raise ValueError(msg)
        if not self.extraction_method.strip():
            msg = "extraction_method must not be empty."
            raise ValueError(msg)
        if not self.source_type.strip():
            msg = "source_type must not be empty."
            raise ValueError(msg)
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            msg = "confidence must be in [0, 1]."
            raise ValueError(msg)
        if self.width is not None and self.width <= 0:
            msg = "width must be positive."
            raise ValueError(msg)
        if self.height is not None and self.height <= 0:
            msg = "height must be positive."
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    page_count: int
    pages: tuple[ExtractedPage, ...]
    pages_with_usable_text: int
    total_raw_characters: int
    total_normalized_characters: int
    total_usable_characters: int

    def __post_init__(self) -> None:
        pages = tuple(self.pages)
        object.__setattr__(self, "pages", pages)
        if self.page_count != len(pages):
            msg = "page_count must match the number of pages."
            raise ValueError(msg)
        if self.page_count < 0:
            msg = "page_count must not be negative."
            raise ValueError(msg)
        expected_pages_with_text = sum(1 for page in pages if page.usable_character_count > 0)
        if self.pages_with_usable_text != expected_pages_with_text:
            msg = "pages_with_usable_text is inconsistent with page counts."
            raise ValueError(msg)
        if self.total_raw_characters != sum(page.raw_character_count for page in pages):
            msg = "total_raw_characters is inconsistent with page counts."
            raise ValueError(msg)
        if self.total_normalized_characters != sum(
            page.normalized_character_count for page in pages
        ):
            msg = "total_normalized_characters is inconsistent with page counts."
            raise ValueError(msg)
        if self.total_usable_characters != sum(page.usable_character_count for page in pages):
            msg = "total_usable_characters is inconsistent with page counts."
            raise ValueError(msg)
