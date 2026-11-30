"""Retrieval metrics of the benchmark (pure Python, no model and no database).

Relevance is judged by **anchors**: verbatim text spans that a correct answer must contain. An
anchor is a tuple of alternatives, and it is covered when any alternative occurs in the chunk.
Chunks are compared after `normalise`, so relevance never depends on the chunk boundaries, the
case, the accents, the punctuation or the line breaks of the extractor.

Definitions (K is the cut-off):

* Recall@K: anchors covered by the union of the first K chunks / anchors of the query.
* Precision@K: chunks with at least one anchor among the first `min(K, returned)` chunks /
  `min(K, returned)`. It is `None` when nothing was returned: that query is an abstention and is
  counted by the false negative rate, not by precision.
* Reciprocal rank: 1 / rank of the first chunk that holds an anchor, 0 when there is none.
* nDCG@K: the gain of a chunk is the number of anchors it covers that no better-ranked chunk
  covered. The ideal list is built greedily from the chunks of the pipeline's own corpus (the
  chunk that covers most uncovered anchors first), so a pipeline that puts two anchors in one
  chunk is not punished. Without a corpus the ideal is one anchor per chunk.
* False positive rate: unanswerable queries that return at least one chunk / unanswerable queries.
* False negative rate (abstention): answerable queries that return nothing / answerable queries.
* Miss rate@K: answerable queries that return chunks, none with an anchor in the first K /
  answerable queries.
"""

import math
import random
import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass

# An anchor is a tuple of alternative spans: any one of them covers it.
Anchor = tuple[str, ...]

DEFAULT_KS = (1, 3, 5, 10)


def normalise(text: str) -> str:
    """Case folded, without accents, punctuation as single spaces, white space collapsed."""
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(ch for ch in folded if unicodedata.category(ch) != "Mn")
    return " ".join(re.sub(r"[\W_]+", " ", folded).split())


def _padded(text: str) -> str:
    return f" {normalise(text)} "


def anchors_covered(chunks: Sequence[str], anchors: Sequence[Anchor]) -> set[int]:
    """The indexes of the anchors that occur, as whole words, in at least one chunk."""
    padded_chunks = [_padded(chunk) for chunk in chunks]
    covered: set[int] = set()
    for index, anchor in enumerate(anchors):
        spans = [_padded(span) for span in anchor]
        if any(span in chunk for chunk in padded_chunks for span in spans):
            covered.add(index)
    return covered


def _chunk_covers(chunk: str, anchors: Sequence[Anchor]) -> set[int]:
    return anchors_covered([chunk], anchors)


def recall_at_k(ranked: Sequence[str], anchors: Sequence[Anchor], k: int) -> float:
    if not anchors:
        raise ValueError("Recall is undefined for a query without anchors.")
    return len(anchors_covered(ranked[:k], anchors)) / len(anchors)


def precision_at_k(ranked: Sequence[str], anchors: Sequence[Anchor], k: int) -> float | None:
    top = ranked[:k]
    if not top:
        return None
    relevant = sum(1 for chunk in top if _chunk_covers(chunk, anchors))
    return relevant / len(top)


def reciprocal_rank(ranked: Sequence[str], anchors: Sequence[Anchor]) -> float:
    for position, chunk in enumerate(ranked, start=1):
        if _chunk_covers(chunk, anchors):
            return 1.0 / position
    return 0.0


def _ideal_gains(corpus: Sequence[str], anchors: Sequence[Anchor], k: int) -> list[int]:
    """Greedy cover of the anchors with the chunks of the corpus, as a list of gains."""
    uncovered = set(range(len(anchors)))
    per_chunk = [_chunk_covers(chunk, anchors) for chunk in corpus]
    gains: list[int] = []
    while uncovered and len(gains) < k:
        best = max((covers & uncovered for covers in per_chunk), key=len, default=set())
        if not best:
            break  # the remaining anchors are not in any chunk of this corpus
        gains.append(len(best))
        uncovered -= best
    return gains


def _dcg(gains: Sequence[int]) -> float:
    return sum(gain / math.log2(position + 1) for position, gain in enumerate(gains, start=1))


def ndcg_at_k(
    ranked: Sequence[str],
    anchors: Sequence[Anchor],
    k: int,
    corpus: Sequence[str] | None = None,
) -> float:
    if not anchors:
        raise ValueError("nDCG is undefined for a query without anchors.")
    seen: set[int] = set()
    gains: list[int] = []
    for chunk in ranked[:k]:
        new = _chunk_covers(chunk, anchors) - seen
        gains.append(len(new))
        seen |= new
    ideal = [1] * min(k, len(anchors)) if corpus is None else _ideal_gains(corpus, anchors, k)
    ideal_dcg = _dcg(ideal)
    return 0.0 if ideal_dcg == 0 else _dcg(gains) / ideal_dcg


@dataclass(frozen=True)
class Outcome:
    """What one pipeline returned for one query."""

    answerable: bool
    ranked: tuple[str, ...]  # the texts of the returned chunks, best first
    anchors: tuple[Anchor, ...] = ()
    corpus: tuple[str, ...] | None = None  # every chunk of the group, for the ideal nDCG


def false_positive_rate(outcomes: Sequence[Outcome]) -> float | None:
    unanswerable = [o for o in outcomes if not o.answerable]
    if not unanswerable:
        return None
    return sum(1 for o in unanswerable if o.ranked) / len(unanswerable)


def false_negative_rate(outcomes: Sequence[Outcome]) -> float | None:
    answerable = [o for o in outcomes if o.answerable]
    if not answerable:
        return None
    return sum(1 for o in answerable if not o.ranked) / len(answerable)


def miss_rate_at_k(outcomes: Sequence[Outcome], k: int) -> float | None:
    answerable = [o for o in outcomes if o.answerable]
    if not answerable:
        return None
    misses = sum(1 for o in answerable if o.ranked and not anchors_covered(o.ranked[:k], o.anchors))
    return misses / len(answerable)


def per_query(
    outcomes: Sequence[Outcome], metric: Callable[[Outcome], float | None]
) -> list[float | None]:
    """One value per outcome (None when the metric is undefined for it), for the bootstrap."""
    return [metric(outcome) for outcome in outcomes]


def mean(values: Sequence[float | None]) -> float | None:
    """The mean of the defined values, or None when there are none."""
    defined = [value for value in values if value is not None]
    return sum(defined) / len(defined) if defined else None


def evaluate(
    outcomes: Sequence[Outcome], ks: Sequence[int] = DEFAULT_KS
) -> dict[str, float | None]:
    """Every metric of this module for a set of queries, as a flat dictionary."""
    answerable = [o for o in outcomes if o.answerable]
    result: dict[str, float | None] = {
        "queries": float(len(outcomes)),
        "answerable": float(len(answerable)),
    }
    for k in ks:
        result[f"recall@{k}"] = mean([recall_at_k(o.ranked, o.anchors, k) for o in answerable])
        result[f"precision@{k}"] = mean(
            [precision_at_k(o.ranked, o.anchors, k) for o in answerable]
        )
        result[f"ndcg@{k}"] = mean(
            [ndcg_at_k(o.ranked, o.anchors, k, o.corpus) for o in answerable]
        )
        result[f"miss@{k}"] = miss_rate_at_k(outcomes, k)
    result["mrr"] = mean([reciprocal_rank(o.ranked, o.anchors) for o in answerable])
    result["fpr"] = false_positive_rate(outcomes)
    result["fnr"] = false_negative_rate(outcomes)
    return result


def percentile(values: Sequence[float], q: float) -> float:
    """The q-th percentile (0 to 100) with linear interpolation between ranks."""
    if not values:
        raise ValueError("Percentile of an empty list.")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


@dataclass(frozen=True)
class Interval:
    estimate: float
    low: float
    high: float

    @property
    def excludes_zero(self) -> bool:
        return self.low > 0 or self.high < 0


def paired_bootstrap(
    first: Sequence[float | None],
    second: Sequence[float | None],
    iterations: int = 2000,
    seed: int = 0,
    confidence: float = 0.95,
) -> Interval | None:
    """Interval of `mean(second) - mean(first)` over queries, resampling queries with repeats.

    The two lists hold one value per query, in the same order. A query with no value in either
    list is dropped. Returns None when no query is left.
    """
    if len(first) != len(second):
        raise ValueError("The two lists must have one value per query.")
    pairs = [(a, b) for a, b in zip(first, second, strict=True) if a is not None and b is not None]
    if not pairs:
        return None
    differences = [b - a for a, b in pairs]
    rng = random.Random(seed)
    size = len(differences)
    means = sorted(
        sum(differences[rng.randrange(size)] for _ in range(size)) / size for _ in range(iterations)
    )
    tail = (1 - confidence) / 2
    low = means[int(tail * iterations)]
    high = means[min(iterations - 1, int((1 - tail) * iterations))]
    return Interval(sum(differences) / size, low, high)


def bootstrap_mean(
    values: Sequence[float | None], iterations: int = 2000, seed: int = 0, confidence: float = 0.95
) -> Interval | None:
    """Interval of the mean of one pipeline (the second list of `paired_bootstrap` against 0)."""
    defined = [v for v in values if v is not None]
    return paired_bootstrap([0.0] * len(defined), defined, iterations, seed, confidence)
