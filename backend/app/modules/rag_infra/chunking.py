"""Cutting blocks into chunks that follow the structure of the document.

A chunk is at most `CHUNK_SIZE` characters. Whole sentences are packed together and a cut falls at
the highest boundary that fits (paragraph, sentence, `;` or `:`, `,`, space, character). On top of
that the cut respects the structure that `extraction.py` found:

* a heading stays with the text after it, and a paragraph that ends with `:` stays with the list
  that it introduces, as long as they fit in one chunk;
* a table is cut between rows, and the header row is repeated in every part;
* a chunk never mixes roles (main text, table of contents, references);
* each chunk keeps the path of headings above it, its first and last page and its role.

No rule depends on a language, a type of document or a subject.
"""

import re
from dataclasses import dataclass

from app.modules.rag_infra import structure
from app.modules.rag_infra.extraction import Block, paragraphs

CHUNK_SIZE = 800
# The last sentence of a paragraph that had to be cut opens the next chunk, if it is this short.
MAX_OVERLAP = 200

_SENTENCE_END_CHARS = ".!?:;"
_CLOSERS = "\"')]”’»"
_OPENERS = "\"'([“‘«"
# Where a sentence may end: `.`, `!` or `?`, closing marks, then white space.
_BOUNDARY = re.compile(r"[.!?]+[" + re.escape(_CLOSERS) + r"]*\s+")
# A "sentence" this short is a list marker such as "1." or "a)", not a sentence.
_MIN_SENTENCE_LENGTH = 4
# A numbered item ("2. The ...") may start a new sentence even though a digit is not a capital.
_LIST_MARKER = re.compile(r"\d{1,3}[.)]\s")
# Separators tried, in order, to cut a sentence that is longer than a chunk.
_CLAUSE_SPLITS = (r"(?<=;)\s+", r"(?<=:)\s+", r"(?<=,)\s+")
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Chunk:
    """A passage with the place it comes from."""

    content: str
    section_path: str = ""
    page_start: int = 1
    page_end: int = 1
    role: str = "main"


# --------------------------------------------------------------------------- sentences


def sentences(paragraph: str) -> list[str]:
    """Split a paragraph into sentences.

    A boundary needs the end of a sentence followed by a capital letter, an opening mark or a
    numbered item. This keeps "n.º 2" and "art. 5" together. A number that ends a piece ("1." in
    "1. The company ..." or in "ARTICLE 5. The ...") is a list marker or a heading number, so it
    stays with the sentence that follows.
    """
    result: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(paragraph):
        following = paragraph[match.end() : match.end() + 1]
        starts_sentence = (
            following.isupper()
            or (following != "" and following in _OPENERS)
            or _LIST_MARKER.match(paragraph, match.end()) is not None
        )
        if not starts_sentence:
            continue
        segment = paragraph[start : match.start()].strip()
        last_word = segment.rsplit(None, 1)[-1] if segment else ""
        # "ARTIGO 5. The ..." and "1. The ..." are numbers, not the end of a sentence.
        if len(segment) < _MIN_SENTENCE_LENGTH or (last_word.isdigit() and len(last_word) <= 3):
            continue
        result.append(paragraph[start : match.end()].strip())
        start = match.end()
    tail = paragraph[start:].strip()
    if tail:
        result.append(tail)
    return result


def _split_long(text: str, size: int, level: int = 0) -> list[str]:
    """Cut a sentence longer than `size` at `;`, then `:`, then `,`, then spaces, then anywhere."""
    text = text.strip()
    if len(text) <= size:
        return [text]
    if level < len(_CLAUSE_SPLITS):
        parts = [part for part in re.split(_CLAUSE_SPLITS[level], text) if part]
        if len(parts) == 1:
            return _split_long(text, size, level + 1)
    elif level == len(_CLAUSE_SPLITS):
        parts = text.split()
    else:
        return [text[i : i + size] for i in range(0, len(text), size)]

    pieces: list[str] = []
    buffer = ""
    for part in parts:
        if len(part) > size:
            if buffer:
                pieces.append(buffer)
                buffer = ""
            pieces.extend(_split_long(part, size, level + 1))
        elif buffer and len(buffer) + 1 + len(part) > size:
            pieces.append(buffer)
            buffer = part
        else:
            buffer = f"{buffer} {part}" if buffer else part
    if buffer:
        pieces.append(buffer)
    return pieces


# --------------------------------------------------------------------------- tables
def _table_parts(text: str, size: int) -> list[str]:
    """Cut a table between its rows. Every part starts with the header row (the first row)."""
    if len(text) <= size:
        return [text]
    header, *rows = text.split("\n")
    parts: list[str] = []
    current: list[str] = []
    for row in rows:
        if current and len("\n".join([header, *current, row])) > size:
            parts.append("\n".join([header, *current]))
            current = []
        if len(header) + 1 + len(row) > size:
            # A single row does not fit: cut it like a sentence.
            if current:
                parts.append("\n".join([header, *current]))
                current = []
            parts.extend(_split_long(row, size))
            continue
        current.append(row)
    if current:
        parts.append("\n".join([header, *current]))
    return parts


# --------------------------------------------------------------------------- pieces and chunks
@dataclass
class _Piece:
    text: str
    block: int  # the pieces of one block are cut from one paragraph (they may overlap)
    unit: int  # the pieces of one unit belong together (a heading and its text, a list)
    path: str
    page: int
    role: str
    fresh: bool = False  # a block longer than a chunk always starts a new chunk


def _unit_end(blocks: list[Block], start: int) -> int:
    """The end (exclusive) of the group of blocks that should stay together.

    Headings stay with the block after them, and a paragraph that ends with `:` stays with the
    list items that follow it.
    """
    end = start
    while end < len(blocks) and blocks[end].kind == "heading":
        end += 1
    if end < len(blocks):
        end += 1
    if (
        end > start
        and blocks[end - 1].kind == "paragraph"
        and blocks[end - 1].text.rstrip().endswith(":")
    ):
        while end < len(blocks) and blocks[end].kind == "list_item":
            end += 1
    return end


def _block_pieces(block: Block, size: int) -> list[str]:
    if block.kind == "table":
        return _table_parts(block.text, size)
    if len(block.text) <= size:
        return [block.text]
    return [piece for sentence in sentences(block.text) for piece in _split_long(sentence, size)]


def _make_pieces(blocks: list[Block], size: int) -> list[_Piece]:
    paths = structure.section_paths(blocks)
    pieces: list[_Piece] = []
    start = 0
    unit = 0
    while start < len(blocks):
        end = _unit_end(blocks, start)
        group = blocks[start:end]
        first = blocks[start]
        text = "\n".join(b.text for b in group)
        if len(text) <= size and len({b.role for b in group}) == 1:
            pieces.append(_Piece(text, start, unit, paths[start], first.page, first.role))
        else:
            sub: list[_Piece] = []
            for offset, block in enumerate(group):
                index = start + offset
                parts = _block_pieces(block, size)
                for number, part in enumerate(parts):
                    sub.append(
                        _Piece(
                            part,
                            index,
                            unit,
                            paths[index],
                            block.page,
                            block.role,
                            fresh=number == 0 and len(block.text) > size and block.kind != "table",
                        )
                    )
            pieces.extend(_attach_headings(sub, group, start, size))
        unit += 1
        start = end
    return pieces


def _attach_headings(sub: list[_Piece], group: list[Block], start: int, size: int) -> list[_Piece]:
    """A heading piece is joined to the piece after it, so a chunk never ends on a heading."""
    result: list[_Piece] = []
    pending: _Piece | None = None
    for piece in sub:
        is_heading = group[piece.block - start].kind == "heading"
        if pending is not None:
            if len(pending.text) + 1 + len(piece.text) <= size:
                piece = _Piece(
                    f"{pending.text}\n{piece.text}",
                    piece.block,
                    piece.unit,
                    pending.path,
                    pending.page,
                    piece.role,
                    piece.fresh,
                )
            else:
                result.append(pending)
            pending = None
        if is_heading and piece.text == group[piece.block - start].text:
            pending = piece
        else:
            result.append(piece)
    if pending is not None:
        result.append(pending)
    return result


def _separator(previous: _Piece, piece: _Piece) -> str:
    if piece.block == previous.block:
        return " "
    return "\n" if piece.unit == previous.unit else "\n\n"


def _render(pieces: list[_Piece]) -> str:
    text = pieces[0].text
    for previous, piece in zip(pieces, pieces[1:], strict=False):
        text += _separator(previous, piece) + piece.text
    return text


def chunk_blocks(
    blocks: list[Block], size: int = CHUNK_SIZE, overlap: int = MAX_OVERLAP
) -> list[Chunk]:
    """Cut the blocks of a document into chunks of at most `size` characters."""
    chunks: list[Chunk] = []
    current: list[_Piece] = []

    def flush() -> None:
        if current:
            content = _render(current).replace("\x00", "").strip()
            if content:
                chunks.append(
                    Chunk(
                        content, current[0].path, current[0].page, current[-1].page, current[0].role
                    )
                )

    length = 0
    for piece in _make_pieces(blocks, size):
        piece.text = piece.text.replace("\x00", "")
        if not piece.text.strip():
            continue
        boundary = current and (piece.role != current[-1].role or piece.fresh)
        if boundary:
            flush()
            current, length = [], 0
        separator = 0 if not current else len(_separator(current[-1], piece))
        if current and length + separator + len(piece.text) > size:
            flush()
            last = current[-1]
            carry = (
                piece.block == last.block
                and len(last.text) <= overlap
                and len(last.text) + 1 + len(piece.text) <= size
            )
            current = [last] if carry else []
            length = len(last.text) if carry else 0
            separator = 1 if carry else 0
        current.append(piece)
        length += separator + len(piece.text)
    flush()
    return chunks


def split_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = MAX_OVERLAP) -> list[str]:
    """Cut plain text into chunks: every paragraph is a block of text, with no structure."""
    blocks = [Block("paragraph", p, 1) for p in paragraphs(text.replace("\x00", ""))]
    return [chunk.content for chunk in chunk_blocks(blocks, size, overlap)]
