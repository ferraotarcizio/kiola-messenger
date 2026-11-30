"""Load one reranker model, score a few pairs and print time and memory (information only).

Run: `python -m tests.rag_eval.rerank_probe <model>`.
"""

import logging
import sys
import time

from app.integrations.reranker import client

logging.basicConfig(level=logging.INFO)


def _rss_mb() -> float:
    with open("/proc/self/status") as status:
        for line in status:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    return 0.0


def main() -> None:
    import os

    os.environ["RAG_RERANKER_MODEL"] = sys.argv[1]
    passages = [
        "Malaria is a disease caused by Plasmodium parasites and spread by mosquitoes.",
        "The warranty lasts twenty-four months from the date of purchase.",
        "Contents. Introduction 1. Methods 4. Results 9.",
    ]
    if "--with-embedder" in sys.argv:
        from app.integrations.embeddings import client as embeddings

        embeddings.embed_question("warm up")
        print(f"embedder loaded, rss {_rss_mb():.0f} MB")
    before = _rss_mb()
    started = time.perf_counter()
    try:
        scores = client.score("What is malaria?", passages)
    except client.RerankerError as exc:
        print("FAILED:", exc, "cause:", repr(exc.__cause__))
        raise
    print(f"first call (load + score): {time.perf_counter() - started:.1f} s")
    print(f"rss {before:.0f} MB -> {_rss_mb():.0f} MB")
    print("scores", [round(s, 4) for s in scores])
    started = time.perf_counter()
    client.score("What is malaria?", passages * 7)
    print(f"21 pairs, warm: {time.perf_counter() - started:.2f} s")


if __name__ == "__main__":
    main()
