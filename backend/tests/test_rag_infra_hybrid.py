"""Hybrid search: BM25 weights, fusion and the admission rule (design properties 10 and 11).

The question vector is `axis(0)`. A chunk stored on another axis has a cosine of 0 with it, so only
the lexical ranking can bring it in. A chunk stored with `blend(w)` has a cosine of `w`.
"""
import uuid

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.modules.rag_infra import config, search, service
from app.modules.rag_infra.enums import DocumentStatus
from tests.rag_factory import axis, blend, make_chunk, make_document, make_tenant

QUESTION_VECTOR = axis(0)


@pytest.fixture(autouse=True)
def _thresholds(monkeypatch):
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.50")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "0.60")


def _fill(db, tenant, texts, *, group=None, status=DocumentStatus.READY, first_axis=1):
    """One document with one chunk per text, each on its own axis (cosine 0 with the question)."""
    document = make_document(db, tenant, group=group, status=status)
    return [
        make_chunk(db, document, index, text, axis(first_axis + index))
        for index, text in enumerate(texts)
    ]


def _ask(db, tenant, question, *, group=None, k=5, vector=None):
    group = group or tenant.group
    return service.search_response(
        db, tenant.institution.id, group.id, question, vector or QUESTION_VECTOR, k
    )


def _contents(results):
    return [item["content"] for item in results]


FILLER = [f"The company must follow rule number {n} of the code" for n in range(9)]


# --------------------------------------------------------------------------- BM25 weights
def test_a_rare_term_finds_its_chunk_and_a_common_word_alone_finds_nothing(db_session):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, [*FILLER, "The plasmodium parasite causes the disease"])

    found = _ask(db_session, tenant, "the plasmodium")
    assert _contents(found) == ["The plasmodium parasite causes the disease"]
    assert found[0]["lexical_coverage"] == pytest.approx(1.0)

    # "the" is in every chunk, so it weighs almost nothing and cannot admit a chunk by itself.
    assert _ask(db_session, tenant, "the") == []


def test_a_pair_of_neighbouring_words_is_a_rare_term_of_its_own(db_session, monkeypatch):
    # Every pair is used, whatever the commonness of its words (the default drops such a pair).
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "1.0")
    tenant = make_tenant(db_session)
    pair = "see alpha beta in the annex"
    apart = "alpha is first and later comes beta"
    others = [f"alpha item {n}" for n in range(4)] + [f"beta item {n}" for n in range(4)]
    _fill(db_session, tenant, [pair, apart, *others])

    # "alpha" and "beta" are common here; only the pair "alpha beta" is rare.
    assert _contents(_ask(db_session, tenant, "alpha beta")) == [pair]


def test_a_number_is_found_through_its_pair_even_though_the_digits_are_everywhere(db_session):
    tenant = make_tenant(db_session)
    texts = [
        "ARTICLE 2 (Business activity) The activity is organised",
        *[f"ARTICLE {n + 10} (Other matter) see item 2 and item 3 of the annex" for n in range(8)],
    ]
    _fill(db_session, tenant, texts)
    assert _contents(_ask(db_session, tenant, "article 2")) == [texts[0]]


def test_accents_and_capitals_do_not_matter(db_session):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, [*FILLER, "A MALÁRIA é causada pelo Plasmódio"])
    assert _contents(_ask(db_session, tenant, "malaria plasmodio")) == [
        "A MALÁRIA é causada pelo Plasmódio"
    ]


@pytest.mark.parametrize(
    ("target", "question"),
    [
        ("Ugonjwa wa malaria husababishwa na vimelea", "vimelea vya malaria"),
        ("Малярия вызывается паразитами рода плазмодий", "паразитами плазмодий"),
        ("Die Malaria wird durch Parasiten übertragen", "Parasiten übertragen"),
    ],
)
def test_the_lexical_search_does_not_depend_on_the_language(db_session, target, question):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, [*FILLER, target])
    assert target in _contents(_ask(db_session, tenant, question))


# --------------------------------------------------------------------------- admission
def test_a_chunk_with_a_high_cosine_and_no_shared_word_is_admitted(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "completely different words", blend(0.9))
    results = _ask(db_session, tenant, "unrelated question here")
    assert len(results) == 1
    assert results[0]["similarity"] == pytest.approx(0.9, abs=1e-3)
    assert results[0]["lexical_coverage"] is None


def test_a_chunk_with_neither_a_high_cosine_nor_a_lexical_match_is_not_returned(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "nothing in common", blend(0.3))
    assert _ask(db_session, tenant, "unrelated question here") == []


def test_matching_only_a_small_share_of_the_rare_terms_is_not_enough(db_session):
    tenant = make_tenant(db_session)
    texts = [f"w{n}a w{n}b w{n}c" for n in range(10)]  # ten chunks with a vocabulary each
    _fill(db_session, tenant, texts)

    # One of four equally rare terms is a coverage of 0.25.
    assert _ask(db_session, tenant, "w0a w1a w2a w3a") == []
    # All the words of one chunk, in order, are a full match.
    assert _contents(_ask(db_session, tenant, "w0a w0b w0c")) == [texts[0]]


def test_the_coverage_threshold_is_configurable(db_session, monkeypatch):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, [f"w{n}a w{n}b w{n}c" for n in range(10)])
    assert _ask(db_session, tenant, "w0a w1a w2a w3a") == []
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "0.2")
    assert len(_ask(db_session, tenant, "w0a w1a w2a w3a")) == 4


# --------------------------------------------------------------------------- fusion
def test_a_chunk_found_by_both_rankings_comes_first(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    both = make_chunk(db_session, document, 0, "special keyword inside", blend(0.8))
    make_chunk(db_session, document, 1, "no match at all", blend(0.9))  # best cosine, no keyword
    make_chunk(db_session, document, 2, "another special keyword", axis(5))  # keyword, cosine 0
    for n in range(3, 9):
        make_chunk(db_session, document, n, f"filler {n}", axis(10 + n))

    results = _ask(db_session, tenant, "special keyword")
    assert results[0]["chunk_id"] == both.id
    assert len(results) == 3  # the two keyword chunks and the high-cosine one


def test_the_results_are_ordered_by_the_fusion_score(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    for n in range(6):
        make_chunk(db_session, document, n, f"keyword text {n}", blend(0.95 - n * 0.05))
    scores = [item["score"] for item in _ask(db_session, tenant, "keyword")]
    assert scores == sorted(scores, reverse=True)


def test_five_results_are_returned_by_default(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    for n in range(8):
        make_chunk(db_session, document, n, f"chunk {n}", blend(0.9 - n * 0.01))
    results = service.search_response(
        db_session, tenant.institution.id, tenant.group.id, "", QUESTION_VECTOR
    )
    assert len(results) == 5
    assert service.DEFAULT_RESPONSES == 5


def test_a_term_found_in_most_chunks_is_common_and_cannot_admit_a_chunk(db_session):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, [f"alpha chunk {n}" for n in range(8)] + ["other thing"])
    assert _ask(db_session, tenant, "alpha") == []


def test_fusion_scores_follow_the_formula_and_ties_are_ordered_by_id():
    a, b, c = sorted(uuid.uuid4() for _ in range(3))
    fused = search.fuse_rankings([[a, b], [b, a], [c]], [1.0, 1.0, 1.0], k=60)
    scores = dict(fused)
    assert scores[a] == pytest.approx(1 / 61 + 1 / 62)
    assert scores[b] == pytest.approx(1 / 62 + 1 / 61)
    assert scores[c] == pytest.approx(1 / 61)
    assert [chunk_id for chunk_id, _ in fused] == [a, b, c]  # a and b tie: ordered by id


@given(
    st.lists(
        st.lists(st.integers(0, 15), unique=True, max_size=12), min_size=1, max_size=3
    )
)
def test_property_fusion_is_ordered_complete_and_rewards_agreement(rankings):
    ids = {n: uuid.UUID(int=n + 1) for n in range(16)}
    fused = search.fuse_rankings([[ids[n] for n in ranking] for ranking in rankings])

    scores = [score for _, score in fused]
    assert scores == sorted(scores, reverse=True)
    assert {chunk_id for chunk_id, _ in fused} == {ids[n] for r in rankings for n in r}
    # Found by more lists, at the same or a better position, never scores less.
    by_id = dict(fused)
    for ranking in rankings:
        for position, n in enumerate(ranking, start=1):
            assert by_id[ids[n]] >= 1 / (config.fusion_k() + position) - 1e-12


# --------------------------------------------------------------------------- scope
def test_the_statistics_belong_to_the_group_and_to_ready_documents_only(db_session):
    tenant = make_tenant(db_session, ("Mine", "Other"))
    mine, other = tenant.groups
    texts = [*FILLER, "The plasmodium parasite causes the disease"]
    _fill(db_session, tenant, texts, group=mine)

    before = _ask(db_session, tenant, "plasmodium parasite", group=mine)
    assert len(before) == 1

    # The same words, many times, in another group and in an unfinished document of this group.
    _fill(db_session, tenant, ["plasmodium parasite again"] * 30, group=other, first_axis=40)
    _fill(
        db_session,
        tenant,
        ["plasmodium parasite again"] * 30,
        group=mine,
        status=DocumentStatus.PROCESSING,
        first_axis=80,
    )

    after = _ask(db_session, tenant, "plasmodium parasite", group=mine)
    assert [(r["chunk_id"], r["score"], r["lexical_coverage"]) for r in after] == [
        (r["chunk_id"], r["score"], r["lexical_coverage"]) for r in before
    ]


def test_the_lexical_search_never_crosses_groups_or_institutions(db_session):
    tenant_a = make_tenant(db_session, ("A1", "A2"))
    tenant_b = make_tenant(db_session)
    _fill(db_session, tenant_a, ["secret keyword text"], group=tenant_a.groups[1])
    _fill(db_session, tenant_b, ["secret keyword text"], first_axis=20)

    assert _ask(db_session, tenant_a, "secret keyword", group=tenant_a.groups[0]) == []
    own = _ask(db_session, tenant_a, "secret keyword", group=tenant_a.groups[1])
    assert len(own) == 1
    # A forged pair (the group of A with the institution of B) finds nothing.
    forged = service.search_response(
        db_session,
        tenant_b.institution.id,
        tenant_a.groups[1].id,
        "secret keyword",
        QUESTION_VECTOR,
    )
    assert forged == []


def test_only_ready_documents_are_found_by_keyword(db_session):
    tenant = make_tenant(db_session)
    for status in (DocumentStatus.PENDING, DocumentStatus.PROCESSING, DocumentStatus.FAILED):
        _fill(db_session, tenant, ["unfinished keyword text"], status=status, first_axis=5)
    assert _ask(db_session, tenant, "unfinished keyword") == []


def test_a_question_without_words_runs_only_the_semantic_search(db_session):
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "anything", blend(0.9))
    assert len(_ask(db_session, tenant, "?!")) == 1
    assert search.lexical_search(db_session, tenant.institution.id, tenant.group.id, "?!") == []


def test_documents_without_terms_do_not_break_the_statistics(db_session):
    """Documents added before the inverted index existed have a token count of 0 and no terms."""
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "old content", blend(0.9))
    db_session.execute(
        __import__("sqlalchemy").text("DELETE FROM document_chunk_terms")
    )
    db_session.execute(__import__("sqlalchemy").text("UPDATE document_chunks SET token_count = 0"))
    db_session.commit()
    assert len(_ask(db_session, tenant, "old content")) == 1  # found by meaning alone
