"""The structure of a document, found from its shape and not from its words.

These are pure functions on lines of text and on blocks. They use the form of the text (a number at
the end of a line, a year in brackets, the level of a heading) and never a word of a language, so
they work for any document. Every detector may be wrong, and a mistake costs a demotion of the
passage in the search, never a deletion of text.
"""

import re
from typing import Protocol

# A table of contents line: some text, leader dots or spaces, and a page number at the end.
_TOC_LINE = re.compile(r"^(?P<title>.*?\S)[\s.\u00b7\u2026_-]*?(?P<page>\d{1,4})\s*$")
# A run of leader dots, or of dots separated by spaces.
_LEADER = re.compile(r"(?:\.\s?){3,}|\u2026{2,}|\u00b7{3,}")
# Shapes of a bibliographic reference: a year in brackets, a bracketed number at the start, a DOI
# or a link.
_CITATION = re.compile(
    r"\((?:1[5-9]|20)\d{2}[a-z]?\)|^\s*\[\d{1,3}\]|\bdoi:|\b10\.\d{4,9}/\S+|https?://|www\.",
    re.IGNORECASE,
)
# The window of blocks around one, used to measure how dense the citations are.
_WINDOW = 2
# Fewest citation-shaped blocks that make a list of references.
_MIN_CITATIONS = 3


class _Block(Protocol):
    kind: str
    text: str
    level: int
    role: str


def toc_entry(text: str) -> tuple[str, int] | None:
    """`(title, page)` when a line looks like a table of contents entry, else None.

    An entry has some text and ends in a page number. It needs leader dots, or at least two
    letters in the title, so a bare number or a date does not count.
    """
    match = _TOC_LINE.match(text.strip())
    if match is None:
        return None
    title = match.group("title")
    letters = sum(1 for ch in title if ch.isalpha())
    if letters < 2:
        return None
    # "Rated power 1,200 W" has no page number at the end, "Section 2" is a heading with a number:
    # with no leader dots the title must be longer than a couple of words to be an entry.
    if not _LEADER.search(text) and len(title.split()) < 2:
        return None
    return title, int(match.group("page"))


def toc_flags(lines: list[str], min_lines: int) -> list[bool]:
    """Which lines belong to a table of contents.

    A table of contents is a run of at least `min_lines` consecutive entries whose page numbers
    mostly do not decrease. A shorter run, or a run of numbers that goes up and down, is text.
    """
    entries = [toc_entry(line) for line in lines]
    # An entry that did not fit on one line has its first part in a line with no page number and
    # its leader dots and number in the next one. That first part has to be kept in the run.
    for index in range(len(lines) - 1):
        if (
            entries[index] is None
            and entries[index + 1] is not None
            and _LEADER.search(lines[index + 1])
            and not _LEADER.search(lines[index])
            and index > 0
            and entries[index - 1] is not None
        ):
            title, page = entries[index + 1]  # type: ignore[misc]
            entries[index] = (f"{lines[index]} {title}", page)
    flags = [False] * len(lines)
    start = 0
    while start < len(lines):
        if entries[start] is None:
            start += 1
            continue
        end = start
        while end < len(lines) and entries[end] is not None:
            end += 1
        run = [entry[1] for entry in entries[start:end] if entry is not None]
        steps = list(zip(run, run[1:], strict=False))
        ordered = sum(1 for a, b in steps if b >= a) >= 0.8 * len(steps) if steps else False
        if len(run) >= min_lines and ordered:
            flags[start:end] = [True] * (end - start)
        start = end
    return flags


def is_citation(text: str) -> bool:
    return _CITATION.search(text) is not None


def mark_references(blocks: list, density: float | None = None) -> None:
    """Give the role `references` to the blocks of a list of references.

    A block is part of one when it has the shape of a citation and the citation-shaped blocks are at
    least `density` of the blocks around it (and at least three in the window). Headings, tables
    and the blocks of other roles are left as they are.
    """
    from app.modules.rag_infra import config

    density = config.references_density() if density is None else density
    shaped = [b.kind in ("paragraph", "list_item") and is_citation(b.text) for b in blocks]
    for index, block in enumerate(blocks):
        if not shaped[index] or block.role != "main":
            continue
        low, high = max(0, index - _WINDOW), min(len(blocks), index + _WINDOW + 1)
        window = shaped[low:high]
        if sum(window) >= _MIN_CITATIONS and sum(window) / len(window) >= density:
            block.role = "references"


def section_paths(blocks: list[_Block]) -> list[str]:
    """The headings above each block, from the highest level down, as `A > B`.

    A heading's own path includes the heading. The paths of text blocks before the first heading
    are empty.
    """
    stack: list[tuple[int, str]] = []
    paths: list[str] = []
    for block in blocks:
        if block.kind == "heading":
            while stack and stack[-1][0] >= block.level:
                stack.pop()
            stack.append((block.level, block.text.strip()))
        paths.append(" > ".join(text for _, text in stack))
    return paths
