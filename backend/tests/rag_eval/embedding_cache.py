"""Disk cache of embeddings, so a repeated benchmark run does not embed the corpus again.

The key holds the model name, the kind (`doc` or `query`) and the text. For questions it also holds
the task instruction of the client, because a different instruction gives different vectors.
"""

import hashlib
import sqlite3
import sys
import time
from array import array
from collections.abc import Callable
from pathlib import Path

CACHE_DIR = Path(__file__).parent / ".cache"
BATCH_SIZE = 8


def _key(model: str, kind: str, text: str, salt: str) -> str:
    return hashlib.sha256(f"{model}\x00{kind}\x00{salt}\x00{text}".encode()).hexdigest()


class EmbeddingCache:
    def __init__(self, path: Path | None = None) -> None:
        CACHE_DIR.mkdir(exist_ok=True)
        self._db = sqlite3.connect(path or CACHE_DIR / "embeddings.sqlite")
        self._db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vector BLOB)")
        self.hits = 0
        self.misses = 0

    def _get(self, key: str) -> list[float] | None:
        row = self._db.execute("SELECT vector FROM vectors WHERE key = ?", (key,)).fetchone()
        if row is None:
            return None
        values = array("f")
        values.frombytes(row[0])
        return list(values)

    def _put(self, key: str, vector: list[float]) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO vectors (key, vector) VALUES (?, ?)",
            (key, array("f", vector).tobytes()),
        )
        self._db.commit()

    def embed(
        self,
        kind: str,
        texts: list[str],
        compute: Callable[[list[str]], list[list[float]]],
        model: str,
        salt: str = "",
        label: str = "",
    ) -> list[list[float]]:
        """The vectors of `texts`, computing (and storing) only the ones not cached yet."""
        keys = [_key(model, kind, text, salt) for text in texts]
        vectors: list[list[float] | None] = [self._get(key) for key in keys]
        missing = [i for i, vector in enumerate(vectors) if vector is None]
        self.hits += len(texts) - len(missing)
        self.misses += len(missing)
        started = time.monotonic()
        for offset in range(0, len(missing), BATCH_SIZE):
            batch = missing[offset : offset + BATCH_SIZE]
            for index, vector in zip(batch, compute([texts[i] for i in batch]), strict=True):
                vectors[index] = vector
                self._put(keys[index], vector)
            done = offset + len(batch)
            elapsed = time.monotonic() - started
            print(
                f"  embedding {label or kind}: {done}/{len(missing)} ({elapsed:.0f} s)",
                file=sys.stderr,
                flush=True,
            )
        return [vector for vector in vectors if vector is not None]


class ScoreCache:
    """Disk cache of reranker scores, keyed by model, question and passage.

    A reranker scores about twenty passages per question, so a sweep over a threshold or a mode
    would score the same pairs again and again. Latency is measured with the cache switched off
    (`RAG_RERANK_CACHE=off`), because a cached score takes no time.
    """

    def __init__(self, path: Path | None = None) -> None:
        CACHE_DIR.mkdir(exist_ok=True)
        self._db = sqlite3.connect(path or CACHE_DIR / "rerank.sqlite")
        self._db.execute("CREATE TABLE IF NOT EXISTS scores (key TEXT PRIMARY KEY, score REAL)")
        self.hits = 0
        self.misses = 0

    def wrap(
        self, compute: Callable[[str, list[str]], list[float]], model: Callable[[], str]
    ) -> Callable[[str, list[str]], list[float]]:
        """A scoring function that asks `compute` only for the pairs that are not cached."""

        def cached(question: str, passages: list[str]) -> list[float]:
            keys = [_key(model(), "rerank", f"{question}\x00{p}", "") for p in passages]
            scores: list[float | None] = []
            for key in keys:
                row = self._db.execute("SELECT score FROM scores WHERE key = ?", (key,)).fetchone()
                scores.append(None if row is None else float(row[0]))
            missing = [i for i, score in enumerate(scores) if score is None]
            self.hits += len(passages) - len(missing)
            self.misses += len(missing)
            if missing:
                for index, value in zip(
                    missing, compute(question, [passages[i] for i in missing]), strict=True
                ):
                    scores[index] = value
                    self._db.execute(
                        "INSERT OR REPLACE INTO scores (key, score) VALUES (?, ?)",
                        (keys[index], value),
                    )
                self._db.commit()
            return [score for score in scores if score is not None]

        return cached
