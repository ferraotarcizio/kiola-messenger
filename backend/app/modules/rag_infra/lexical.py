"""Language-neutral terms for the keyword half of the hybrid search.

The same functions normalise the text of a chunk (at ingestion) and the text of a question (at
search), so both sides always produce the same terms.

A term is one of:

* a **word**: a run of word characters;
* a **compound identifier**: words joined by `.`, `-` or `/` that contain at least one digit
  (`ISO-9001`, `3.2.1`, `E-17`, a DOI), kept whole and also split into their words;
* a **pair** of neighbouring words.

Everything is normalised the same way: Unicode compatibility form, case folded, and the combining
marks removed only for the scripts where they are optional (Latin, Greek, Arabic, Hebrew).
There is no stemming, no stop-word list, no language detection and no rule tied to a
subject. How common a term is gets decided later, from the statistics of the group itself (BM25 and
the pair eligibility in `search.py`). This works for any language written with spaces. It does not
match word endings and it does not suit languages written without spaces.
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

_WORD = re.compile(r"\w+")
# Words joined by a dot, a hyphen or a slash. (An underscore is already a word character.)
_COMPOUND = re.compile(r"\w+(?:[.\-/]\w+)+")
_DIGIT = re.compile(r"\d")

# The terms are stored in a column of 100 characters and sent as a bound parameter, so these are
# the limits of the schema and of the question (at most 1000 characters), not tuning values.
# Longer "words" are glued text, hashes or noise.
MAX_WORD_LENGTH = 40
MAX_QUERY_WORDS = 30

# Scripts whose combining marks are optional: removing them makes "malária" and "malaria", or the
# vowelled and unvowelled forms of an Arabic word, the same term. In other scripts a mark is part
# of the letter, so it stays: the vowel signs of Devanagari, and the "й" and "ё" of Cyrillic, which
# are letters of their own ("мой" and "мои" are different words). The script is read from the
# Unicode name of the character.
_OPTIONAL_MARK_SCRIPTS = frozenset({"LATIN", "GREEK", "ARABIC", "HEBREW"})


@lru_cache(maxsize=4096)
def _script(char: str) -> str:
    try:
        return unicodedata.name(char).split()[0]
    except ValueError:
        return ""


def normalise(text: str) -> str:
    """Case folded, compatibility forms expanded (ligatures, ordinals), optional marks removed."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    kept: list[str] = []
    base = ""
    for char in decomposed:
        if unicodedata.category(char) == "Mn":
            if _script(base) in _OPTIONAL_MARK_SCRIPTS:
                continue
        else:
            base = char
        kept.append(char)
    return unicodedata.normalize("NFC", "".join(kept))


def tokenize(text: str) -> list[str]:
    """The words of a text, normalised, in order."""
    return [word for word in _WORD.findall(normalise(text)) if len(word) <= MAX_WORD_LENGTH]


def compounds(text: str) -> list[str]:
    """The compound identifiers of a text, normalised, in order (with repeats)."""
    return [
        compound
        for compound in _COMPOUND.findall(normalise(text))
        if len(compound) <= MAX_WORD_LENGTH and _DIGIT.search(compound)
    ]


def has_digit(token: str) -> bool:
    return _DIGIT.search(token) is not None


def terms_of(text: str) -> Counter[str]:
    """Every word, compound identifier and pair of neighbouring words, with their counts.

    A pair is a rare, discriminating term of its own: in one document "artigo 2" was found in two
    chunks while "artigo" and "2" alone were in hundreds. Whether a pair is used in a search is
    decided at search time, from the statistics of the group.
    """
    tokens = tokenize(text)
    counts: Counter[str] = Counter(tokens)
    counts.update(compounds(text))
    counts.update(f"{first} {second}" for first, second in zip(tokens, tokens[1:], strict=False))
    return counts


@dataclass(frozen=True)
class Pair:
    """A pair of neighbouring words of a question."""

    term: str
    left: str
    right: str
    has_digit: bool  # one of the two words contains a digit


@dataclass(frozen=True)
class LexicalQuery:
    """What the lexical search looks for. Derived from the question, never used to embed it."""

    words: tuple[str, ...]
    compounds: tuple[str, ...]
    pairs: tuple[Pair, ...]

    @property
    def terms(self) -> list[str]:
        """Every term, words first, then compounds, then pairs."""
        return [*self.words, *self.compounds, *(pair.term for pair in self.pairs)]

    def __bool__(self) -> bool:
        return bool(self.words or self.compounds)


def build_lexical_query(question: str) -> LexicalQuery:
    """The distinct words, compounds and neighbouring pairs of a question, in order."""
    tokens = tokenize(question)[:MAX_QUERY_WORDS]
    words = tuple(dict.fromkeys(tokens))
    found = tuple(dict.fromkeys(compounds(question)))[:MAX_QUERY_WORDS]
    pairs: dict[str, Pair] = {}
    for left, right in zip(tokens, tokens[1:], strict=False):
        term = f"{left} {right}"
        pairs.setdefault(term, Pair(term, left, right, has_digit(left) or has_digit(right)))
    return LexicalQuery(words, found, tuple(pairs.values()))
