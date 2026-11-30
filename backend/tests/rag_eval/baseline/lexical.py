"""Language-neutral terms for the keyword half of the hybrid search.

The same functions normalise the text of a chunk (at ingestion) and the text of a question (at
search), so both sides always produce the same terms.

A term is a word, or a pair of neighbouring words, in lower case and without accents. There is
no stemming, no stop-word list and no rule tied to a language or a subject: how common a term
is gets decided later, from the statistics of the group itself (BM25 in `search.py`). This works
for any language written with spaces. It does not match word endings and it does not suit
languages written without spaces.
"""
import re
import unicodedata
from collections import Counter

_WORD = re.compile(r"\w+")

# Longer "words" are glued text, hashes or noise. They would only bloat the index.
MAX_WORD_LENGTH = 40
# A question is at most 1000 characters, so this only guards the size of the SQL parameter.
MAX_QUERY_WORDS = 30


def fold(text: str) -> str:
    """Lower case, without accents and with compatibility forms expanded (ligatures, ordinals)."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def tokenize(text: str) -> list[str]:
    """The words of a text, folded, in order."""
    return [word for word in _WORD.findall(fold(text)) if len(word) <= MAX_WORD_LENGTH]


def terms_of(tokens: list[str]) -> Counter[str]:
    """Every word and every pair of neighbouring words, with the number of times it appears.

    A pair is a rare, discriminating term of its own (for example "artigo 2" against the very
    common "artigo" and "2"), and finding it needs no knowledge of the subject.
    """
    counts: Counter[str] = Counter(tokens)
    counts.update(f"{first} {second}" for first, second in zip(tokens, tokens[1:], strict=False))
    return counts


def query_terms(question: str) -> list[str]:
    """The distinct terms of a question, in order of appearance (words first, then pairs)."""
    tokens = tokenize(question)[:MAX_QUERY_WORDS]
    return list(terms_of(tokens))
