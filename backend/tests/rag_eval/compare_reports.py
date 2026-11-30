"""Compare two benchmark reports query by query, with a paired bootstrap.

    python -m tests.rag_eval.compare_reports reports/a.json reports/b.json [--split dev]

Both reports must hold the same queries. The difference is `b - a`. The metrics are measured with
the admission rule (what a user sees) and without it (the quality of the ranking alone).
"""

import argparse
import json
from pathlib import Path

from tests.rag_eval import metrics

METRICS = (
    ("mrr_nogate", "MRR, ranking alone"),
    ("ndcg5_nogate", "nDCG@5, ranking alone"),
    ("recall5_nogate", "recall@5, ranking alone"),
    ("mrr_gate", "MRR, with the gate"),
    ("recall5_gate", "recall@5, with the gate"),
)


def _load(path: str, pipeline: str | None) -> dict:
    data = json.loads(Path(path).read_text("utf-8"))["per_query"]
    return data[pipeline] if pipeline else next(iter(data.values()))


def compare(a: dict, b: dict, split: str, categories: list[str] | None = None) -> list[str]:
    ids = [
        q
        for q in a
        if q in b
        and (split == "all" or a[q]["split"] == split)
        and (not categories or a[q]["category"] in categories)
    ]
    lines = []
    for key, label in METRICS:
        first = [a[q].get(key) for q in ids if a[q]["answerable"]]
        second = [b[q].get(key) for q in ids if b[q]["answerable"]]
        interval = metrics.paired_bootstrap(first, second)
        if interval:
            mark = "yes" if interval.excludes_zero else "no"
            lines.append(
                f"- {label}: {interval.estimate:+.3f} [{interval.low:+.3f}, {interval.high:+.3f}],"
                f" excludes zero: {mark}"
            )
    wrong = [q for q in ids if not a[q]["answerable"]]
    if wrong:
        fa = sum(a[q]["answered"] for q in wrong) / len(wrong)
        fb = sum(b[q]["answered"] for q in wrong) / len(wrong)
        lines.append(f"- false positive rate: {fa:.3f} -> {fb:.3f} ({len(wrong)} queries)")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("first")
    parser.add_argument("second")
    parser.add_argument("--split", default="dev", choices=["all", "dev", "test"])
    parser.add_argument("--first-pipeline")
    parser.add_argument("--second-pipeline")
    parser.add_argument("--category", action="append")
    args = parser.parse_args()
    a = _load(args.first, args.first_pipeline)
    b = _load(args.second, args.second_pipeline)
    print(f"{args.first} -> {args.second} (split {args.split})")
    print("\n".join(compare(a, b, args.split, args.category)))


if __name__ == "__main__":
    main()
