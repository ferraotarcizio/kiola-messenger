"""The optional reranker (design property 25). A fake scorer stands in for the model."""

import pytest

from app.integrations.reranker import client as reranker
from app.modules.rag_infra import service


def _candidates(count: int = 6) -> list[dict]:
    return [
        {"chunk_id": f"c{i}", "content": f"passage {i}", "score": 1 - i / 10} for i in range(count)
    ]


def _ids(items: list[dict]) -> list[str]:
    return [item["chunk_id"] for item in items]


@pytest.fixture
def fake(monkeypatch):
    """A scorer that likes the highest passage number. Returns the list of calls."""
    calls: list[list[str]] = []

    def score(question: str, passages: list[str]) -> list[float]:
        calls.append(passages)
        return [int(p.split()[-1]) / 10 for p in passages]

    monkeypatch.setattr(reranker, "score", score)
    return calls


def test_it_is_off_without_a_model_and_the_order_is_untouched(monkeypatch, fake):
    monkeypatch.delenv("RAG_RERANKER_MODEL", raising=False)
    items = _candidates()
    assert _ids(service.rerank_candidates("q", items)) == _ids(_candidates())
    assert fake == []
    assert all("rerank_score" not in item for item in items)


def test_it_scores_only_the_first_top_n_and_keeps_the_rest_after_them(monkeypatch, fake):
    monkeypatch.setenv("RAG_RERANKER_MODEL", "any")
    monkeypatch.setenv("RAG_RERANK_TOP_N", "4")
    result = service.rerank_candidates("q", _candidates())
    assert _ids(result) == ["c3", "c2", "c1", "c0", "c4", "c5"]
    assert len(fake[0]) == 4
    assert result[0]["rerank_score"] == 0.3
    assert "rerank_score" not in result[-1]


def test_fuse_mode_mixes_the_two_orders(monkeypatch, fake):
    monkeypatch.setenv("RAG_RERANKER_MODEL", "any")
    monkeypatch.setenv("RAG_RERANK_MODE", "fuse")
    result = service.rerank_candidates("q", _candidates(4))
    # The two orders are exact opposites, so every pair ties and the chunk id breaks the tie.
    assert _ids(result) == ["c0", "c3", "c1", "c2"]


def test_a_failing_reranker_keeps_the_fusion_order(monkeypatch):
    def broken(question, passages):
        raise reranker.RerankerError("boom")

    monkeypatch.setenv("RAG_RERANKER_MODEL", "any")
    monkeypatch.setattr(reranker, "score", broken)
    assert _ids(service.rerank_candidates("q", _candidates())) == _ids(_candidates())


def test_one_candidate_is_not_scored(monkeypatch, fake):
    monkeypatch.setenv("RAG_RERANKER_MODEL", "any")
    assert _ids(service.rerank_candidates("q", _candidates(1))) == ["c0"]
    assert fake == []
