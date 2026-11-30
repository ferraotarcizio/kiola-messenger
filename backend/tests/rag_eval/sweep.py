"""Sweep one setting over the `dev` split and write a table (Requirement 16.5).

    python -m tests.rag_eval.sweep --name pair-ratio --setting RAG_PAIR_MAX_DF_RATIO \
        --values 0.1,0.2,0.3,0.5,1.0

The corpus is loaded once and every value is searched in turn. The sweep reads the `dev` split
only: a setting is tuned on `dev` and reported on `test` (by `run.py`), never the other way. The
baseline pipeline is shown as the first row for reference.

`--set NAME=VALUE` fixes other settings during the sweep. `off` switches a threshold off.
"""

import argparse
import os
import sys
import time
from typing import Any

from tests.rag_eval import analysis, dataset, metrics
from tests.rag_eval.pipelines import Admission
from tests.rag_eval.run import REPORTS, apply_settings, open_benchmark, search_all

COLUMNS = ("recall@5", "mrr", "ndcg@5", "miss@5", "fpr", "fnr")
RANKING_COLUMNS = ("recall@5", "mrr", "ndcg@5")  # measured with the admission switched off
FOCUS_CATEGORIES = (
    "short_generic",
    "misspelled",
    "acronym_identifier",
    "factual",
    "out_of_context_hard",
)


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.3f}"


def _row(label: str, results: list[analysis.QueryResult], bench: Any, pipeline: Any) -> list[str]:
    corpora = bench.corpora[pipeline.name]
    scores = analysis.evaluate(results, pipeline, Admission(), corpora)
    ranking = analysis.evaluate(results, pipeline, Admission(None, None), corpora)
    row = [label, *[_fmt(scores[c]) for c in COLUMNS], *[_fmt(ranking[c]) for c in RANKING_COLUMNS]]
    for category in FOCUS_CATEGORIES:
        subset = [r for r in results if r.query.category == category]
        sub = analysis.evaluate(subset, pipeline, Admission(), corpora)
        row.append(_fmt(sub["fpr"] if category.startswith("out_of_context") else sub["recall@5"]))
    return row


def _ranking_values(
    results: list[analysis.QueryResult], pipeline: Any, bench: Any
) -> list[float | None]:
    """Reciprocal rank of every query with the admission switched off (None if unanswerable)."""
    corpora = bench.corpora[pipeline.name]
    values: list[float | None] = []
    for result in results:
        o = analysis.outcome(result, pipeline, Admission(None, None), corpora[result.query.group])
        values.append(metrics.reciprocal_rank(o.ranked, o.anchors) if o.answerable else None)
    return values


def _differences(per_query: dict[str, list[float | None]]) -> list[str]:
    """Paired 95% intervals of the MRR (no gate) of every value against the first one."""
    labels = list(per_query)
    if len(labels) < 2:
        return []
    lines = [f"MRR without the gate, difference against `{labels[0]}` (paired bootstrap, 95%):", ""]
    for label in labels[1:]:
        interval = metrics.paired_bootstrap(per_query[labels[0]], per_query[label])
        if interval:
            mark = "yes" if interval.excludes_zero else "no"
            lines.append(
                f"- `{label}`: {interval.estimate:+.3f} [{interval.low:+.3f}, {interval.high:+.3f}]"
                f", excludes zero: {mark}"
            )
    return [*lines, ""]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--setting", required=True, help="the setting to sweep, e.g. RAG_...")
    parser.add_argument("--values", required=True, help="separated by --separator")
    parser.add_argument("--separator", default=",", help="use ; when a value holds commas")
    parser.add_argument("--pipeline", default="proposed")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE")
    args = parser.parse_args(argv)
    apply_settings(args.set)

    names = ["baseline"] if args.pipeline == "baseline" else ["baseline", args.pipeline]
    rows: list[list[str]] = []
    per_query: dict[str, list[float | None]] = {}
    with open_benchmark(names) as bench:
        by_name = {p.name: p for p in bench.pipelines}
        dev = lambda rs: [r for r in rs if r.query.split == "dev"]  # noqa: E731
        base = by_name["baseline"]
        rows.append(_row("baseline", dev(search_all(bench, base)), bench, base))
        if args.pipeline != "baseline":
            pipeline = by_name[args.pipeline]
            for value in args.values.split(args.separator):
                os.environ[args.setting] = value.strip()
                started = time.perf_counter()
                results = dev(search_all(bench, pipeline))
                print(
                    f"{args.setting}={value}: {time.perf_counter() - started:.1f} s",
                    file=sys.stderr,
                )
                label = f"{args.setting}={value.strip()}"
                rows.append(_row(label, results, bench, pipeline))
                per_query[label] = _ranking_values(results, pipeline, bench)
    headers = [
        "setting",
        *COLUMNS,
        *[f"{c} (no gate)" for c in RANKING_COLUMNS],
        *[("FPR " if c.startswith("out_of") else "R@5 ") + c for c in FOCUS_CATEGORIES],
    ]
    lines = [
        f"# Sweep: {args.name}",
        "",
        f"Split `dev` ({sum(1 for q in dataset.load_queries() if q.split == 'dev')} queries). "
        f"Fixed settings: {', '.join(args.set) or 'none'}.",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
        *["| " + " | ".join(row) + " |" for row in rows],
        "",
        *_differences(per_query),
    ]
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"sweep-{args.name}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"report: {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
