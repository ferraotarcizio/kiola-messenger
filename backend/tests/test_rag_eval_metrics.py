"""Unit tests of the benchmark metrics. Every expected value is computed by hand in the comments."""

import math

import pytest

from tests.rag_eval import metrics as m

ANCHORS = (("alpha beta",), ("gamma delta",))
C1 = "Intro. Alpha, Beta!"  # covers anchor 0
C2 = "nothing relevant here"  # covers nothing
C3 = "gamma   delta\nhere"  # covers anchor 1
C4 = "alpha beta and gamma delta"  # covers both


def test_normalise_ignores_case_accents_punctuation_and_line_breaks() -> None:
    assert m.normalise("  Olá,\n  MUNDO — 3.2.1! ") == "ola mundo 3 2 1"


def test_anchor_matches_whole_words_only() -> None:
    assert m.anchors_covered(["art 20"], [("art 2",)]) == set()
    assert m.anchors_covered(["see Art. 2."], [("art 2",)]) == {0}
    assert m.anchors_covered(["alphabet"], [("alpha",)]) == set()


def test_anchor_alternatives_and_accents() -> None:
    anchor = ("hello world", "ola mundo")
    assert m.anchors_covered(["Olá, Mundo!"], [anchor]) == {0}
    assert m.anchors_covered(["bonjour"], [anchor]) == set()


def test_recall_at_k() -> None:
    ranked = [C2, C1, C3]
    # Anchors covered by the first K chunks: K=1 none, K=2 {0}, K=3 {0, 1}.
    assert m.recall_at_k(ranked, ANCHORS, 1) == 0.0
    assert m.recall_at_k(ranked, ANCHORS, 2) == 0.5
    assert m.recall_at_k(ranked, ANCHORS, 3) == 1.0
    assert m.recall_at_k(ranked, ANCHORS, 10) == 1.0


def test_recall_needs_anchors() -> None:
    with pytest.raises(ValueError):
        m.recall_at_k([C1], (), 5)


def test_precision_at_k_divides_by_the_chunks_returned() -> None:
    ranked = [C2, C1, C3]
    assert m.precision_at_k(ranked, ANCHORS, 1) == 0.0  # 0 of 1
    assert m.precision_at_k(ranked, ANCHORS, 2) == 0.5  # 1 of 2
    assert m.precision_at_k(ranked, ANCHORS, 3) == pytest.approx(2 / 3)
    assert m.precision_at_k(ranked, ANCHORS, 5) == pytest.approx(2 / 3)  # only 3 returned
    assert m.precision_at_k([], ANCHORS, 5) is None


def test_reciprocal_rank() -> None:
    assert m.reciprocal_rank([C2, C1, C3], ANCHORS) == 0.5
    assert m.reciprocal_rank([C1], ANCHORS) == 1.0
    assert m.reciprocal_rank([C2], ANCHORS) == 0.0
    assert m.reciprocal_rank([], ANCHORS) == 0.0


def test_ndcg_without_a_corpus_uses_one_anchor_per_chunk() -> None:
    # Gains of [C2, C1, C3] = [0, 1, 1]. DCG = 1/log2(3) + 1/log2(4) = 0.6309 + 0.5.
    # Ideal = [1, 1]. IDCG = 1/log2(2) + 1/log2(3) = 1 + 0.6309.
    expected = (1 / math.log2(3) + 0.5) / (1 + 1 / math.log2(3))
    assert m.ndcg_at_k([C2, C1, C3], ANCHORS, 3) == pytest.approx(expected)
    assert m.ndcg_at_k([C1, C3], ANCHORS, 3) == pytest.approx(1.0)


def test_ndcg_with_a_corpus_does_not_punish_one_chunk_that_covers_everything() -> None:
    corpus = [C1, C2, C3, C4]
    # The best chunk of the corpus (C4) covers both anchors, so the ideal list is [2]: IDCG = 2.
    assert m.ndcg_at_k([C4], ANCHORS, 5, corpus) == pytest.approx(1.0)
    # Gains of [C2, C1, C3] = [0, 1, 1]: DCG = 1.1309. nDCG = 1.1309 / 2.
    expected = (1 / math.log2(3) + 0.5) / 2
    assert m.ndcg_at_k([C2, C1, C3], ANCHORS, 3, corpus) == pytest.approx(expected)


def test_ndcg_counts_an_anchor_only_once() -> None:
    # C1 twice: the second copy adds nothing. Gains [1, 0]. DCG = 1. Ideal [1, 1]: 1.6309.
    assert m.ndcg_at_k([C1, C1], ANCHORS, 2) == pytest.approx(1 / (1 + 1 / math.log2(3)))


def _outcomes() -> list[m.Outcome]:
    return [
        m.Outcome(True, (C1,), ANCHORS),  # answerable, finds anchor 0 only
        m.Outcome(True, (), ANCHORS),  # answerable, abstains
        m.Outcome(True, (C2,), ANCHORS),  # answerable, wrong chunks
        m.Outcome(False, (C2,)),  # unanswerable, answers
        m.Outcome(False, ()),  # unanswerable, abstains
    ]


def test_decision_rates() -> None:
    outcomes = _outcomes()
    assert m.false_positive_rate(outcomes) == 0.5  # 1 of 2 unanswerable
    assert m.false_negative_rate(outcomes) == pytest.approx(1 / 3)  # 1 of 3 answerable
    assert m.miss_rate_at_k(outcomes, 5) == pytest.approx(1 / 3)  # only the third query


def test_rates_are_none_without_the_matching_queries() -> None:
    only_answerable = [m.Outcome(True, (C1,), ANCHORS)]
    assert m.false_positive_rate(only_answerable) is None
    assert m.false_negative_rate([m.Outcome(False, ())]) is None


def test_evaluate_aggregates_over_answerable_queries() -> None:
    result = m.evaluate(_outcomes(), ks=(5,))
    # Recall@5 per answerable query: 1/2, 0, 0 -> mean 1/6.
    assert result["recall@5"] == pytest.approx(1 / 6)
    # Precision@5 is defined for the first and third query only: 1/1 and 0/1 -> 0.5.
    assert result["precision@5"] == 0.5
    # Reciprocal ranks: 1, 0, 0 -> 1/3.
    assert result["mrr"] == pytest.approx(1 / 3)
    assert result["fpr"] == 0.5
    assert result["queries"] == 5 and result["answerable"] == 3


def test_percentile_uses_linear_interpolation() -> None:
    values = [4.0, 1.0, 3.0, 2.0]
    assert m.percentile(values, 0) == 1.0
    assert m.percentile(values, 50) == 2.5
    assert m.percentile(values, 95) == pytest.approx(3.85)  # 3 + 0.85 * (4 - 3)
    assert m.percentile(values, 100) == 4.0
    with pytest.raises(ValueError):
        m.percentile([], 50)


def test_bootstrap_of_identical_lists_is_zero() -> None:
    interval = m.paired_bootstrap([0.2, 0.5, 0.9], [0.2, 0.5, 0.9])
    assert interval is not None
    assert (interval.estimate, interval.low, interval.high) == (0.0, 0.0, 0.0)
    assert not interval.excludes_zero


def test_bootstrap_of_a_constant_gain_excludes_zero() -> None:
    first = [0.1, 0.4, 0.6, 0.8]
    interval = m.paired_bootstrap(first, [v + 0.1 for v in first])
    assert interval is not None
    assert interval.estimate == pytest.approx(0.1)
    assert interval.low == pytest.approx(0.1) and interval.high == pytest.approx(0.1)
    assert interval.excludes_zero


def test_bootstrap_is_repeatable_and_skips_undefined_values() -> None:
    first = [0.0, 1.0, None, 0.5, 0.0, 1.0]
    second = [1.0, 1.0, 0.3, None, 0.0, 0.0]
    one = m.paired_bootstrap(first, second, seed=7)
    two = m.paired_bootstrap(first, second, seed=7)
    assert one == two
    assert one is not None
    # Defined pairs: (0,1) (1,1) (0,0) (1,0) -> differences 1, 0, 0, -1 -> mean 0.
    assert one.estimate == 0.0
    assert m.paired_bootstrap([None], [1.0]) is None


def test_bootstrap_needs_one_value_per_query() -> None:
    with pytest.raises(ValueError):
        m.paired_bootstrap([0.1], [0.1, 0.2])
