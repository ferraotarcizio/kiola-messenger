"""Markdown and JSON report of a benchmark run."""

import json
from collections import Counter
from collections.abc import Sequence
from typing import Any

from tests.rag_eval import analysis, metrics
from tests.rag_eval.analysis import QueryResult
from tests.rag_eval.pipelines import Admission, Pipeline

OVERALL_COLUMNS = (
    "recall@1", "recall@3", "recall@5", "recall@10", "precision@5", "mrr",
    "ndcg@5", "ndcg@10", "miss@5", "fpr", "fnr",
)  # fmt: skip
BREAKDOWN_COLUMNS = ("recall@5", "mrr", "ndcg@5", "miss@5", "fpr", "fnr")
MAX_FAILURES = 40


def fmt(value: float | None, digits: int = 3) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def _scores(
    results: Sequence[QueryResult],
    pipeline: Pipeline,
    admission: Admission,
    corpora: dict[str, dict[str, list[str]]],
) -> dict[str, float | None]:
    return analysis.evaluate(results, pipeline, admission, corpora[pipeline.name])


def _breakdown(
    title: str,
    key: Any,
    results: Sequence[QueryResult],
    pipelines: Sequence[Pipeline],
    admission: Admission,
    corpora: dict[str, dict[str, list[str]]],
    store: dict[str, Any],
) -> str:
    rows = []
    for pipeline in pipelines:
        mine = [r for r in results if r.pipeline == pipeline.name]
        for name, group in analysis.group_by(mine, key).items():
            scores = _scores(group, pipeline, admission, corpora)
            store.setdefault(title, {}).setdefault(pipeline.name, {})[name] = scores
            rows.append(
                [pipeline.name, name, str(len(group))] + [fmt(scores[c]) for c in BREAKDOWN_COLUMNS]
            )
    return f"### {title}\n\n" + table(["pipeline", "value", "queries", *BREAKDOWN_COLUMNS], rows)


def _curve_table(curve: Sequence[dict[str, float | None]]) -> str:
    columns = ("fpr", "fnr", "miss@5", "recall@5")
    rows = [[f"{row['min_similarity']:.2f}", *[fmt(row[c]) for c in columns]] for row in curve]
    return table(["min cosine", "FPR", "FNR", "miss@5", "recall@5"], rows)


def _failures(
    results: Sequence[QueryResult], pipeline: Pipeline, admission: Admission
) -> tuple[str, int]:
    rows = []
    total = 0
    for result in results:
        if not result.query.answerable:
            continue
        admitted = pipeline.admit(result.candidates, analysis.MAX_RESPONSES, admission)
        top = [item["content"] for item in admitted[:5]]
        if admitted and metrics.anchors_covered(top, result.query.anchors):
            continue
        total += 1
        if len(rows) < MAX_FAILURES:
            shown = "abstained" if not admitted else "top1: " + " ".join(top[0].split())[:70]
            sims = f"{result.top_similarity:.2f}" if result.top_similarity is not None else "-"
            rows.append(
                [
                    result.query.id,
                    result.pair,
                    result.query.text[:60],
                    sims,
                    shown.replace("|", "/"),
                ]
            )
    return table(["query", "pair", "question", "top cos", "result"], rows), total


def _false_positives(
    results: Sequence[QueryResult], pipeline: Pipeline, admission: Admission
) -> tuple[str, str]:
    """Why unanswerable queries were answered: the admission branch and the worst examples."""
    reasons: dict[str, Counter[str]] = {}
    examples: list[tuple[float, list[str]]] = []
    for result in results:
        if result.query.answerable:
            continue
        admitted = pipeline.admit(result.candidates, analysis.MAX_RESPONSES, admission)
        counter = reasons.setdefault(result.query.category, Counter())
        counter["queries"] += 1
        if admitted:
            counter["answered"] += 1
        for item in admitted:
            counter[f"chunks by {analysis.admission_reason(item, admission)}"] += 1
        if admitted:
            first = admitted[0]
            coverage = first["lexical_coverage"]
            examples.append(
                (
                    first["similarity"],
                    [
                        result.query.id,
                        result.query.text[:50],
                        f"{first['similarity']:.2f}",
                        "-" if coverage is None else f"{coverage:.2f}",
                        " ".join(first["content"].split())[:60].replace("|", "/"),
                    ],
                )
            )
    columns = ("queries", "answered", "chunks by cosine", "chunks by coverage", "chunks by both")
    rows = [
        [name, *[str(counter[c]) for c in columns]] for name, counter in sorted(reasons.items())
    ]
    worst = [row for _, row in sorted(examples, key=lambda e: -e[0])[:12]]
    return (
        table(["category", *columns], rows),
        table(["query", "question", "cosine", "coverage", "first chunk returned"], worst),
    )


def _per_query_row(
    result: QueryResult,
    pipeline: Pipeline,
    admission: Admission,
    corpora: dict[str, list[str]],
) -> dict[str, Any]:
    """The reciprocal rank, nDCG@5 and recall@5 of one query, with the gate and without it."""
    row: dict[str, Any] = {
        "category": result.query.category,
        "split": result.query.split,
        "answerable": result.query.answerable,
        "answered": bool(pipeline.admit(result.candidates, analysis.MAX_RESPONSES, admission)),
    }
    if not result.query.answerable:
        return row
    for name, gate in (("gate", admission), ("nogate", Admission(None, None))):
        o = analysis.outcome(result, pipeline, gate, corpora[result.query.group])
        row[f"mrr_{name}"] = metrics.reciprocal_rank(o.ranked, o.anchors)
        row[f"ndcg5_{name}"] = metrics.ndcg_at_k(o.ranked, o.anchors, 5, o.corpus)
        row[f"recall5_{name}"] = metrics.recall_at_k(o.ranked, o.anchors, 5)
    return row


def build(
    results: list[QueryResult],
    pipelines: Sequence[Pipeline],
    corpora: dict[str, dict[str, list[str]]],
    meta: dict[str, Any],
    split: str,
    admission: Admission,
) -> tuple[str, str]:
    chosen = [r for r in results if split == "all" or r.query.split == split]
    payload: dict[str, Any] = {"meta": meta}
    out: list[str] = [f"# Retrieval benchmark: {meta['name']}", ""]

    out += [
        f"- Run: {meta['started']}, model `{meta['model']}`, {meta['queries']} queries, "
        f"breakdowns over the split `{split}`.",
        f"- Machine: {meta['platform']}, {meta['cpu_count']} CPUs, Python {meta['python']}.",
        f"- Admission: cosine at least {admission.min_similarity} or coverage at least "
        f"{admission.min_coverage}. Up to {analysis.MAX_RESPONSES} chunks per query.",
        f"- Embedding cache: {meta['embedding_cache']['hits']} hits, "
        f"{meta['embedding_cache']['misses']} computed.",
        "",
        "## Corpus",
        "",
    ]
    rows = []
    for name, groups in meta["chunks"].items():
        for group, count in groups.items():
            rows.append([name, group, ", ".join(meta["groups"][group]), str(count)])
    out += [table(["pipeline", "group", "documents", "chunks"], rows), ""]

    # --- overall
    out += ["## Overall", ""]
    rows, ci_rows = [], []
    for pipeline in pipelines:
        mine = [r for r in results if r.pipeline == pipeline.name]
        for name in ("dev", "test", "all"):
            subset = [r for r in mine if name == "all" or r.query.split == name]
            scores = _scores(subset, pipeline, admission, corpora)
            payload.setdefault("overall", {}).setdefault(pipeline.name, {})[name] = scores
            rows.append(
                [pipeline.name, name, str(len(subset))] + [fmt(scores[c]) for c in OVERALL_COLUMNS]
            )
        values = analysis.per_query_values(
            [r for r in mine if split == "all" or r.query.split == split],
            pipeline,
            admission,
            corpora[pipeline.name],
        )
        for metric in ("recall@5", "mrr", "ndcg@5", "fnr", "fpr"):
            interval = metrics.bootstrap_mean(values.get(metric, []))
            if interval:
                ci_rows.append(
                    [
                        pipeline.name,
                        metric,
                        fmt(interval.estimate),
                        fmt(interval.low),
                        fmt(interval.high),
                    ]
                )
    out += [table(["pipeline", "split", "queries", *OVERALL_COLUMNS], rows), ""]
    out += [f"95% bootstrap intervals (split `{split}`):", ""]
    out += [table(["pipeline", "metric", "mean", "low", "high"], ci_rows), ""]

    # --- the value of every query, so that two runs can be compared with a paired bootstrap
    for pipeline in pipelines:
        mine = [r for r in results if r.pipeline == pipeline.name]
        payload.setdefault("per_query", {})[pipeline.name] = {
            r.query.id: _per_query_row(r, pipeline, admission, corpora[pipeline.name]) for r in mine
        }

    # --- breakdowns
    out += ["## Breakdowns", ""]
    for title, key in (
        ("By category", lambda r: r.query.category),
        ("By query language", lambda r: r.query.language),
        ("By domain of the answer", lambda r: r.domain),
        ("By language pair (question > document)", lambda r: r.pair),
    ):
        out += [_breakdown(title, key, chosen, pipelines, admission, corpora, payload), ""]

    # --- thresholds
    out += ["## Admission thresholds", ""]
    out += [
        "Top cosine similarity of the best candidate (percentiles 10 / 50 / 90). The gap between "
        "the answerable and the unanswerable rows is the room that a single threshold has.",
        "",
    ]
    for pipeline in pipelines:
        mine = [r for r in chosen if r.pipeline == pipeline.name]
        rows = analysis.top_similarity_table(mine)
        payload.setdefault("top_similarity", {})[pipeline.name] = rows
        out += [f"**{pipeline.name}**", "", table(["queries", "n", "p10 / p50 / p90"], rows), ""]
        same = [r for r in mine if not r.cross_lingual]
        cross = [r for r in mine if r.cross_lingual or not r.query.answerable]
        for label, subset, coverage in (
            ("all queries, coverage gate as in the baseline", mine, admission.min_coverage),
            ("same-language questions, cosine gate only", same, None),
            ("cross-lingual questions, cosine gate only", cross, None),
        ):
            curve = analysis.threshold_curve(subset, pipeline, corpora[pipeline.name], coverage)
            payload.setdefault("threshold_curves", {}).setdefault(pipeline.name, {})[label] = curve
            out += [f"Threshold sweep, {label}:", "", _curve_table(curve), ""]

    # --- why unanswerable queries are answered
    out += ["## Why unanswerable queries get an answer", ""]
    for pipeline in pipelines:
        mine = [r for r in chosen if r.pipeline == pipeline.name]
        by_branch, examples = _false_positives(mine, pipeline, admission)
        out += [
            f"**{pipeline.name}**: the branch of the admission rule that let each chunk through "
            "(cosine, lexical coverage or both), and the answered queries with the highest cosine.",
            "",
            by_branch,
            "",
            examples,
            "",
        ]

    # --- latency
    out += ["## Latency and memory", ""]
    rows = []
    for pipeline in pipelines:
        seconds = [r.seconds for r in results if r.pipeline == pipeline.name]
        p50, p95 = (metrics.percentile(seconds, q) * 1000 for q in (50, 95))
        rows.append([pipeline.name, f"{p50:.0f}", f"{p95:.0f}"])
        payload.setdefault("sql_latency_ms", {})[pipeline.name] = rows[-1][1:]
    out += ["Search without the question embedding (three SQL statements and Python), in ms:", ""]
    out += [table(["pipeline", "p50", "p95"], rows), ""]
    latency = meta.get("question_latency") or {}
    if latency:
        warm = latency["warm_seconds"]
        out += [
            "Question embedding (live, one process):",
            "",
            f"- cold (model load included): {latency['cold_seconds']:.1f} s",
            f"- warm: p50 {metrics.percentile(warm, 50) * 1000:.0f} ms, p95 "
            f"{metrics.percentile(warm, 95) * 1000:.0f} ms ({len(warm)} questions)",
            f"- resident memory: {fmt(latency['rss_mb_before_load'], 0)} MB before the load, "
            f"{fmt(latency['rss_mb_after_load'], 0)} MB after",
            "",
        ]

    # --- failures
    out += ["## Answerable queries that found no anchor in the first 5 chunks", ""]
    for pipeline in pipelines:
        mine = [r for r in chosen if r.pipeline == pipeline.name]
        failures, total = _failures(mine, pipeline, admission)
        payload.setdefault("failures", {})[pipeline.name] = total
        out += [
            f"**{pipeline.name}**: {total} of {sum(r.query.answerable for r in mine)}",
            "",
            failures,
            "",
        ]

    return "\n".join(out), json.dumps(payload, indent=1, ensure_ascii=False, default=str)
