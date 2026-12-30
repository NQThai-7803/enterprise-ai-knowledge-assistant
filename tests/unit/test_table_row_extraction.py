"""Table rows as extra units (DOCUMENT_TABLE_ROW_CHUNKING_ENABLED, DEC-034), on made-up PDFs."""

from __future__ import annotations

import pymupdf
import pytest

from app.core.config import Settings
from app.document_processing.chunking.page_aware_chunker import PageAwareTokenChunker
from app.document_processing.errors import PDFExtractionError, PDFExtractionFailureCode
from app.document_processing.extraction_router import create_extraction_router
from app.document_processing.extractors.pymupdf_extractor import (
    PyMuPDFTextExtractor,
    create_pdf_text_extractor,
)
from app.document_processing.extractors.table_rows import table_role
from app.document_processing.tokenization.tiktoken_counter import TiktokenTokenCounter

ROW = 22.0


def _table(
    page: pymupdf.Page,
    top: float,
    widths: list[float],
    rows: list[list[str | None]],
    *,
    bold_header: bool = True,
    merge_down: set[tuple[int, int]] = frozenset(),
    merge_right: set[tuple[int, int]] = frozenset(),
    height: float = ROW,
) -> float:
    """Draw a ruled table; (r, c) in merge_down joins cell r,c with the cell below, in merge_right
    with the cell to its right (no rule between them). Returns the bottom of the table."""
    left = 50.0
    xs = [left]
    for width in widths:
        xs.append(xs[-1] + width)
    bottom = top + height * len(rows)
    for r in range(len(rows) + 1):  # horizontal rules, cut where a cell merges down
        y = top + r * height
        for c in range(len(widths)):
            if r == 0 or r == len(rows) or (r - 1, c) not in merge_down:
                page.draw_line((xs[c], y), (xs[c + 1], y))
    for c in range(len(widths) + 1):  # vertical rules, cut where a cell merges right
        for r in range(len(rows)):
            if c == 0 or c == len(widths) or (r, c - 1) not in merge_right:
                page.draw_line((xs[c], top + r * height), (xs[c], top + (r + 1) * height))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            if text:
                name = "hebo" if r == 0 and bold_header else "helv"
                page.insert_text(
                    (xs[c] + 3, top + r * height + 15), text, fontname=name, fontsize=9
                )
    return bottom


def _pdf(build) -> bytes:
    document = pymupdf.open()
    build(document)
    data = document.tobytes()
    document.close()
    return data


def _pages(data: bytes, table_rows: bool = True):
    extractor = PyMuPDFTextExtractor(max_pages=50, min_usable_characters=0, table_rows=table_rows)
    return extractor.extract(data).pages


def _rows(data: bytes, page: int = 0) -> list[str]:
    return [row.text for row in _pages(data)[page].table_rows]


def _chunker() -> PageAwareTokenChunker:
    return PageAwareTokenChunker(
        token_counter=TiktokenTokenCounter("cl100k_base"),
        target_tokens=120,
        max_tokens=160,
        overlap_tokens=20,
        min_tokens=10,
    )


HEADER = ["Plan", "Limit per year", "Main condition"]
BODY = [
    ["Inpatient", "150 million", "After probation"],
    ["Outpatient", "12 million", "At most 1.2 million per visit"],
    ["Dental", "3 million", "Basic care"],
]


def _benefits_page(document: pymupdf.Document) -> None:
    page = document.new_page()
    page.insert_text((50, 60), "Intro text before the table.", fontname="helv", fontsize=10)
    page.insert_text((50, 100), "2. Health insurance plan", fontname="hebo", fontsize=11)
    bottom = _table(page, 110, [120, 120, 220], [HEADER, *BODY])
    page.insert_text(
        (50, bottom + 30), "Closing text after the table.", fontname="helv", fontsize=10
    )


def test_the_page_text_is_the_same_with_the_flag() -> None:
    def build(document: pymupdf.Document) -> None:
        _benefits_page(document)
        page = document.new_page()
        page.insert_text((50, 60), "Plain policy text.", fontname="helv", fontsize=10)

    data = _pdf(build)
    on, off = _pages(data, table_rows=True), _pages(data, table_rows=False)
    assert [page.text for page in on] == [page.text for page in off]
    assert all(not page.table_rows for page in off)
    assert not on[1].table_rows


def test_each_row_carries_title_and_column_names_and_its_cells_as_keyword_text() -> None:
    rows = _pages(_pdf(_benefits_page))[0].table_rows
    assert [row.text for row in rows] == [
        "2. Health insurance plan | Plan: Inpatient; Limit per year: 150 million; "
        "Main condition: After probation",
        "2. Health insurance plan | Plan: Outpatient; Limit per year: 12 million; "
        "Main condition: At most 1.2 million per visit",
        "2. Health insurance plan | Plan: Dental; Limit per year: 3 million; "
        "Main condition: Basic care",
    ]
    assert rows[0].search_text == "Inpatient; 150 million; After probation"  # no labels
    assert {row.table for row in rows} == {0}


def test_a_two_column_table_with_a_header_gives_one_named_row_per_body_row() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "4. Parking", fontname="hebo", fontsize=11)
        _table(
            page, 110, [150, 200], [["Vehicle", "Fee"], ["Bicycle", "Free"], ["Car", "90 a day"]]
        )

    assert _rows(_pdf(build)) == [
        "4. Parking | Vehicle: Bicycle; Fee: Free",
        "4. Parking | Vehicle: Car; Fee: 90 a day",
    ]


def test_a_two_column_table_without_a_header_gives_label_and_value() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "5. Contacts", fontname="hebo", fontsize=11)
        rows = [["Reception", "ext. 100"], ["Canteen", "ext. 200"], ["Library", "ext. 300"]]
        _table(page, 110, [150, 200], rows, bold_header=False)

    assert _rows(_pdf(build)) == [
        "5. Contacts | Reception: ext. 100",
        "5. Contacts | Canteen: ext. 200",
        "5. Contacts | Library: ext. 300",
    ]


def test_a_table_with_one_body_row_gives_that_row() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "6. Lockers", fontname="hebo", fontsize=11)
        _table(page, 110, [120, 120, 200], [HEADER, BODY[0]])

    assert _rows(_pdf(build)) == [
        "6. Lockers | Plan: Inpatient; Limit per year: 150 million; Main condition: After probation"
    ]


def test_a_column_name_may_be_a_long_label() -> None:
    long_name = "Share of the yearly budget that a team may move without asking the board"
    assert 60 < len(long_name) <= 100

    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "7. Budget", fontname="hebo", fontsize=11)
        _table(page, 110, [120, 380], [["Team", long_name], ["Design", "5%"], ["Sales", "8%"]])

    assert _rows(_pdf(build)) == [
        f"7. Budget | Team: Design; {long_name}: 5%",
        f"7. Budget | Team: Sales; {long_name}: 8%",
    ]


def test_note_boxes_give_no_rows() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "8. Loans", fontname="hebo", fontsize=11)
        bottom = _table(page, 110, [120, 120, 220], [HEADER, *BODY])
        # a note as wide as the table, touching its last row, then a box of its own
        _table(page, bottom, [460], [["Note: made-up figures."]], bold_header=False)
        _table(page, 400, [460], [["Tip"], ["Ask the desk."], ["Bring a form."]])

    rows = _pages(_pdf(build))[0].table_rows
    assert [row.cells for row in rows] == [tuple(row) for row in BODY]


def test_a_table_of_contents_gives_no_rows() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "Table of contents", fontname="hebo", fontsize=11)
        rows = [["1", "Purpose"], ["2", "Working hours"], ["3", "Leave"]]
        _table(page, 110, [40, 300], rows, bold_header=False)
        rows = [["Part", "Content", "Page"], ["I", "Rules", "3"], ["II", "Hours", "4-6"]]
        _table(page, 300, [60, 300, 60], [*rows, ["A", "Forms", "12"]])

    assert _rows(_pdf(build)) == []


@pytest.mark.parametrize("rotated", [False, True])
def test_a_running_header_band_is_neither_a_table_nor_a_title(rotated: bool) -> None:
    def build(document: pymupdf.Document) -> None:
        source = pymupdf.open() if rotated else document
        for n in range(3):
            page = source.new_page()
            for x0, x1, text in ((60, 300, "MADE-UP LTD"), (300, 540, "STAFF PAPERS")):
                page.draw_rect((x0, 25, x1, 46), color=None, fill=(0.1, 0.2, 0.4))
                page.insert_text((x0 + 5, 40), text, fontname="hebo", fontsize=9)
            depth = 70 + 10 * n  # the chapter band under it changes from page to page
            for x0, x1, text in ((50, 300, f"0{n}"), (300, 550, f"CHAPTER {n}")):
                page.draw_rect((x0, 46, x1, depth), color=None, fill=(0.1, 0.6, 0.5))
                page.insert_text((x0 + 5, 60), text, fontname="hebo", fontsize=9)
            _table(page, depth + 15, [120, 120, 220], [HEADER, *BODY])
        for n in range(3 if rotated else 0):  # the same pages, stored lying on their side
            page = document.new_page(width=842, height=595)
            page.show_pdf_page(page.rect, source, n, rotate=90)
            page.set_rotation(90)

    for page in _pages(_pdf(build)):
        assert [row.cells for row in page.table_rows] == [tuple(row) for row in BODY]
        assert page.table_rows[0].text.startswith("Plan: Inpatient; ")


def test_a_table_continued_on_the_next_page_keeps_title_and_columns() -> None:
    def build(document: pymupdf.Document, repeat_header: bool) -> None:
        first = document.new_page()
        first.insert_text((50, 640), "3. Event support", fontname="hebo", fontsize=11)
        _table(first, 650, [150, 150, 150], [["Event", "Amount", "Papers"], *[
            [f"Event {n}", f"{n} million", "Form"] for n in range(1, 7)
        ]])  # fmt: skip
        second = document.new_page()
        rest = [[f"Event {n}", f"{n} million", "Form"] for n in range(7, 10)]
        if repeat_header:
            rest = [["Event", "Amount", "Papers"], *rest]
        _table(second, 60, [150, 150, 150], rest, bold_header=repeat_header)

    for repeat_header in (False, True):
        rows = _rows(_pdf(lambda document, r=repeat_header: build(document, r)), page=1)
        assert rows == [
            f"3. Event support | Event: Event {n}; Amount: {n} million; Papers: Form"
            for n in range(7, 10)
        ]


WINDOW = pymupdf.Rect(43, 57, 552, 790)


def _printed_from_html(document: pymupdf.Document, draw) -> None:
    """One long sheet cut into two pages, as an HTML-to-PDF printer does it: each page shows a
    window of the sheet over a white background, so a row that crosses the cut has a part on each
    page and its frame runs past the visible area. Rules and text outside the window repeat."""
    source = pymupdf.open()
    sheet = source.new_page(width=595, height=2 * WINDOW.height)
    draw(sheet, WINDOW.height)
    for n in range(2):
        page = document.new_page(width=595, height=842)
        page.draw_rect(WINDOW, color=None, fill=(1, 1, 1))
        page.draw_line((42, 36), (553, 36))
        page.draw_line((42, 804), (553, 804))
        page.insert_text((42, 32), "MADE-UP LTD", fontname="helv", fontsize=8)
        page.insert_text((500, 32), "INTERNAL", fontname="helv", fontsize=8)
        top = n * WINDOW.height
        clip = pymupdf.Rect(WINDOW.x0, top, WINDOW.x1, top + WINDOW.height)
        page.show_pdf_page(WINDOW, source, 0, clip=clip)
    source.close()


TRIPS = [[f"Zone {n}", f"{n}00 a night", f"Ask desk {n}\nand keep bill {n}"] for n in range(1, 6)]


def _trip_rows(numbers: list[int]) -> list[str]:
    return [
        f"9. Trips | Area: Zone {n}; Hotel: {n}00 a night; Proof: Ask desk {n} and keep bill {n}"
        for n in numbers
    ]


@pytest.mark.parametrize(
    ("into_row", "first_page", "second_page"),
    [
        (0.0, [1, 2, 3], [4, 5]),  # the page ends between rows 3 and 4: every row is whole
        (17.0, [1, 2], [4, 5]),  # ... in the middle of row 3: neither part becomes a row
    ],
)
def test_a_row_cut_by_the_page_break_gives_no_row(
    into_row: float, first_page: list[int], second_page: list[int]
) -> None:
    height = 34.0

    def draw(sheet: pymupdf.Page, cut: float) -> None:
        top = cut - (4 * height if not into_row else 3 * height + into_row)
        sheet.insert_text((50, 60), "Text above.", fontname="helv", fontsize=9)
        sheet.insert_text((50, top - 8), "9. Trips", fontname="hebo", fontsize=11)
        rows = [["Area", "Hotel", "Proof"], *TRIPS]
        bottom = _table(sheet, top, [120, 140, 230], rows, height=height)
        sheet.insert_text((50, bottom + 40), "Text below.", fontname="helv", fontsize=9)

    pages = _pages(_pdf(lambda document: _printed_from_html(document, draw)))
    assert [row.text for row in pages[0].table_rows] == _trip_rows(first_page)
    assert [row.text for row in pages[1].table_rows] == _trip_rows(second_page)


@pytest.mark.parametrize("repeat_header", [False, True])
def test_a_row_split_into_two_closed_rows_gives_no_row(repeat_header: bool) -> None:
    """A word processor closes both parts of the row: the second part starts with an empty cell."""

    def build(document: pymupdf.Document) -> None:
        header = ["Step", "Task", "Owner"]
        first = document.new_page()
        first.insert_text((50, 640), "10. Leaving", fontname="hebo", fontsize=11)
        rows = [["Notice", "Write a letter", "Staff"], ["Return", "Laptop, badge and", "Staff"]]
        _table(first, 650, [150, 150, 150], [header, *rows])
        rest = [["", "the spare keys", ""], ["Pay", "Final pay slip", "Payroll"]]
        rows = [header, *rest] if repeat_header else rest
        _table(document.new_page(), 60, [150, 150, 150], rows, bold_header=repeat_header)

    pages = _pages(_pdf(build))
    assert [row.text for row in pages[0].table_rows] == [
        "10. Leaving | Step: Notice; Task: Write a letter; Owner: Staff"
    ]
    assert [row.text for row in pages[1].table_rows] == [
        "10. Leaving | Step: Pay; Task: Final pay slip; Owner: Payroll"
    ]


def test_the_rest_of_a_contents_row_takes_no_row_from_the_table_above() -> None:
    def build(document: pymupdf.Document) -> None:
        first = document.new_page()
        first.insert_text((50, 90), "10. Leaving", fontname="hebo", fontsize=11)
        _table(first, 100, [150, 150], [["Step", "Owner"], ["Notice", "Staff"], ["Pay", "Desk"]])
        first.insert_text((50, 640), "Table of contents", fontname="hebo", fontsize=11)
        contents = [["Part", "Content", "Page"], ["I", "Rules", "3"], ["II", "Hours", "4"]]
        _table(first, 650, [60, 300, 60], contents)
        rest = [["", "and breaks", ""], ["III", "Leave", "6"]]
        _table(document.new_page(), 60, [60, 300, 60], rest, bold_header=False)

    pages = _pages(_pdf(build))
    assert [row.cells for row in pages[0].table_rows] == [("Notice", "Staff"), ("Pay", "Desk")]
    assert pages[1].table_rows == ()


def test_document_control_and_version_history_rows_are_marked() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        rows = [["Document code", "XX-01"], ["Version", "1.0"], ["Owner", "Team A"]]
        _table(page, 110, [150, 200], rows, bold_header=False)
        rows = [["Version", "Date", "Change"], ["1.0", "01/02/2030", "First issue"]]
        _table(page, 300, [100, 100, 200], rows)
        _table(page, 500, [120, 120, 220], [HEADER, *BODY])

    rows = _pages(_pdf(build))[0].table_rows
    assert [row.role for row in rows] == ["control"] * 3 + ["history"] + ["data"] * 3


@pytest.mark.parametrize(
    ("columns", "body", "role"),
    [
        (["", ""], [["Mã tài liệu", "XX-01"], ["Phiên bản / trạng thái", "1.0"]], "control"),
        (["", ""], [["Phiên bản ứng dụng", "4.2"], ["Hệ điều hành", "11"]], "data"),
        (["Phiên bản", "Ngày ban hành", "Nội dung"], [["1.0", "01/02/2030", "Mới"]], "history"),
        (["Mã tài liệu", "Phiên bản"], [["XX-01", "1.0"]], "data"),
    ],
)
def test_the_role_of_a_table_with_vietnamese_labels(
    columns: list[str], body: list[list[str]], role: str
) -> None:
    assert table_role(columns, body) == role


def test_a_table_on_a_rotated_page_keeps_its_rows() -> None:
    def build(document: pymupdf.Document) -> None:
        source = pymupdf.open()
        upright = source.new_page(width=842, height=595)
        upright.insert_text((50, 100), "11. Wide", fontname="hebo", fontsize=11)
        _table(upright, 110, [120, 120, 220], [HEADER, *BODY])
        page = document.new_page(width=595, height=842)
        page.show_pdf_page(page.rect, source, 0, rotate=90)
        page.set_rotation(90)
        source.close()

    rows = _pages(_pdf(build))[0].table_rows
    assert [row.cells for row in rows] == [tuple(row) for row in BODY]
    assert rows[0].text.startswith("11. Wide | Plan: Inpatient; ")


def test_a_failure_in_the_table_search_is_a_page_extraction_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise ValueError("no table finder")

    monkeypatch.setattr(pymupdf.Page, "find_tables", broken)
    with pytest.raises(PDFExtractionError) as error:
        _pages(_pdf(_benefits_page))
    assert error.value.code == PDFExtractionFailureCode.PDF_PAGE_EXTRACTION_FAILED


def test_merged_cells_fill_down_and_are_written_once_across() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 100), "Leave by group", fontname="hebo", fontsize=11)
        rows = [
            ["Group", "Case", "Days"],
            ["Family", "Own wedding", "3 days"],
            [None, "Child wedding", "1 day"],
            ["Other", "Unpaid leave by agreement", None],
        ]
        _table(page, 110, [120, 160, 120], rows, merge_down={(1, 0)}, merge_right={(3, 1)})

    assert _rows(_pdf(build)) == [
        "Leave by group | Group: Family; Case: Own wedding; Days: 3 days",
        "Leave by group | Group: Family; Case: Child wedding; Days: 1 day",
        "Leave by group | Group: Other; Case: Unpaid leave by agreement",
    ]


def test_row_chunks_follow_the_text_chunks_with_the_table_chunk_as_parent() -> None:
    def build(document: pymupdf.Document) -> None:
        page = document.new_page()
        page.insert_text((50, 60), "Long table", fontname="hebo", fontsize=11)
        rows = [["Item", "Rule", "Note"]] + [
            [f"Item {n}", f"Rule number {n} applies", f"Note {n} for staff"] for n in range(30)
        ]
        _table(page, 70, [100, 200, 160], rows)
        second = document.new_page()
        second.insert_text((50, 60), "Unrelated text on the next page.", fontsize=10)

    data = _pdf(build)
    extractor = PyMuPDFTextExtractor(max_pages=5, min_usable_characters=0, table_rows=True)
    with_rows = _chunker().chunk(extractor.extract(data))
    without = _chunker().chunk(
        PyMuPDFTextExtractor(max_pages=5, min_usable_characters=0).extract(data)
    )
    text_chunks = [c for c in with_rows.chunks if c.kind == "TEXT"]
    row_chunks = [c for c in with_rows.chunks if c.kind == "TABLE_ROW"]
    assert [c.text for c in text_chunks] == [c.text for c in without.chunks]  # page text as is
    assert len(row_chunks) == 30
    assert [c.chunk_index for c in with_rows.chunks] == list(range(len(with_rows.chunks)))
    assert row_chunks[0].chunk_index == len(text_chunks)
    assert {c.page_numbers for c in row_chunks} == {(1,)}
    parent = with_rows.chunks[row_chunks[0].parent_index]
    on_page = [c for c in text_chunks if 1 in c.page_numbers and "Rule number" in c.text]
    assert parent.kind == "TEXT" and len(on_page) > 1  # the table spans text chunks
    assert parent.text.count("Rule number") == max(c.text.count("Rule number") for c in on_page)
    assert {c.parent_index for c in row_chunks} == {row_chunks[0].parent_index}  # one table
    assert row_chunks[3].search_text == "Item 3; Rule number 3 applies; Note 3 for staff"
    assert with_rows.total_tokens == sum(c.token_count for c in with_rows.chunks)


def test_without_rows_the_chunking_result_is_unchanged() -> None:
    off = PyMuPDFTextExtractor(max_pages=5, min_usable_characters=0).extract(_pdf(_benefits_page))
    assert all(c.kind == "TEXT" and c.parent_index is None for c in _chunker().chunk(off).chunks)


@pytest.mark.parametrize("enabled", [False, True])
def test_the_flag_reaches_both_extractors_and_is_off_by_default(enabled: bool) -> None:
    assert Settings.model_fields["document_table_row_chunking_enabled"].default is False
    settings = Settings(document_table_row_chunking_enabled=enabled)
    assert create_pdf_text_extractor(settings).table_rows is enabled
    assert create_extraction_router(settings).native_pdf_extractor.table_rows is enabled


def test_the_extraction_router_keeps_the_rows_of_a_native_page() -> None:
    import asyncio

    settings = Settings(document_table_row_chunking_enabled=True)
    router = create_extraction_router(settings)
    result = asyncio.run(router._extract_pdf(_pdf(_benefits_page)))
    assert [row.search_text for row in result.pages[0].table_rows] == [
        "; ".join(row) for row in BODY
    ]
