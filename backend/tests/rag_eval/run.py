"""Run the retrieval benchmark and write a report.

From `backend/` (inside the `backend` container, which has the model cache and the database):

    python -m tests.rag_eval.run --name baseline --pipelines baseline

The run uses the `kiola_test` database inside a transaction that is rolled back at the end, so
nothing is left behind. Embeddings are cached in `tests/rag_eval/.cache/`: the first run embeds
the whole corpus (several minutes on a CPU), the next ones read the cache.

The benchmark is not part of the default test run (Requirement 16.1).
"""

import argparse
import os
import platform
import sys
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Importing the test configuration points DATABASE_URL at the test database (and refuses any
# other database) before any `app` module is imported.
from tests import conftest
from tests.rag_eval import analysis, dataset, report
from tests.rag_eval.embedding_cache import EmbeddingCache, ScoreCache
from tests.rag_eval.pipelines import PIPELINES, Admission, Pipeline

REPORTS = Path(__file__).parent / "reports"
CHUNK_NAMESPACE = uuid.UUID("5d0c3a52-7c1e-4e36-9a5e-3b0f6a9d1c11")


def _chunk_id(pipeline: str, doc_id: str, index: int) -> uuid.UUID:
    """A fixed id whose order depends on the chunk only, not on the pipeline.

    Ties are broken by id (Property 10). If two pipelines store the same chunk under ids that sort
    differently, the same tie is decided differently and the difference looks like an effect of the
    pipeline. The first 14 bytes come from the document and the index, so every pipeline sorts its
    chunks the same way. The last two bytes keep the ids of different pipelines apart.
    """
    base = uuid.uuid5(CHUNK_NAMESPACE, f"{doc_id}/{index}").bytes[:14]
    marker = (sum(map(ord, pipeline)) % 65536).to_bytes(2, "big")
    return uuid.UUID(bytes=base + marker)


def _rss_mb() -> float | None:

    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        return None
    return None


def _prepare_engine():  # noqa: ANN202
    conftest._create_database_if_missing(conftest.TEST_DATABASE_URL)
    conftest._upgrade_to_head(conftest.TEST_DATABASE_URL)
    from app.db.session import engine

    conftest.assert_test_database(engine.url)
    return engine


def _load_group(
    db: Any,
    tenant: Any,
    group: Any,
    doc_ids: list[str],
    pipeline: Pipeline,
    cache: EmbeddingCache,
    model: str,
    embed: Any,
) -> list[str]:
    """Ingest the documents of one benchmark group into a scratch group. Returns the chunk texts."""
    from sqlalchemy import insert

    from app.modules.rag_infra.models import DocumentChunk, DocumentChunkTerm
    from tests.rag_factory import make_document

    texts: list[str] = []
    for doc_id in doc_ids:
        info = dataset.document(doc_id)
        chunks = pipeline.prepare(info.path.read_bytes())
        vectors = cache.embed(
            "doc", [c.embed_text for c in chunks], embed, model, label=f"{pipeline.name}/{doc_id}"
        )
        document = make_document(
            db,
            tenant,
            group=group,
            filename=f"{doc_id}.pdf",
            chunk_count=len(chunks),
            processed_chunks=len(chunks),
        )
        chunk_rows, term_rows = [], []
        for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
            # Ties are broken by id (Property 10), so ids must not change from run to run.
            chunk_id = _chunk_id(pipeline.name, doc_id, index)
            chunk_rows.append(
                {
                    "id": chunk_id,
                    "document_id": document.id,
                    "institution_id": document.institution_id,
                    "group_id": document.group_id,
                    "chunk_index": index,
                    "content": chunk.content,
                    "token_count": chunk.token_count,
                    "embedding": vector,
                    **chunk.extra,
                }
            )
            term_rows.extend(
                {
                    "chunk_id": chunk_id,
                    "institution_id": document.institution_id,
                    "group_id": document.group_id,
                    "term": term,
                    "tf": count,
                }
                for term, count in chunk.terms.items()
            )
            texts.append(chunk.content)
        db.execute(insert(DocumentChunk), chunk_rows)
        db.execute(insert(DocumentChunkTerm), term_rows)
        db.commit()
    return texts


def _measure_question_latency(queries: list[dataset.Query], sample: int) -> dict[str, Any]:
    """Time the live embedding of questions: the first call after a release is the cold one."""
    from app.integrations.embeddings import client

    if sample <= 0:
        return {}
    chosen = [queries[i * len(queries) // sample].text for i in range(sample)]
    client.release_model()
    rss_before = _rss_mb()
    timings = []
    for text in chosen:
        started = time.perf_counter()
        client.embed_question(text)
        timings.append(time.perf_counter() - started)
    return {
        "cold_seconds": timings[0],
        "warm_seconds": timings[1:],
        "rss_mb_before_load": rss_before,
        "rss_mb_after_load": _rss_mb(),
    }


@contextmanager
def _cached_reranker() -> Iterator[None]:
    """Score cache around the reranker, unless `RAG_RERANK_CACHE=off` (to time the reranker)."""
    from app.integrations.reranker import client as reranker

    if os.getenv("RAG_RERANK_CACHE", "on").lower() == "off":
        yield
        return
    original = reranker.score
    reranker.score = ScoreCache().wrap(original, reranker.model_name)
    try:
        yield
    finally:
        reranker.score = original


@dataclass
class Bench:
    """A loaded benchmark: the scratch groups hold the chunks of every pipeline."""

    db: Any
    queries: list[dataset.Query]
    vectors: list[list[float]]
    pipelines: list[Pipeline]
    corpora: dict[str, dict[str, list[str]]]  # pipeline -> group -> chunk texts
    tenants: dict[str, Any]  # pipeline -> its tenant
    scratch: dict[str, dict[str, Any]]  # pipeline -> benchmark group -> scratch group
    cache: EmbeddingCache
    model: str


@contextmanager
def open_benchmark(pipeline_names: list[str], limit: int = 0) -> Iterator[Bench]:
    """Load the corpus of every pipeline into scratch groups of the (rolled back) test database."""
    from app.integrations.embeddings import client
    from tests.rag_factory import make_tenant

    pipelines = [PIPELINES[name]() for name in pipeline_names]
    queries = dataset.load_queries()
    if limit:
        queries = queries[:limit]
    group_ids = sorted({q.group for q in queries})
    model = client.model_name()
    cache = EmbeddingCache()
    engine = _prepare_engine()
    with conftest.rollback_session(engine) as db:
        print(f"{len(queries)} queries, groups {group_ids}, model {model}", file=sys.stderr)
        vectors = cache.embed(
            "query",
            [q.text for q in queries],
            lambda texts: [client.embed_question(t) for t in texts],
            model,
            salt=client.QUERY_TASK,
            label="questions",
        )
        bench = Bench(db, queries, vectors, pipelines, {}, {}, {}, cache, model)
        for pipeline in pipelines:
            tenant = make_tenant(db, tuple(group_ids))
            bench.tenants[pipeline.name] = tenant
            bench.scratch[pipeline.name] = dict(zip(group_ids, tenant.groups, strict=True))
            bench.corpora[pipeline.name] = {
                group_id: _load_group(
                    db,
                    tenant,
                    bench.scratch[pipeline.name][group_id],
                    dataset.groups()[group_id],
                    pipeline,
                    cache,
                    model,
                    client.embed_documents,
                )
                for group_id in group_ids
            }
        with _cached_reranker():
            yield bench


def search_all(bench: Bench, pipeline: Pipeline) -> list[analysis.QueryResult]:
    """Run every query through a pipeline with the settings that are in the environment now."""
    tenant = bench.tenants[pipeline.name]
    scratch = bench.scratch[pipeline.name]
    results = []
    for query, vector in zip(bench.queries, bench.vectors, strict=True):
        started = time.perf_counter()
        found = pipeline.candidates(
            bench.db, tenant.institution.id, scratch[query.group].id, query.text, vector
        )
        seconds = time.perf_counter() - started
        results.append(
            analysis.QueryResult(
                query, pipeline.name, found, seconds, analysis.anchor_holders(query)
            )
        )
    return results


def apply_settings(assignments: list[str]) -> None:
    """Set `NAME=value` pairs in the environment (the settings are read from it)."""
    for assignment in assignments:
        name, _, value = assignment.partition("=")
        os.environ[name.strip()] = value.strip()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--name", default="run", help="name of the report files")
    parser.add_argument("--pipelines", default="baseline", help="comma separated")
    parser.add_argument("--split", default="all", choices=["all", *dataset.SPLITS])
    parser.add_argument("--latency-sample", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0, help="first N queries only (smoke test)")
    parser.add_argument(
        "--set", action="append", default=[], metavar="NAME=VALUE", help="a setting"
    )
    args = parser.parse_args(argv)
    apply_settings(args.set)

    started_at = time.strftime("%Y-%m-%d %H:%M:%S")
    results: list[analysis.QueryResult] = []
    with open_benchmark([n.strip() for n in args.pipelines.split(",")], args.limit) as bench:
        for pipeline in bench.pipelines:
            print(f"{pipeline.name}: searching", file=sys.stderr)
            results.extend(search_all(bench, pipeline))
        pipelines, corpora, queries = bench.pipelines, bench.corpora, bench.queries
        cache, model = bench.cache, bench.model

    latency = _measure_question_latency(queries, args.latency_sample)
    group_ids = sorted({q.group for q in queries})
    meta = {
        "name": args.name,
        "started": started_at,
        "model": model,
        "split": args.split,
        "pipelines": [p.name for p in pipelines],
        "settings": {k: v for k, v in os.environ.items() if k.startswith("RAG_")},
        "queries": len(queries),
        "groups": {g: dataset.groups()[g] for g in group_ids},
        "cpu_count": os.cpu_count(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "embedding_cache": {"hits": cache.hits, "misses": cache.misses},
        "chunks": {n: {g: len(t) for g, t in c.items()} for n, c in corpora.items()},
        "question_latency": latency,
    }
    REPORTS.mkdir(exist_ok=True)
    markdown, payload = report.build(results, pipelines, corpora, meta, args.split, Admission())
    (REPORTS / f"{args.name}.md").write_text(markdown, encoding="utf-8")
    (REPORTS / f"{args.name}.json").write_text(payload, encoding="utf-8")
    print(f"report: {REPORTS / (args.name + '.md')}", file=sys.stderr)


if __name__ == "__main__":
    main()
