"""The benchmark data is consistent: documents exist, anchors are really in the documents.

Needs no model and no database. It protects the benchmark itself: a typo in an anchor would make
a correct pipeline look wrong.
"""

import json
from collections import Counter

import pytest

from tests.rag_eval import dataset
from tests.rag_eval.metrics import normalise
from tests.rag_eval.queries import build_queries

QUERIES = dataset.load_queries(include_private=False)
SOURCES = (dataset.HERE / "corpus" / "SOURCES.md").read_text("utf-8")
# An anchor longer than this is likely to be cut in two by a chunk boundary of 800 characters.
MAX_ANCHOR_WORDS = 14


def _group_text(group: str) -> dict[str, str]:
    """The normalised text of every document of a group, padded so that whole words match."""
    return {
        doc_id: f" {normalise(dataset.pdf_text(doc_id))} " for doc_id in dataset.groups()[group]
    }


def test_every_group_document_exists_and_respects_the_product_limit() -> None:
    for group, doc_ids in dataset.groups().items():
        assert 1 <= len(doc_ids) <= 3, f"group {group}: a group holds at most 3 documents"
        for doc_id in doc_ids:
            assert dataset.document(doc_id).path.exists(), f"missing PDF of {doc_id}"


def test_every_public_document_is_listed_in_sources() -> None:
    for path in sorted(dataset.PDF_DIR.glob("*.pdf")):
        assert f"`{path.stem}`" in SOURCES, f"{path.stem} is not listed in SOURCES.md"


def test_every_document_is_in_a_group_and_has_structure_truth() -> None:
    in_groups = {doc for docs in dataset.groups().values() for doc in docs}
    for path in sorted(dataset.PDF_DIR.glob("*.pdf")):
        assert path.stem in in_groups, f"{path.stem} is in no group, so no query reaches it"
        assert (dataset.TRUTH_DIR / f"{path.stem}.json").exists()


def test_the_corpus_spans_domains_and_languages() -> None:
    infos = [dataset.document(p.stem) for p in dataset.PDF_DIR.glob("*.pdf")]
    assert len(infos) >= 8
    assert {i.domain for i in infos} >= {
        "medical",
        "legal",
        "financial",
        "scientific",
        "technical",
        "administrative",
    }
    languages = Counter(i.language for i in infos)
    assert {"pt", "en"} <= set(languages) and len(languages) >= 3


def test_query_ids_are_unique_and_files_match_the_builder() -> None:
    ids = [q.id for q in QUERIES]
    assert len(ids) == len(set(ids))
    for category, queries in build_queries.QUERIES.items():
        written = (dataset.QUERIES_DIR / f"{category}.jsonl").read_text("utf-8").splitlines()
        assert len(written) == len(queries), f"{category}.jsonl is out of date: run build_queries"
        for line, (group, language, text, _anchors) in zip(written, queries, strict=True):
            raw = json.loads(line)
            assert (raw["group"], raw["language"], raw["text"]) == (group, language, text)


def test_every_category_has_enough_queries_in_both_splits() -> None:
    by_category = Counter(q.category for q in QUERIES)
    assert set(by_category) == set(dataset.CATEGORIES)
    for category in dataset.CATEGORIES:
        assert by_category[category] >= dataset.MIN_QUERIES_PER_CATEGORY, category
        splits = Counter(q.split for q in QUERIES if q.category == category)
        assert set(splits) == set(dataset.SPLITS), category
        assert min(splits.values()) >= 5, f"{category}: too few queries in one split"


def test_both_priority_languages_are_well_covered() -> None:
    by_language = Counter(q.language for q in QUERIES)
    assert by_language["en"] >= 30 and by_language["pt"] >= 30
    assert by_language["es"] >= 1  # the generalisation check


def test_answerable_flag_matches_the_anchors() -> None:
    for query in QUERIES:
        assert query.answerable == bool(query.anchors), query.id
        assert query.category.startswith("out_of_context") == (not query.answerable), query.id


@pytest.mark.parametrize("query", QUERIES, ids=lambda q: q.id)
def test_every_anchor_alternative_is_in_the_documents_of_its_group(query: dataset.Query) -> None:
    texts = _group_text(query.group)
    for anchor in query.anchors:
        found = False
        for span in anchor:
            words = normalise(span).split()
            assert 2 <= len(words) <= MAX_ANCHOR_WORDS, f"{query.id}: bad anchor length {span!r}"
            if any(f" {' '.join(words)} " in text for text in texts.values()):
                found = True
        assert found, f"{query.id}: none of {anchor!r} occurs in the group {query.group!r}"


def test_cross_lingual_queries_ask_in_another_language_than_the_answer() -> None:
    for query in (q for q in QUERIES if q.category == "cross_lingual"):
        texts = _group_text(query.group)
        for anchor in query.anchors:
            spans = [f" {normalise(span)} " for span in anchor]
            holders = [d for d, text in texts.items() if any(s in text for s in spans)]
            assert holders, query.id
            assert all(dataset.document(d).language != query.language for d in holders), query.id


def test_out_of_context_queries_share_no_long_word_with_a_group_by_accident() -> None:
    """A weak guard: the unanswerable questions must not be about the documents' own topics."""
    for query in (q for q in QUERIES if q.category.startswith("out_of_context")):
        for text in _group_text(query.group).values():
            assert f" {normalise(query.text)} " not in text, query.id
