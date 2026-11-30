"""Optional local cross-encoder that scores a question against passages (CPU only).

It is off unless `RAG_RERANKER_MODEL` names a model. The model is loaded on first use and follows
the same memory rules as the embedding model: one lock covers loading, scoring and releasing, an
idle timer frees it after `RERANKER_IDLE_SECONDS`, and with `RAG_MODEL_RESIDENCY=single` it is
released after every search so that it never sits in memory next to the embedding model.

A failure never reaches the search: `score` raises `RerankerError` and the caller keeps the order
of the fusion.
"""

import ctypes
import gc
import logging
import os
import threading
import time
from typing import Any

from app.integrations.embeddings.client import residency

logger = logging.getLogger(__name__)

_lock = threading.RLock()
_model: Any = None
_loaded_name = ""
_last_used = 0.0
_timer: threading.Timer | None = None


class RerankerError(Exception):
    """The reranker could not be loaded or used."""


def model_name() -> str:
    """The model to use, or an empty string when the reranker is off."""
    return os.getenv("RAG_RERANKER_MODEL", "").strip()


def enabled() -> bool:
    return bool(model_name())


def idle_seconds() -> float:
    return float(os.getenv("RERANKER_IDLE_SECONDS", "600"))


def max_length() -> int:
    return int(os.getenv("RAG_RERANKER_MAX_LENGTH", "512"))


def _load() -> Any:
    """Load the model once (caller holds the lock). A change of model name loads the new one."""
    global _model, _loaded_name
    name = model_name()
    if _model is not None and _loaded_name != name:
        release_model()
    if _model is None:
        import torch
        from sentence_transformers import CrossEncoder

        started = time.monotonic()
        try:
            _model = CrossEncoder(
                name,
                device="cpu",
                max_length=max_length(),
                model_kwargs={"dtype": torch.float32},
            )
        except Exception as exc:
            raise RerankerError("The reranker model could not be loaded.") from exc
        _loaded_name = name
        logger.info("Loaded reranker %s in %.1f s.", name, time.monotonic() - started)
    return _model


def _schedule_release() -> None:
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
            _schedule_release()
            return
        release_model()


def release_model() -> None:
    """Drop the model and return its memory to the operating system (best effort)."""
    global _model, _loaded_name, _timer
    with _lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
        if _model is None:
            return
        _model = None
        _loaded_name = ""
        gc.collect()
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass
        logger.info("Released the reranker model.")


def score(question: str, passages: list[str]) -> list[float]:
    """One relevance score per passage, higher is better (a probability, 0 to 1)."""
    global _last_used
    if not passages:
        return []
    import torch

    with _lock:
        model = _load()
        try:
            values = model.predict(
                [(question, passage) for passage in passages],
                batch_size=8,
                show_progress_bar=False,
                convert_to_numpy=True,
                activation_fn=torch.nn.Sigmoid(),
            )
        except Exception as exc:
            raise RerankerError("The reranker model failed.") from exc
        finally:
            _last_used = time.monotonic()
            if residency() == "single":
                release_model()
            else:
                _schedule_release()
    return [float(value) for value in values]
