"""Loading of the benchmark corpus and queries (shared by the runner and the dataset tests)."""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from tests.rag_eval.metrics import Anchor

HERE = Path(__file__).parent
PDF_DIR = HERE / "corpus" / "pdf"
TRUTH_DIR = HERE / "corpus" / "truth"
QUERIES_DIR = HERE / "queries"

CATEGORIES = (
    "factual",
    "conceptual",
    "procedural",
    "misspelled",
    "acronym_identifier",
    "cross_lingual",
    "out_of_context",
    "out_of_context_hard",
    "short_generic",
    "multi_chunk",
    "structural",
    "navigation",
)
SPLITS = ("dev", "test")
MIN_QUERIES_PER_CATEGORY = 12


@dataclass(frozen=True)
class Query:
    id: str
    group: str
    language: str
    category: str
    text: str
    answerable: bool
    anchors: tuple[Anchor, ...]
    split: str
    private: bool = False


@dataclass(frozen=True)
class DocumentInfo:
    id: str
    path: Path
    language: str
    domain: str
    private: bool = False


def private_dir() -> Path | None:
    """The folder of private documents (never committed, never used to choose a setting)."""
    value = os.getenv("RAG_EVAL_PRIVATE_DIR", "").strip()
    return Path(value) if value else None


@lru_cache(maxsize=1)
def groups() -> dict[str, list[str]]:
    result: dict[str, list[str]] = json.loads((QUERIES_DIR / "groups.json").read_text("utf-8"))
    folder = private_dir()
    if folder and (folder / "groups.json").exists():
        result.update(json.loads((folder / "groups.json").read_text("utf-8")))
    return result


@lru_cache(maxsize=None)
def document(doc_id: str) -> DocumentInfo:
    truth = TRUTH_DIR / f"{doc_id}.json"
    if truth.exists():
        info = json.loads(truth.read_text("utf-8"))
        return DocumentInfo(doc_id, PDF_DIR / f"{doc_id}.pdf", info["language"], info["domain"])
    folder = private_dir()
    if folder and (folder / f"{doc_id}.pdf").exists():
        meta_path = folder / f"{doc_id}.json"
        meta = json.loads(meta_path.read_text("utf-8")) if meta_path.exists() else {}
        return DocumentInfo(
            doc_id, folder / f"{doc_id}.pdf", meta.get("language", "und"), "private", True
        )
    raise FileNotFoundError(f"Unknown benchmark document: {doc_id}")


@lru_cache(maxsize=None)
def pdf_text(doc_id: str) -> str:
    """The text of a document as the baseline extractor (`pypdf`) reads it."""
    reader = PdfReader(document(doc_id).path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _read_queries(path: Path, private: bool) -> list[Query]:
    queries = []
    for line in path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        queries.append(
            Query(
                id=raw["id"],
                group=raw["group"],
                language=raw["language"],
                category=raw["category"],
                text=raw["text"],
                answerable=raw["answerable"],
                anchors=tuple(tuple(alternatives) for alternatives in raw["anchors"]),
                split=raw["split"],
                private=private,
            )
        )
    return queries


def load_queries(include_private: bool = True) -> list[Query]:
    queries: list[Query] = []
    for category in CATEGORIES:
        queries.extend(_read_queries(QUERIES_DIR / f"{category}.jsonl", False))
    folder = private_dir()
    if include_private and folder and (folder / "queries.jsonl").exists():
        queries.extend(_read_queries(folder / "queries.jsonl", True))
    return queries
