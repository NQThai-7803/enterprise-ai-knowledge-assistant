"""Table rows as extra units (DOCUMENT_TABLE_ROW_CHUNKING_ENABLED, DEC-034, version 3).

The page text is not changed. Each body row of a data table is also returned on its own:

    <table title> | <column 1>: <cell 1>; <column 2>: <cell 2>; ...

with its cells alone as keyword text, so the title and column names are indexed once (in the page
text) and not once per row. A data table has at least 2 columns and 2 rows. Left alone: notes and
boxes of one column, tables of contents, running headers and footers, and a row that a page break
cuts (a missing row does less harm than half a row; its words stay in the page text).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.document_processing.models import TableRow

# The title is the nearest line above the table, outside every table region, if it is this close
# (PDF points); it is cut to this many characters.
TITLE_MAX_GAP = 60.0
TITLE_MAX_CHARS = 160
# A column name is a short label: longer, or ending in a full stop, it is data.
HEADER_MAX_CHARS = 100
# A table may continue on the next page when it ends below this share of the page height and no
# body text follows it above the bottom margin.
CONTINUE_FROM = 0.75
BOTTOM_MARGIN = 0.92
# A running header or footer lies in this share of the page height at the top or bottom, at the
# same place on this share of the pages.
RUNNING_MARGIN = 0.12
RUNNING_SHARE = 0.6
# The frame of a whole row may pass the visible area by its cell padding (points). Further out,
# the page break cut the row.
CUT_TOLERANCE = 4.0
# One cell over this share of the table's width is a note or a band, not a row.
BAND_SHARE = 0.9
# An empty column narrower than this (points) is a gap between two frames.
MIN_COLUMN_WIDTH = 12.0

_CODE_LABELS = ("mã tài liệu", "document code", "document no", "document id")
_VERSION_LABELS = ("phiên bản", "version", "revision")
_DATE_LABELS = ("ngày", "date")
_CONTENTS_TITLES = ("mục lục", "table of contents", "contents")
_PAGE_LABELS = ("trang", "page")
_PAGE_NUMBERS = re.compile(r"\d+(\s*[-\u2013]\s*\d+)?")


@dataclass(frozen=True, slots=True)
class TableContext:
    """What a table that continues on the next page carries over."""

    title: str
    columns: tuple[str, ...]
    ends_whole: bool  # its last row on this page was returned, not cut


@dataclass(frozen=True, slots=True)
class GridRow:
    cells: list[str]
    boxes: list[Any]  # None where a cell is merged away
    cut: bool


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", _clean(text)).casefold()


def _drawing_key(bbox: Any) -> tuple[Any, ...]:
    return ("drawing", *(round(value) for value in bbox))


def _line_key(bbox: Any, text: str) -> tuple[Any, ...]:
    return ("line", round(bbox[1]), re.sub(r"\d+", "0", _clean(text)))


def _page_lines(page: Any, *, sort: bool = False) -> list[tuple[Any, str]]:
    return [
        (line["bbox"], "".join(span["text"] for span in line["spans"]))
        for block in page.get_text("dict", sort=sort)["blocks"]
        if block.get("type") == 0
        for line in block["lines"]
    ]


def running_parts(document: Any) -> frozenset[tuple[Any, ...]]:
    """The drawings and text lines of the running header and footer: at the same place in the top
    or bottom margin of most pages, page numbers aside."""
    seen: Counter[tuple[Any, ...]] = Counter()
    for page in document:
        height = page.rect.height
        parts = [(path["rect"], _drawing_key(path["rect"])) for path in page.get_drawings()]
        parts += [(bbox, _line_key(bbox, text)) for bbox, text in _page_lines(page)]
        seen.update(
            {
                key
                for bbox, key in parts
                if bbox[3] <= height * RUNNING_MARGIN or bbox[1] >= height * (1 - RUNNING_MARGIN)
            }
        )
    need = max(2, document.page_count * RUNNING_SHARE)
    return frozenset(key for key, pages in seen.items() if pages >= need)


def _white_fill(path: dict[str, Any]) -> bool:
    """A background nobody sees. A thin one may be a white rule, so it stays."""
    rect, fill = path["rect"], path.get("fill")
    return bool(
        path["type"] == "f" and fill and min(fill) >= 0.99 and min(rect.width, rect.height) > 3
    )


def _table_paths(page: Any, running: frozenset[tuple[Any, ...]]) -> list[tuple[dict, Any]]:
    """The drawings that may rule a table, each with the area it is visible in. The page
    background and the running header would join a table that reaches them."""
    paths: list[tuple[dict, Any]] = []
    clips: list[tuple[int, Any]] = []
    for path in page.get_drawings(extended=True):
        level = path.get("level", 0)
        while clips and clips[-1][0] >= level:
            clips.pop()
        if path["type"].startswith("clip"):
            clips.append((level, path["scissor"]))
        elif (
            path["type"] != "group"
            and not _white_fill(path)
            and _drawing_key(path["rect"]) not in running
        ):
            paths.append((path, clips[-1][1] if clips else page.rect))
    return paths


def table_grid(table: Any, paths: Sequence[tuple[dict, Any]]) -> list[GridRow]:
    """The table's rows without notes, bands and gap columns; a row whose frame runs out of the
    visible area is marked as cut."""
    x0, y0, x1, y1 = table.bbox
    areas = [
        area
        for path, area in paths
        if path["rect"].x0 <= x1
        and path["rect"].x1 >= x0
        and path["rect"].y0 <= y1
        and path["rect"].y1 >= y0
    ]
    top = min((area.y0 for area in areas), default=y0) - CUT_TOLERANCE
    bottom = max((area.y1 for area in areas), default=y1) + CUT_TOLERANCE
    rows = []
    for cells, row in zip(filled_rows(table), table.rows, strict=True):
        boxes = [box for box, text in zip(row.cells, cells, strict=True) if box and text]
        if len(boxes) == 1 and boxes[0][2] - boxes[0][0] >= BAND_SHARE * (x1 - x0):
            continue
        cut = any(box[1] < top or box[3] > bottom for box in boxes)
        rows.append(GridRow(cells, list(row.cells), cut))

    def is_column(j: int) -> bool:
        widths = [row.boxes[j][2] - row.boxes[j][0] for row in rows if row.boxes[j]]
        return any(row.cells[j] for row in rows) or min(widths, default=0) >= MIN_COLUMN_WIDTH

    keep = [j for j in range(table.col_count) if is_column(j)]
    return [GridRow([r.cells[j] for j in keep], [r.boxes[j] for j in keep], r.cut) for r in rows]


def is_data_table(rows: Sequence[GridRow]) -> bool:
    return len(rows) >= 2 and len(rows[0].cells) >= 2


def _bold(page: Any, box: Any) -> bool | None:
    """Whether all text in a cell is bold; None for an empty or merged-away cell."""
    if box is None:
        return None
    spans = [
        span
        for block in page.get_text("dict", clip=box)["blocks"]
        if block.get("type") == 0
        for line in block["lines"]
        for span in line["spans"]
        if span["text"].strip()
    ]
    if not spans:
        return None
    return all(span["flags"] & 16 or "bold" in span["font"].lower() for span in spans)


def has_header(page: Any, rows: Sequence[GridRow]) -> bool:
    """The table's first row names the columns: at least two distinct short labels, every cell
    bold, and the next row not all bold. PyMuPDF's own header guess is not used: it may take the
    title line above the table as an external header."""
    named = [name for name in rows[0].cells if name]
    if len(named) < 2 or len(set(named)) < len(named):
        return False
    if any(len(name) > HEADER_MAX_CHARS or name.endswith(".") for name in named):
        return False
    first = [_bold(page, box) for box in rows[0].boxes]
    second = [_bold(page, box) for box in rows[1].boxes]
    return True in first and False not in first and (False in second or True not in second)


def filled_rows(table: Any) -> list[list[str]]:
    """Cell texts with merged cells resolved. A cell covered by a merged cell from above takes its
    text (vertical merge); one covered from its left stays empty, so the value is written once
    (horizontal merge)."""
    texts = table.extract()
    boxes = [row.cells for row in table.rows]
    filled: list[list[str]] = []
    for i, row in enumerate(texts):
        out = []
        for j, value in enumerate(row):
            if boxes[i][j] is not None or i == 0:
                out.append(_clean(value))
                continue
            row_mid = (table.rows[i].bbox[1] + table.rows[i].bbox[3]) / 2
            above = next((k for k in range(i - 1, -1, -1) if boxes[k][j] is not None), None)
            spans_down = above is not None and boxes[above][j][3] >= row_mid
            out.append(filled[above][j] if spans_down else "")
        filled.append(out)
    return filled


def header_and_body(page: Any, rows: list[GridRow]) -> tuple[list[str], list[GridRow]]:
    """Column names (empty without a whole header) and body rows. A header cell left empty by a
    merge takes the name to its left."""
    if not has_header(page, rows):
        return [""] * len(rows[0].cells), rows
    names = [""] * len(rows[0].cells) if rows[0].cut else list(rows[0].cells)
    for j in range(1, len(names)):
        if not names[j]:
            names[j] = names[j - 1]
    return names, rows[1:]


def render_rows(title: str, columns: list[str], body: list[list[str]]) -> list[str]:
    """One line per body row with text. Without column names a row is written 'first cell: other
    cells'."""
    lines = []
    for row in body:
        values = [value for value in row if value]
        if not values:
            continue
        if any(columns):
            text = "; ".join(
                f"{name}: {value}" if name else value
                for name, value in zip(columns, row, strict=False)
                if value
            )
        else:
            text = f"{values[0]}: {'; '.join(values[1:])}" if len(values) > 1 else values[0]
        lines.append(f"{title} | {text}" if title else text)
    return lines


def _inside(bbox: Any, rect: Any) -> bool:
    x, y = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def table_role(columns: Sequence[str], body: Sequence[Sequence[str]]) -> str:
    """ "history" for a version history, "control" for a document-control block, else "data"."""
    names = [_fold(name) for name in columns]
    if any(n.startswith(_VERSION_LABELS) for n in names) and any(
        n.startswith(_DATE_LABELS) for n in names
    ):
        return "history"
    labels = [_fold(row[0]) for row in body] if len(names) == 2 and not any(names) else []
    if any(n.startswith(_CODE_LABELS) for n in labels) and any(
        n.startswith(_VERSION_LABELS) for n in labels
    ):
        return "control"
    return "data"


def _is_contents(title: str, columns: Sequence[str], body: Sequence[GridRow]) -> bool:
    """A table of contents: by its title, or by a last column of page numbers."""
    if _fold(title) in _CONTENTS_TITLES:
        return True
    return _fold(columns[-1]) in _PAGE_LABELS and all(
        _PAGE_NUMBERS.fullmatch(row.cells[-1]) for row in body if row.cells[-1]
    )


def _is_row_tail(row: GridRow) -> bool:
    """The rest of a row that a word processor closed at the page break: its label is empty, or
    only one cell goes on.
    shortcut: a rest with text in every cell looks like a whole row, compare the last lines of
    both parts when a document shows it."""
    return (not row.cells[0] and row.boxes[0] is not None) or sum(map(bool, row.cells)) == 1


def page_table_rows(
    page: Any,
    carried: TableContext | None,
    running: frozenset[tuple[Any, ...]],
    *,
    sort: bool = True,
) -> tuple[list[TableRow], TableContext | None, bool]:
    """The body rows of the page's data tables, the context of a data table that may continue on
    the next page (None when the page does not end in one), and whether the page starts with the
    rest of the previous page's last row."""
    paths = _table_paths(page, running)
    regions = sorted(
        page.find_tables(paths=[path for path, _ in paths]).tables, key=lambda t: t.bbox[1]
    )
    grids = [(table, table_grid(table, paths)) for table in regions]
    grids = [(table, rows) for table, rows in grids if is_data_table(rows)]
    if not grids:
        return [], None, False
    outside = [
        (bbox, text)
        for bbox, text in _page_lines(page, sort=sort)
        if _line_key(bbox, text) not in running and not any(_inside(bbox, t.bbox) for t in regions)
    ]
    units: list[TableRow] = []
    context = None
    starts_with_tail = False
    for n, (table, rows) in enumerate(grids):
        above = [(b, s) for b, s in outside if b[3] <= table.bbox[1] + 1 and s.strip()]
        title = ""
        if above and table.bbox[1] - above[-1][0][3] <= TITLE_MAX_GAP:
            title = _clean(above[-1][1])[:TITLE_MAX_CHARS]
        columns, body = header_and_body(page, rows)
        body = [row for row in body if any(row.cells)]
        repeated = columns == list(carried.columns) if carried else False
        if (
            n == 0
            and not title
            and carried
            and len(carried.columns) == len(columns)
            and (repeated or not any(columns))
        ):
            # The table from the previous page goes on, with or without its header repeated.
            title, columns = carried.title, list(carried.columns)
            if body and not body[0].cut and _is_row_tail(body[0]):
                starts_with_tail = carried.ends_whole
                body = body[1:]
        is_contents = _is_contents(title, columns, body)
        if not is_contents:
            role = table_role(columns, [row.cells for row in body])
            whole = [row.cells for row in body if not row.cut]
            for row, text in zip(whole, render_rows(title, columns, whole), strict=True):
                cells = tuple(value for value in row if value)
                units.append(
                    TableRow(
                        table=n, text=text, search_text="; ".join(cells), cells=cells, role=role
                    )
                )
        text_after = any(
            b[1] >= table.bbox[3] and b[1] < page.rect.height * BOTTOM_MARGIN and s.strip()
            for b, s in outside
        )
        low = table.bbox[3] >= page.rect.height * CONTINUE_FROM
        context = None
        if low and not text_after:
            ends_whole = bool(body) and not body[-1].cut and not is_contents
            context = TableContext(title, tuple(columns), ends_whole)
    return units, context, starts_with_tail


def document_table_rows(document: Any, *, sort: bool = True) -> list[tuple[TableRow, ...]]:
    """The table rows of every page. Read the page text first: a rotated page is turned upright."""
    for page in document:
        if page.rotation:
            page.remove_rotation()  # drawings, cells and text must share one orientation
    running = running_parts(document)
    pages: list[list[TableRow]] = []
    carried = None
    for page in document:
        rows, carried, starts_with_tail = page_table_rows(page, carried, running, sort=sort)
        if starts_with_tail and pages[-1]:
            pages[-1].pop()  # the first part of the row that the page break split
        pages.append(rows)
    return [tuple(rows) for rows in pages]
