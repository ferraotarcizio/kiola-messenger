"""Text extraction and structure-aware chunking.

The cut follows the text, not a pattern: a chunk ends at the highest boundary that fits (paragraph,
sentence, `;` or `:`, `,`, space, character) and whole sentences are packed together. Nothing here
depends on a language, a type of document or a subject.

Paragraphs are found from the line lengths of the document itself. PDF extraction gives one line
per printed line, so a line break is either a wrapped line or the end of a paragraph. A line break
ends a paragraph when the line is short (compared with the typical line of the document) and ends
a sentence. Any other line break is a wrapped line. A heading therefore stays with the text after
it, because a heading does not end a sentence.
"""

import io
import re

from pypdf import PdfReader

CHUNK_SIZE = 800
# The last sentence of a paragraph that had to be cut opens the next chunk, if it is this short.
MAX_OVERLAP = 200

# A line that ends with one of these (after closing quotes and brackets) ends a sentence.
_SENTENCE_END_CHARS = ".!?:;"
_CLOSERS = "\"')]”’»"
_OPENERS = "\"'([“‘«"
# Where a sentence may end: `.`, `!` or `?`, closing marks, then white space.
_BOUNDARY = re.compile(r"[.!?]+[" + re.escape(_CLOSERS) + r"]*\s+")
# A "sentence" this short is a list marker such as "1." or "a)", not a sentence.
_MIN_SENTENCE_LENGTH = 4
# A numbered item ("2. The ...") may start a new sentence even though a digit is not a capital.
_LIST_MARKER = re.compile(r"\d{1,3}[.)]\s")
# A line shorter than this share of the typical line can end a paragraph.
_SHORT_LINE_RATIO = 0.75
# Separators tried, in order, to cut a sentence that is longer than a chunk.
_CLAUSE_SPLITS = (r"(?<=;)\s+", r"(?<=:)\s+", r"(?<=,)\s+")
_WHITESPACE = re.compile(r"\s+")


class PermanentTextError(Exception):
    """A document that can never be read. `message` is user-facing."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


# --------------------------------------------------------------------------- extraction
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


# --------------------------------------------------------------------------- paragraphs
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


# --------------------------------------------------------------------------- chunks
def _render(pieces: list[tuple[str, int]]) -> str:
    """Pieces of one paragraph are joined by a space, paragraphs by a blank line."""
    text = pieces[0][0]
    for (_, previous_paragraph), (piece, paragraph) in zip(pieces, pieces[1:], strict=False):
        text += (" " if paragraph == previous_paragraph else "\n\n") + piece
    return text


def split_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = MAX_OVERLAP) -> list[str]:
    """Cut a text into chunks of at most `size` characters.

    Whole sentences are packed into a chunk. A paragraph that does not fit in what is left of a
    chunk starts a new one, so a short paragraph is never split. A paragraph longer than a chunk
    is cut at sentence ends, and the last sentence of each piece (at most `overlap` characters)
    opens the next chunk, so a meaning that crosses the cut appears whole in one of them.
    Independent paragraphs never overlap.
    """
    chunks: list[str] = []
    current: list[tuple[str, int]] = []  # (piece, index of its paragraph)
    length = 0

    for index, paragraph in enumerate(paragraphs(text.replace("\x00", ""))):
        if current and length + 2 + len(paragraph) > size:
            # The paragraph does not fit in what is left: it starts a new chunk, whole if it can.
            chunks.append(_render(current))
            current, length = [], 0
        for sentence in sentences(paragraph):
            for piece in _split_long(sentence, size):
                separator = 0 if not current else (1 if current[-1][1] == index else 2)
                if current and length + separator + len(piece) > size:
                    chunks.append(_render(current))
                    last, last_paragraph = current[-1]
                    carry = (
                        last_paragraph == index
                        and len(last) <= overlap
                        and len(last) + 1 + len(piece) <= size
                    )
                    current = [current[-1]] if carry else []
                    length = len(last) if carry else 0
                    separator = 1 if carry else 0
                current.append((piece, index))
                length += separator + len(piece)
    if current:
        chunks.append(_render(current))
    return chunks
