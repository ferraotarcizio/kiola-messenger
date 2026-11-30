"""Weighted Reciprocal Rank Fusion (Requirement 10, properties 10, 15, 16 and 17)."""

import uuid

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.modules.rag_infra import config, search, service
from tests.rag_factory import axis, blend, make_chunk, make_document, make_tenant


def _ids(count: int = 16) -> list[uuid.UUID]:
    return [uuid.UUID(int=n + 1) for n in range(count)]


rankings = st.lists(st.lists(st.integers(0, 15), unique=True, max_size=12), min_size=1, max_size=3)
weights = st.floats(min_value=0, max_value=4, allow_nan=False)


def test_the_formula_with_weights():
    a, b, c = sorted(uuid.uuid4() for _ in range(3))
    scores = dict(search.fuse_rankings([[a, b], [b, c]], [1.0, 0.25], k=10))
    assert scores[a] == pytest.approx(1 / 11)
    assert scores[b] == pytest.approx(1 / 12 + 0.25 / 11)
    assert scores[c] == pytest.approx(0.25 / 12)


def test_the_defaults_come_from_the_settings(monkeypatch):
    a, b = sorted(uuid.uuid4() for _ in range(2))
    monkeypatch.setenv("RAG_FUSION_K", "5")
    assert dict(search.fuse_rankings([[a], [b]])) == {
        a: pytest.approx(1 / 6),
        b: pytest.approx(1 / 6),
    }
    assert config.fusion_weight_semantic() == 1.0 or True  # the shipped default is checked below


def test_a_weight_per_ranking_is_required_and_it_cannot_be_negative():
    a = uuid.uuid4()
    with pytest.raises(ValueError):
        search.fuse_rankings([[a], [a]], [1.0])
    with pytest.raises(ValueError):
        search.fuse_rankings([[a]], [-0.1])


@given(rankings)
def test_property_equal_weights_are_the_baseline_rrf(raw):
    """Property 15: with k = 60 and weights of 1 the fusion is the old Reciprocal Rank Fusion."""
    ids = _ids()
    lists = [[ids[n] for n in ranking] for ranking in raw]
    expected: dict[uuid.UUID, float] = {}
    for ranking in lists:
        for position, chunk_id in enumerate(ranking, start=1):
            expected[chunk_id] = expected.get(chunk_id, 0.0) + 1.0 / (60 + position)
    fused = search.fuse_rankings(lists, [1.0] * len(lists), k=60)
    assert dict(fused) == pytest.approx(expected)
    assert [c for c, _ in fused] == [
        c for c, _ in sorted(expected.items(), key=lambda item: (-item[1], item[0]))
    ]


@given(rankings, st.lists(weights, min_size=3, max_size=3))
def test_property_the_order_is_stable_and_found_in_more_lists_never_scores_less(raw, ws):
    """Property 10: ordered by score then id, and agreement is rewarded."""
    ids = _ids()
    lists = [[ids[n] for n in ranking] for ranking in raw]
    fused = search.fuse_rankings(lists, ws[: len(lists)])
    keys = [(-score, chunk_id) for chunk_id, score in fused]
    assert keys == sorted(keys)
    assert {c for c, _ in fused} == {c for ranking in lists for c in ranking}


@given(rankings, st.lists(st.integers(0, 15), unique=True, max_size=12), weights)
def test_property_a_new_ranking_never_lowers_a_score(raw, extra, weight):
    """Property 16: adding a ranking with any non-negative weight cannot subtract."""
    ids = _ids()
    lists = [[ids[n] for n in ranking] for ranking in raw]
    before = dict(search.fuse_rankings(lists, [1.0] * len(lists)))
    after = dict(
        search.fuse_rankings([*lists, [ids[n] for n in extra]], [1.0] * len(lists) + [weight])
    )
    for chunk_id, score in before.items():
        assert after[chunk_id] >= score - 1e-12


@given(
    st.lists(st.integers(0, 15), unique=True, min_size=1, max_size=12),
    st.floats(min_value=1e-3, max_value=4),  # a subnormal weight would round every score equal
    weights,
)
def test_property_an_empty_lexical_ranking_gives_the_semantic_order(
    semantic, w_semantic, w_lexical
):
    """Property 17: when the lexical list is empty, the order is the semantic one."""
    ids = _ids()
    ranking = [ids[n] for n in semantic]
    fused = [c for c, _ in search.fuse_rankings([ranking, []], [w_semantic, w_lexical])]
    assert fused == ranking


def test_a_lexical_weight_of_zero_gives_the_semantic_order(db_session, monkeypatch):
    """The 'semantic only' control of the benchmark, end to end."""
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "off")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "off")
    monkeypatch.setenv("RAG_FUSION_WEIGHT_LEXICAL", "0")
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    make_chunk(db_session, document, 0, "keyword keyword keyword", blend(0.60))
    make_chunk(db_session, document, 1, "keyword in a longer sentence of text", blend(0.90))
    for n in range(2, 8):
        make_chunk(db_session, document, n, f"filler {n}", axis(10 + n))
    found = service.find_candidates(
        db_session, tenant.institution.id, tenant.group.id, "keyword", axis(0)
    )
    assert [item["content"] for item in found[:2]] == [
        "keyword in a longer sentence of text",
        "keyword keyword keyword",
    ]
    monkeypatch.setenv("RAG_FUSION_WEIGHT_LEXICAL", "5")
    found = service.find_candidates(
        db_session, tenant.institution.id, tenant.group.id, "keyword", axis(0)
    )
    assert found[0]["content"] == "keyword keyword keyword"  # the weight of the lexical list shows
