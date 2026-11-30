"""Compare the `overall` metrics of two report files (a reproducibility check).

    python -m tests.rag_eval.compare_runs reports/a.json reports/b.json
"""
import json
import sys
from pathlib import Path


def main(first: str, second: str) -> int:
    a = json.loads(Path(first).read_text("utf-8"))["overall"]
    b = json.loads(Path(second).read_text("utf-8"))["overall"]
    differences = []
    for pipeline, splits in a.items():
        for split, scores in splits.items():
            for metric, value in scores.items():
                other = b.get(pipeline, {}).get(split, {}).get(metric)
                if value != other:
                    differences.append(f"{pipeline}/{split}/{metric}: {value} != {other}")
    print("\n".join(differences) if differences else "identical")
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
