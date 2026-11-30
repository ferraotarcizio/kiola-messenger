"""From the raw results of a benchmark run to the tables of the report (no database, no model)."""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from tests.rag_eval import dataset, metrics
from tests.rag_eval.dataset import DocumentInfo, Query
from tests.rag_eval.pipelines import Admission, Pipeline

MAX_RESPONSES = 10
SIMILARITY_GRID = tuple(round(0.30 + 0.05 * step, 2) for step in range(0, 11))  # 0.30 .. 0.80


@dataclass
class QueryResult:
    """What one pipeline found for one query, before the admission rule."""

    query: Query
    pipeline: str
    candidates: list[dict[str, Any]]
    seconds: float
    holders: list[DocumentInfo] = field(default_factory=list)  # documents that hold the anchors

    @property
    def top_similarity(self) -> float | None:
        similarities = [c["similarity"] for c in self.candidates]
        return max(similarities) if similarities else None

    @property
    def pair(self) -> str:
        """`pt>pt` (same language) or `en>pt` (cross-lingual). `-` when nothing is expected."""
        if not self.holders:
            return "-"
        languages = {holder.language for holder in self.holders}
        return f"{self.query.language}>{'/'.join(sorted(languages))}"

    @property
    def cross_lingual(self) -> bool:
        return bool(self.holders) and all(h.language != self.query.language for h in self.holders)

    @property
    def domain(self) -> str:
        return self.holders[0].domain if self.holders else "-"


def anchor_holders(query: Query) -> list[DocumentInfo]:
    """The documents of the query's group in which some anchor alternative occurs."""
    from tests.rag_eval.metrics import normalise

    holders: list[DocumentInfo] = []
    for doc_id in dataset.groups()[query.group]:
        text = f" {normalise(dataset.pdf_text(doc_id))} "
        spans = [f" {normalise(span)} " for anchor in query.anchors for span in anchor]
        if any(span in text for span in spans):
            holders.append(dataset.document(doc_id))
    return holders


def outcome(
    result: QueryResult,
    pipeline: Pipeline,
    admission: Admission,
    corpus: Sequence[str],
) -> metrics.Outcome:
    admitted = pipeline.admit(result.candidates, MAX_RESPONSES, admission)
    return metrics.Outcome(
        answerable=result.query.answerable,
        ranked=tuple(item["content"] for item in admitted),
        anchors=result.query.anchors,
        corpus=tuple(corpus),
    )


def _selected(results: Sequence[QueryResult], split: str) -> list[QueryResult]:
    return [r for r in results if split == "all" or r.query.split == split]


def evaluate(
    results: Sequence[QueryResult],
    pipeline: Pipeline,
    admission: Admission,
    corpora: dict[str, Sequence[str]],
) -> dict[str, float | None]:
    outcomes = [outcome(r, pipeline, admission, corpora[r.query.group]) for r in results]
    return metrics.evaluate(outcomes)


def per_query_values(
    results: Sequence[QueryResult],
    pipeline: Pipeline,
    admission: Admission,
    corpora: dict[str, Sequence[str]],
) -> dict[str, list[float | None]]:
    """One value per query for the metrics that are compared with the bootstrap."""
    values: dict[str, list[float | None]] = defaultdict(list)
    for result in results:
        o = outcome(result, pipeline, admission, corpora[result.query.group])
        if o.answerable:
            values["recall@5"].append(metrics.recall_at_k(o.ranked, o.anchors, 5))
            values["mrr"].append(metrics.reciprocal_rank(o.ranked, o.anchors))
            values["ndcg@5"].append(metrics.ndcg_at_k(o.ranked, o.anchors, 5, o.corpus))
            values["fnr"].append(0.0 if o.ranked else 1.0)
        else:
            values["fpr"].append(1.0 if o.ranked else 0.0)
    return values


def group_by(
    results: Sequence[QueryResult], key: Callable[[QueryResult], str]
) -> dict[str, list[QueryResult]]:
    groups: dict[str, list[QueryResult]] = defaultdict(list)
    for result in results:
        groups[key(result)].append(result)
    return dict(sorted(groups.items()))


def threshold_curve(
    results: Sequence[QueryResult],
    pipeline: Pipeline,
    corpora: dict[str, Sequence[str]],
    coverage: float | None,
) -> list[dict[str, float | None]]:
    """FPR, FNR, miss@5 and recall@5 for each cosine threshold, with the coverage gate fixed."""
    rows = []
    for value in SIMILARITY_GRID:
        scores = evaluate(results, pipeline, Admission(value, coverage), corpora)
        rows.append(
            {
                "min_similarity": value,
                **{k: scores[k] for k in ("fpr", "fnr", "miss@5", "recall@5")},
            }
        )
    return rows


def admission_reason(item: dict[str, Any], admission: Admission) -> str:
    """Which branch of the admission rule let a candidate through."""
    by_cosine = (
        admission.min_similarity is not None and item["similarity"] >= admission.min_similarity
    )
    coverage = item["lexical_coverage"]
    by_coverage = (
        admission.min_coverage is not None
        and coverage is not None
        and coverage >= admission.min_coverage
    )
    if by_cosine and by_coverage:
        return "both"
    return "cosine" if by_cosine else "coverage" if by_coverage else "none"


def percentile_text(values: Sequence[float]) -> str:
    if not values:
        return "n/a"
    return " / ".join(f"{metrics.percentile(values, q):.2f}" for q in (10, 50, 90))


def top_similarity_table(results: Sequence[QueryResult]) -> list[list[str]]:
    """Top cosine of answerable and unanswerable queries, by kind: the evidence for a threshold."""
    kinds = {
        "answerable, same language": [
            r for r in results if r.query.answerable and not r.cross_lingual
        ],
        "answerable, cross-lingual": [r for r in results if r.cross_lingual],
        "unanswerable": [r for r in results if not r.query.answerable],
    }
    rows = []
    for name, group in kinds.items():
        values = [r.top_similarity for r in group if r.top_similarity is not None]
        rows.append([name, str(len(group)), percentile_text(values)])
    return rows
