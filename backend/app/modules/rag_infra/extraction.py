"""Reading a PDF into blocks: headings, paragraphs, list items and tables.

Two extractors sit behind `extract_document`:

* `layout` (default) reads every word with its font, size and position (`pdfplumber`). From them it
  finds the columns of a page, the lines, the tables that have a grid, the lines that repeat at the
  top or bottom of the pages, and the headings. A heading is a line whose font is larger than the
  body font of the same document, or is bold while the body is not, or is a short numbered line that
  does not end a sentence. Nothing here knows a language, a subject or a word.
* `text` reads plain text with `pypdf` and cuts paragraphs from the line lengths. It is the older
  way, kept so that the benchmark can compare the two (`RAG_EXTRACTOR=text`).

A line that repeats on most pages (a running header or footer, a page number) is not part of the
text of the document. It is kept once in the metadata, with its digits replaced. A table of contents
and a reference list are not removed: their blocks get a `role` and the search lowers them.
"""

import io
import math
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from pypdf import PdfReader

from app.modules.rag_infra import config, structure

# A line break ends a paragraph when the line is short (compared with the typical line of the
# document) and ends a sentence. Any other line break is a wrapped line.
_SHORT_LINE_RATIO = 0.75
# Words that start within this many points of a table column are in that column.
_COLUMN_TOLERANCE = 2.0
_SENTENCE_END_CHARS = ".!?:;"
_CLOSERS = "\"')]”’»"
_WHITESPACE = re.compile(r"\s+")
_BOLD = re.compile(r"bold|black|heavy|demi", re.IGNORECASE)
_BULLET = re.compile(
    r"^(?:\(cid:\d+\)|[\u2022\u25cf\u25aa\u25e6\u2023\u2043\u2219\u00b7*\-\u2013\u2014])\s*"
)
_ENUMERATOR = re.compile(r"^(?:\(?\d{1,3}[.)]|\(?[A-Za-z][.)]|\([ivxlcIVXLC]+\))\s+\S")
# A word that is only a list marker: a bullet glyph, "1." or "(a)".
_MARKER_WORD = re.compile(
    r"^(?:\(cid:\d+\)|[\u2022\u25cf\u25aa\u25e6\u2023\u2043\u2219\u00b7*\-\u2013\u2014]|\(?\w{1,3}[.)])$"
)
_NUMBERING = re.compile(r"^(?:\d+(?:\.\d+)*|[A-Za-z]|[IVXLCivxlc]+)[.)]?\s+\S")


class PermanentTextError(Exception):
    """A document that can never be read. `message` is user-facing."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


@dataclass
class Block:
    """A unit of the structure of a document, in reading order."""

    kind: str  # heading, paragraph, list_item or table
    text: str
    page: int
    level: int = 0  # heading level, 1 is the highest
    role: str = "main"  # main, toc or references


@dataclass
class ExtractedDocument:
    blocks: list[Block]
    metadata: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- shared helpers
def _ends_sentence(line: str) -> bool:
    return line.rstrip(_CLOSERS)[-1:] in tuple(_SENTENCE_END_CHARS)


def _join_lines(lines: list[str]) -> str:
    """Join the wrapped lines of a paragraph. A hyphen at the end of a line is handled."""
    text = lines[0]
    for line in lines[1:]:
        if text.endswith("-") and len(text) > 1 and text[-2].isalpha():
            # A word broken in two ("trans-" "missão") loses the hyphen. A compound that starts
            # with a capital ("Decreto-" "Lei") keeps it.
            text = text[:-1] + line if line[:1].islower() else text + line
        else:
            text = f"{text} {line}"
    return _WHITESPACE.sub(" ", text).strip()


def paragraphs(text: str) -> list[str]:
    """Split a text into paragraphs, using the line lengths of the text itself."""
    lines = [line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    lengths = sorted(len(line) for line in lines if line)
    typical = lengths[int(0.8 * (len(lengths) - 1))] if lengths else 0

    result: list[str] = []
    current: list[str] = []

    def close() -> None:
        if current:
            result.append(_join_lines(current))
            current.clear()

    for line in lines:
        if not line:
            close()  # a blank line always ends a paragraph
            continue
        if current:
            previous = current[-1]
            if len(previous) < _SHORT_LINE_RATIO * typical and _ends_sentence(previous):
                close()
        current.append(line)
    close()
    return [paragraph for paragraph in result if paragraph]


def _open_error(exc: Exception) -> PermanentTextError:
    if "password" in str(exc).lower() or "encrypt" in str(exc).lower():
        return PermanentTextError("The PDF is password protected.")
    return PermanentTextError("The PDF could not be read.")


# --------------------------------------------------------------------------- text extractor
def extract_text(data: bytes) -> str:
    """The text of every page of a PDF, one line per printed line, pages one after the other."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise PermanentTextError("The PDF is password protected.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PermanentTextError:
        raise
    except Exception:
        raise PermanentTextError("The PDF could not be read.") from None
    return "\n".join(pages)


def extract_text_blocks(data: bytes) -> ExtractedDocument:
    """Plain text cut into paragraph blocks (no fonts, no tables, no roles)."""
    blocks = [Block("paragraph", paragraph, 1) for paragraph in paragraphs(extract_text(data))]
    return ExtractedDocument(blocks, {"extractor": "text"})


# --------------------------------------------------------------------------- layout extractor
@dataclass
class Line:
    text: str
    page: int
    top: float
    bottom: float
    x0: float
    x1: float
    size: float
    bold: bool
    column: int = 0
    toc: bool = False
    cells: list[str] = field(default_factory=list)  # text between wide gaps (a table row)
    words: list[tuple[float, str]] = field(default_factory=list)  # x position and text


@dataclass
class _Table:
    page: int
    top: float
    x0: float
    x1: float
    column: int
    text: str


def _weighted_median(values: list[tuple[float, int]]) -> float:
    """The median of `value` repeated `weight` times."""
    ordered = sorted(values)
    half = sum(weight for _, weight in ordered) / 2
    seen = 0
    for value, weight in ordered:
        seen += weight
        if seen >= half:
            return value
    return ordered[-1][0] if ordered else 0.0


def _cells(cells: list[list[str]]) -> list[str]:
    """The cells of a line, or none when it is not a row. A lone list marker joins the next cell."""
    if len(cells) > 1 and len(cells[0]) == 1 and _MARKER_WORD.match(cells[0][0]):
        cells = [cells[0] + cells[1], *cells[2:]]
    return [" ".join(cell) for cell in cells] if len(cells) > 1 else []


def _group_lines(words: list[dict], page: int, column: int) -> list[Line]:
    """Words of one column into lines: words whose vertical centres are close share a line."""
    lines: list[Line] = []
    current: list[dict] = []

    def close() -> None:
        if not current:
            return
        ordered = sorted(current, key=lambda w: w["x0"])
        sizes = [w["size"] for w in ordered]
        bold = sum(1 for w in ordered if _BOLD.search(w["fontname"])) >= 0.8 * len(ordered)
        size = statistics.median(sizes)
        cells: list[list[str]] = [[ordered[0]["text"]]]
        for before, word in zip(ordered, ordered[1:], strict=False):
            # A gap much wider than a space ends a cell. Justified prose has small gaps only.
            if word["x0"] - before["x1"] > config.cell_gap_ratio() * size:
                cells.append([])
            cells[-1].append(word["text"])
        lines.append(
            Line(
                " ".join(w["text"] for w in ordered),
                page,
                min(w["top"] for w in ordered),
                max(w["bottom"] for w in ordered),
                ordered[0]["x0"],
                max(w["x1"] for w in ordered),
                size,
                bold,
                column,
                cells=_cells(cells),
                words=[(w["x0"], w["text"]) for w in ordered],
            )
        )
        current.clear()

    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if current:
            centre = (word["top"] + word["bottom"]) / 2
            line_centre = statistics.mean((w["top"] + w["bottom"]) / 2 for w in current)
            if abs(centre - line_centre) > 0.5 * max(word["size"], 1.0):
                close()
        current.append(word)
    close()
    return lines


def _gutter(words: list[dict], width: float) -> float | None:
    """The x position of the gap between two columns, or None for a single column.

    The gap must be wider than the body font, lie in the middle of the page and have text on both
    sides. Lines that span most of the page (a title) are left out of the search.
    """
    if len(words) < 20:
        return None
    sizes = [w["size"] for w in words]
    body = statistics.median(sizes)
    narrow = [w for w in words if (w["x1"] - w["x0"]) < 0.5 * width]
    intervals = sorted((w["x0"], w["x1"]) for w in narrow)
    best: tuple[float, float] | None = None
    reach = 0.0
    for start, end in intervals:
        if start > reach and 0.3 * width <= reach and start <= 0.7 * width:
            if best is None or start - reach > best[1] - best[0]:
                best = (reach, start)
        reach = max(reach, end)
    if best is None or best[1] - best[0] < 1.2 * body:
        return None
    centre = (best[0] + best[1]) / 2
    left = sum(1 for w in narrow if (w["x0"] + w["x1"]) / 2 < centre)
    right = len(narrow) - left
    if min(left, right) < 0.2 * len(narrow):
        return None
    return centre


def _read_page(page: Any, number: int) -> tuple[list[Line], list[_Table]]:
    words = page.extract_words(extra_attrs=["size", "fontname"], use_text_flow=False)
    tables: list[_Table] = []
    inside: list[tuple[float, float, float, float]] = []
    gutter = _gutter(words, float(page.width))
    for table in page.find_tables():
        rows = [
            [_WHITESPACE.sub(" ", (cell or "")).strip() for cell in row] for row in table.extract()
        ]
        rows = [row for row in rows if any(row)]
        if len(rows) < 2 or max(len(row) for row in rows) < 2:
            continue  # a single box is not a table
        x0, top, x1, bottom = table.bbox
        inside.append((x0, top, x1, bottom))
        column = 1 if gutter is not None and (x0 + x1) / 2 > gutter else 0
        text = "\n".join(" | ".join(cell for cell in row if cell) for row in rows)
        tables.append(_Table(number, top, x0, x1, column, text))

    def in_table(word: dict) -> bool:
        cx, cy = (word["x0"] + word["x1"]) / 2, (word["top"] + word["bottom"]) / 2
        return any(x0 <= cx <= x1 and top <= cy <= bottom for x0, top, x1, bottom in inside)

    free = [w for w in words if not in_table(w)]
    height, band = float(page.height), config.page_band_ratio()

    def in_band(word: dict) -> bool:
        return word["top"] < band * height or word["bottom"] > (1 - band) * height

    lines: list[Line] = []
    if gutter is None:
        lines = _group_lines(free, number, 0)
    else:
        # A running header or footer spans the page, so the bands are read across both columns.
        # Its two halves then stay on one line, and the same line repeats on the next page.
        lines = _group_lines([w for w in free if in_band(w)], number, 0)
        for column in (0, 1):
            part = [
                w
                for w in free
                if not in_band(w) and ((w["x0"] + w["x1"]) / 2 > gutter) == bool(column)
            ]
            lines.extend(_group_lines(part, number, column))
    return lines, tables


def _cell_columns(row: Line) -> list[float]:
    """The x position where each cell of a row starts."""
    starts: list[float] = []
    seen = 0
    for cell in row.cells:
        count = len(cell.split())
        starts.append(row.words[min(seen, len(row.words) - 1)][0])
        seen += count
    return starts


def _split_by_columns(line: Line, columns: list[float]) -> list[str]:
    """The text of a line cut at the columns of a table."""
    cells: list[list[str]] = [[] for _ in columns]
    for x0, text in line.words:
        index = max(
            (i for i, start in enumerate(columns) if x0 >= start - _COLUMN_TOLERANCE), default=0
        )
        cells[index].append(text)
    return [" ".join(cell) for cell in cells]


def _aligned(line: Line, columns: list[float]) -> bool:
    """A line whose first word starts at the first column and another word at a later column."""
    if len(line.words) < 2 or abs(line.words[0][0] - columns[0]) > _COLUMN_TOLERANCE:
        return False
    return any(
        abs(x0 - start) <= _COLUMN_TOLERANCE for x0, _ in line.words[1:] for start in columns[1:]
    )


def _tables_from_lines(
    lines: list[Line], pitch: float, page: int
) -> tuple[list[Line], list[_Table]]:
    """Find the tables that have no grid: runs of lines whose text falls in aligned cells.

    A row is a line with two or more cells (text separated by gaps wider than a space). The first
    row sets the columns. A later line is a row of the same table when its words start at those
    columns, even if its gaps are narrow, and a line that starts inside a column to the right of
    the first one is the wrapped text of a cell. Two or more rows one under the other, in the same
    column of the page, are a table. No word decides this: only the position of the words.
    """
    tables: list[_Table] = []
    rest: list[Line] = []
    run: list[Line] = []
    rows: list[list[str]] = []
    columns: list[float] = []
    tolerance = config.line_pitch_tolerance() * pitch

    def flush() -> None:
        nonlocal run, rows, columns
        if len(rows) >= 2:
            tables.append(
                _Table(
                    page,
                    run[0].top,
                    min(r.x0 for r in run),
                    max(r.x1 for r in run),
                    run[0].column,
                    "\n".join(" | ".join(cell for cell in row if cell) for row in rows),
                )
            )
        else:
            rest.extend(run)
        run, rows, columns = [], [], []

    for line in sorted(lines, key=lambda ln: (ln.column, ln.top)):
        if run:
            last = run[-1]
            if line.column == last.column and (line.top - last.top) <= tolerance:
                if line.cells or _aligned(line, columns):
                    run.append(line)
                    rows.append(_split_by_columns(line, columns))
                    continue
                if line.x0 > columns[0] + _COLUMN_TOLERANCE:  # the wrapped text of a cell
                    run.append(line)
                    index = max(
                        i for i, start in enumerate(columns) if line.x0 >= start - _COLUMN_TOLERANCE
                    )
                    rows[-1][index] = f"{rows[-1][index]} {line.text.strip()}".strip()
                    continue
            flush()
        if line.cells:
            run.append(line)
            columns = _cell_columns(line)
            rows.append(_split_by_columns(line, columns))
        else:
            rest.append(line)
    flush()
    return rest, tables


def _page_key(line: Line) -> str:
    """The text of a line with its digits replaced, so "Page 3" and "Page 4" are one line."""
    return re.sub(r"\d+", "#", line.text.strip())


def _in_band(line: Line, height: float) -> bool:
    """Whether a line is in the top or bottom band of its page, where running elements sit."""
    band = config.page_band_ratio()
    return line.top < band * height or line.bottom > (1 - band) * height


def _repeated_keys(lines_by_page: list[list[Line]], heights: list[float]) -> dict[str, str]:
    """Lines in the top or bottom band of the pages that repeat on most of them.

    The key is the text with its digits replaced, so "Page 3" and "Page 4" are the same line.
    Returns `{key: example}`.
    """
    pages_of: dict[str, set[int]] = defaultdict(set)
    example: dict[str, str] = {}
    for number, (lines, height) in enumerate(zip(lines_by_page, heights, strict=True)):
        for line in lines:
            if _in_band(line, height):
                key = _page_key(line)
                pages_of[key].add(number)
                example.setdefault(key, line.text.strip())
    needed = max(2, math.ceil(config.repeat_page_ratio() * len(lines_by_page)))
    return {key: example[key] for key, pages in pages_of.items() if len(pages) >= needed}


def _is_list_item(text: str) -> bool:
    return bool(_BULLET.match(text) or _ENUMERATOR.match(text))


def _clean_marker(text: str) -> str:
    """A bullet drawn with a glyph without a Unicode value (`(cid:127)`) becomes a plain bullet."""
    return re.sub(r"^\(cid:\d+\)\s*", "\u2022 ", text)


def _heading_level(size: float, heading_sizes: list[float]) -> int:
    """Level 1 is the largest font. A bold or numbered line at the body size is the lowest level."""
    larger = sorted(heading_sizes, reverse=True)
    return larger.index(size) + 1 if size in larger else len(larger) + 1


def _classify(
    line: Line, text: str, body: float, typical_width: float, bold_is_signal: bool
) -> str:
    """`heading`, `list_item` or `paragraph` for one line, from its font and its shape."""
    if line.toc:
        return "paragraph"
    short = (line.x1 - line.x0) < 0.9 * typical_width
    if line.size >= config.heading_font_ratio() * body:
        return "heading"
    if bold_is_signal and line.bold and short and not _ends_sentence(text):
        return "heading"
    # A numbered line that is short and does not end a sentence ("2.1 Components").
    if (
        _NUMBERING.match(text)
        and (line.x1 - line.x0) < 0.6 * typical_width
        and not _ends_sentence(text)
    ):
        return "heading"
    if _is_list_item(text):
        return "list_item"
    return "paragraph"


def _blocks_from_lines(
    items: list[Line | _Table], body: float, typical_width: float, pitch: float
) -> list[Block]:
    """Lines and tables in reading order become blocks.

    A paragraph line joins the block before it when it is close to it (one line pitch) and the
    block was not finished: a paragraph ends at a short line that ends a sentence. A wrapped line
    of a list item joins the item. Two heading lines of the same size are one heading. A line that
    follows a heading, or starts with a marker, always opens a new block.
    """
    lines = [i for i in items if isinstance(i, Line)]
    bold_chars = sum(len(ln.text) for ln in lines if ln.bold)
    # Bold is a signal of a heading only if the body text is not itself bold.
    bold_is_signal = bold_chars < 0.5 * max(1, sum(len(ln.text) for ln in lines))
    ratio = config.heading_font_ratio()
    heading_sizes = sorted(
        {round(ln.size * 2) / 2 for ln in lines if not ln.toc and ln.size >= ratio * body}
    )

    blocks: list[Block] = []
    previous: Line | None = None
    for item in items:
        if isinstance(item, _Table):
            blocks.append(Block("table", item.text, item.page))
            previous = None
            continue
        text = item.text.strip()
        if not text:
            continue
        kind = _classify(item, text, body, typical_width, bold_is_signal)
        last = blocks[-1] if blocks else None

        join = False
        if last is not None and previous is not None and not item.toc and not previous.toc:
            # The text of a column goes on at the top of the next column or page.
            moved = previous.page != item.page or previous.column != item.column
            if not moved:
                close = (item.top - previous.top) <= config.line_pitch_tolerance() * pitch * max(
                    1.0, item.size / body
                )
            else:  # a paragraph that runs over the end of a column or a page
                close = (previous.x1 - previous.x0) >= 0.9 * typical_width and not (
                    _ends_sentence(previous.text)
                )
            previous_ends = (previous.x1 - previous.x0) < _SHORT_LINE_RATIO * typical_width and (
                _ends_sentence(previous.text)
            )
            if close and kind == "paragraph" and not previous_ends:
                join = last.kind in ("paragraph", "list_item")
            elif close and kind == "heading" and last.kind == "heading":
                join = abs(previous.size - item.size) < 0.1 and not _NUMBERING.match(text)
        if join and last is not None:
            last.text = _join_lines([last.text, text])
        else:
            level = (
                _heading_level(round(item.size * 2) / 2, heading_sizes) if kind == "heading" else 0
            )
            blocks.append(
                Block(kind, _clean_marker(text), item.page, level, "toc" if item.toc else "main")
            )
        previous = item
    return blocks


def _line_pitch(lines: list[Line]) -> float:
    """The usual distance between the tops of two lines of the same paragraph."""
    ordered = sorted(lines, key=lambda ln: (ln.page, ln.column, ln.top))
    gaps = [
        b.top - a.top
        for a, b in zip(ordered, ordered[1:], strict=False)
        if a.page == b.page
        and a.column == b.column
        and abs(a.size - b.size) < 0.1
        and 0 < b.top - a.top < 3 * a.size
    ]
    if gaps:
        return statistics.median(gaps)
    return 1.3 * statistics.median([ln.size for ln in lines]) if lines else 13.0


def extract_layout(data: bytes) -> ExtractedDocument:
    """Read a PDF into blocks with `pdfplumber`."""
    import pdfplumber

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except Exception as exc:
        raise _open_error(exc) from None
    with pdf:
        lines_by_page: list[list[Line]] = []
        tables_by_page: list[list[_Table]] = []
        heights: list[float] = []
        try:
            for number, page in enumerate(pdf.pages, start=1):
                lines, tables = _read_page(page, number)
                lines_by_page.append(lines)
                tables_by_page.append(tables)
                heights.append(float(page.height))
        except Exception as exc:
            raise _open_error(exc) from None

    # Lines that repeat in the top or bottom band of the pages are not text of the document.
    repeated = _repeated_keys(lines_by_page, heights)
    kept = [
        [ln for ln in lines if not (_in_band(ln, height) and _page_key(ln) in repeated)]
        for lines, height in zip(lines_by_page, heights, strict=True)
    ]
    flat = [ln for lines in kept for ln in lines]
    if not flat and not any(tables_by_page):
        return ExtractedDocument([], {"extractor": "layout", "pages": len(heights)})

    pitch = _line_pitch(flat)
    for number, page_lines in enumerate(kept):
        kept[number], found = _tables_from_lines(page_lines, pitch, number + 1)
        tables_by_page[number].extend(found)
    flat = [ln for lines in kept for ln in lines]
    body = _weighted_median([(round(ln.size * 2) / 2, len(ln.text)) for ln in flat]) or 10.0
    widths = sorted(ln.x1 - ln.x0 for ln in flat if round(ln.size * 2) / 2 <= body * 1.05)
    typical_width = widths[int(0.8 * (len(widths) - 1))] if widths else 1.0

    # Reading order per page: the left column then the right one, each from top to bottom, with a
    # table placed among the lines of its column by its position.
    ordered: list[Line | _Table] = []
    for lines, tables in zip(kept, tables_by_page, strict=True):
        for column in (0, 1):
            column_items: list[Line | _Table] = [ln for ln in lines if ln.column == column]
            column_items += [t for t in tables if t.column == column]
            column_items.sort(key=lambda i: i.top)
            ordered.extend(column_items)

    # Table of contents: runs of lines that end in a growing page number.
    plain = [i for i in ordered if isinstance(i, Line)]
    flags = structure.toc_flags([ln.text for ln in plain], config.toc_min_lines())
    for line, flagged in zip(plain, flags, strict=True):
        line.toc = flagged

    blocks = _blocks_from_lines(ordered, body, typical_width, pitch)
    structure.mark_references(blocks)
    metadata = {
        "extractor": "layout",
        "pages": len(heights),
        "page_elements": sorted(repeated.values()),
        "body_font_size": body,
    }
    return ExtractedDocument(blocks, metadata)


# --------------------------------------------------------------------------- entry point
def extract_document(data: bytes) -> ExtractedDocument:
    """The blocks of a PDF, read by the extractor of `RAG_EXTRACTOR`."""
    if config.extractor() == "text":
        return extract_text_blocks(data)
    return extract_layout(data)
