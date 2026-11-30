"""Local embedding model (Qwen3-Embedding-0.6B by default, CPU only).

One model serves passages and questions. Questions carry the model's task instruction and
passages do not. Vectors are normalised, so cosine similarity is a plain dot product.

Memory: the model is loaded on first use. `release_model()` drops it and asks the allocator to
return the pages to the operating system. In the API process a daemon timer releases the model
after `EMBEDDING_IDLE_SECONDS` without use. A single lock covers loading, encoding and
releasing, so the model is never freed while an encode is running.
"""

import ctypes
import gc
import logging
import os
import threading
import time
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "Qwen/Qwen3-Embedding-0.6B"
QUERY_TASK = (
    "Given a citizen's question, retrieve the passages of the institution's documents that "
    "answer it"
)

_lock = threading.RLock()
_model: Any = None
_last_used = 0.0
_timer: threading.Timer | None = None


class EmbeddingError(Exception):
    """The embedding model could not be loaded or used."""


def model_name() -> str:
    return os.getenv("EMBEDDING_MODEL", "").strip() or DEFAULT_MODEL


def dimensions() -> int:
    return int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))


def idle_seconds() -> float:
    return float(os.getenv("EMBEDDING_IDLE_SECONDS", "600"))


def residency() -> str:
    """`shared` keeps the models loaded until they are idle. `single` frees a model after each use.

    With `single` a search holds one model at a time (the peak is the larger of the two and not
    their sum), and pays the load time of each model on every question.
    """
    return (
        "single"
        if os.getenv("RAG_MODEL_RESIDENCY", "shared").strip().lower() == "single"
        else "shared"
    )


def _load() -> Any:
    """Load the model once (caller holds the lock)."""
    global _model
    if _model is None:
        # Imported here so that processes that never embed do not pay for the import.
        import torch
        from sentence_transformers import SentenceTransformer

        started = time.monotonic()
        try:
            # The hub stores the weights as bfloat16 and the library would keep that type. On a
            # CPU without native bfloat16 support it ran about 5 times slower than float32
            # (measured: 4.9 s against 0.95 s per passage), so float32 is forced.
            _model = SentenceTransformer(
                model_name(),
                device="cpu",
                truncate_dim=dimensions(),
                model_kwargs={"dtype": torch.float32},
            )
        except Exception as exc:
            raise EmbeddingError("The embedding model could not be loaded.") from exc
        logger.info("Loaded %s in %.1f s.", model_name(), time.monotonic() - started)
    return _model


def _schedule_release() -> None:
    """(Re)start the idle timer after a use (caller holds the lock)."""
    global _timer
    if _timer is not None:
        _timer.cancel()
    timeout = idle_seconds()
    if timeout <= 0:
        return
    _timer = threading.Timer(timeout, _release_if_idle)
    _timer.daemon = True
    _timer.start()


def _release_if_idle() -> None:
    with _lock:
        if _model is None:
            return
        remaining = idle_seconds() - (time.monotonic() - _last_used)
        if remaining > 0:
            # Used again while the timer was waiting: wait for the rest of the idle time.
            _schedule_release()
            return
        release_model()


def release_model() -> None:
    """Drop the model and return its memory to the operating system (best effort)."""
    global _model, _timer
    with _lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
        if _model is None:
            return
        _model = None
        gc.collect()
        try:
            # glibc keeps freed pages in the process; ask it to give them back.
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass
        logger.info("Released the embedding model.")


def _encode(texts: list[str], batch_size: int) -> list[list[float]]:
    global _last_used
    with _lock:
        model = _load()
        try:
            vectors = model.encode(
                texts,
                batch_size=batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        except Exception as exc:
            raise EmbeddingError("The embedding model failed.") from exc
        finally:
            _last_used = time.monotonic()
            _schedule_release()
    return [[float(value) for value in vector] for vector in vectors]


def embed_documents(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    """Embed passages (no instruction)."""
    if not texts:
        return []
    return _encode(texts, batch_size)


def embed_question(question: str) -> list[float]:
    """Embed one citizen question, with the model's task instruction."""
    prompt = f"Instruct: {QUERY_TASK}\nQuery:{question.strip()}"
    vector = _encode([prompt], 1)[0]
    if residency() == "single":
        release_model()
    return vector
