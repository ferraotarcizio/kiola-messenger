"""Run-time settings of the retrieval (Requirement 8.5 of the rag-infra spec).

Every weight, threshold, ratio and depth of the search is read from the environment each time it
is used, so a test or a benchmark can change it without restarting anything. No such value is a
literal in the search code. The values written here are the ones that ship. Each of them was
chosen on the benchmark (`backend/tests/rag_eval/`) and is recorded, with its report, in
`.kiro/specs/rag-infra/design.md`.

A threshold can be switched off with `off` (or an empty value). A switched-off threshold does not
take part in the decision.
"""

import os

_OFF = {"", "off", "none", "false"}


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _optional_float(name: str, default: float | None) -> float | None:
    value = os.getenv(name)
    if value is None:
        return default
    return None if value.strip().lower() in _OFF else float(value)


def candidates_per_list() -> int:
    """How many candidates each ranking (semantic, lexical) contributes to the fusion.

    30 against 20 does not change the order on the benchmark, and it lifts the recall of short
    generic questions (`reports/sweep-candidates.md`): the right chunk was seen at position 24.
    """
    return _int("RAG_CANDIDATES_PER_LIST", 30)


def pair_max_df_ratio() -> float:
    """A pair of plain words is queried only if both words are in at most this share of the
    chunks of the group. 1.0 queries every pair. 0.3 is the middle of the plateau (0.5 to 0.1) of
    the sweep `reports/sweep-pair-ratio.md`: every value there gives the same ranking."""
    return _float("RAG_PAIR_MAX_DF_RATIO", 0.3)


def pair_protect_digits() -> bool:
    """A pair that holds a token with a digit is always queried, whatever the ratio."""
    return _bool("RAG_PAIR_PROTECT_DIGITS", True)


def min_similarity() -> float | None:
    """A candidate whose cosine similarity reaches this value is admitted."""
    return _optional_float("RAG_MIN_SIMILARITY", 0.50)


def min_lexical_coverage() -> float | None:
    """A candidate whose lexical coverage reaches this value is admitted."""
    return _optional_float("RAG_MIN_LEXICAL_COVERAGE", 0.60)


def bm25_k1() -> float:
    """BM25 term-frequency saturation (the usual value is 1.2)."""
    return _float("RAG_BM25_K1", 1.2)


def bm25_b() -> float:
    """BM25 length normalisation (the usual value is 0.75)."""
    return _float("RAG_BM25_B", 0.75)


def fusion_k() -> int:
    """The constant of Reciprocal Rank Fusion: a chunk at position r earns weight / (k + r).

    20 against 60 raises the MRR without the gate by 0.024 [0.003, 0.059] on `dev`
    (`reports/sweep-fusion-k.md`).
    """
    return _int("RAG_FUSION_K", 20)


def fusion_weight_semantic() -> float:
    """The weight of the semantic ranking in the fusion."""
    return _float("RAG_FUSION_WEIGHT_SEMANTIC", 1.0)


def fusion_weight_lexical() -> float:
    """The weight of the lexical ranking in the fusion. 0 gives the semantic order alone.

    On `dev` no weight from 0 to 1 differs from the others beyond the noise (`reports/
    sweep-fusion-weight.md`). 0.5 lets exact identifiers help without letting the keyword
    ranking outvote the meaning.
    """
    return _float("RAG_FUSION_WEIGHT_LEXICAL", 0.5)


def extractor() -> str:
    """`layout` reads the font, the position and the tables of the PDF. `text` reads plain text."""
    return os.getenv("RAG_EXTRACTOR", "layout").strip().lower()


def heading_font_ratio() -> float:
    """A line is a heading when its font is larger than the body font by this factor."""
    return _float("RAG_HEADING_FONT_RATIO", 1.15)


def page_band_ratio() -> float:
    """The top and bottom share of a page where a repeated header or footer is looked for."""
    return _float("RAG_PAGE_BAND_RATIO", 0.08)


def repeat_page_ratio() -> float:
    """A line is a repeated page element when it is in the band of this share of the pages."""
    return _float("RAG_REPEAT_PAGE_RATIO", 0.5)


def toc_min_lines() -> int:
    """The shortest run of lines ending in a page number that is a table of contents."""
    return _int("RAG_TOC_MIN_LINES", 5)


def references_density() -> float:
    """The share of citation-shaped blocks, among the blocks around one, of a reference list."""
    return _float("RAG_REFERENCES_DENSITY", 0.4)


def line_pitch_tolerance() -> float:
    """A line joins the block above it when it is at most this many line pitches below."""
    return _float("RAG_LINE_PITCH_TOLERANCE", 1.3)


def cell_gap_ratio() -> float:
    """A gap between two words wider than this many font sizes ends a table cell."""
    return _float("RAG_CELL_GAP_RATIO", 1.2)


def rerank_top_n() -> int:
    """How many of the best fused candidates the reranker scores. The rest keep their order."""
    return _int("RAG_RERANK_TOP_N", 10)


def rerank_mode() -> str:
    """`replace` orders the scored candidates by the reranker alone. `fuse` merges its order with
    the order of the fusion by Reciprocal Rank Fusion (same `RAG_FUSION_K`, equal weights)."""
    return (
        "fuse" if os.getenv("RAG_RERANK_MODE", "replace").strip().lower() == "fuse" else "replace"
    )
