# Sweep: thr-sim

Split `dev` (72 queries). Fixed settings: RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_MIN_SIMILARITY=0.5 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_MIN_SIMILARITY=0.55 | 0.775 | 0.769 | 0.765 | 0.150 | 0.250 | 0.067 | 0.917 | 0.872 | 0.881 | 0.667 | 0.833 | 1.000 | 0.833 | 0.500 |
| RAG_MIN_SIMILARITY=0.6 | 0.758 | 0.752 | 0.748 | 0.133 | 0.167 | 0.100 | 0.917 | 0.872 | 0.881 | 0.667 | 0.833 | 1.000 | 0.833 | 0.333 |
| RAG_MIN_SIMILARITY=0.65 | 0.667 | 0.653 | 0.652 | 0.100 | 0.167 | 0.217 | 0.917 | 0.872 | 0.881 | 0.667 | 0.333 | 1.000 | 0.833 | 0.333 |
| RAG_MIN_SIMILARITY=0.7 | 0.492 | 0.500 | 0.494 | 0.100 | 0.167 | 0.400 | 0.917 | 0.872 | 0.881 | 0.667 | 0.167 | 0.833 | 0.667 | 0.333 |

MRR without the gate, difference against `RAG_MIN_SIMILARITY=0.5` (paired bootstrap, 95%):

- `RAG_MIN_SIMILARITY=0.55`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_SIMILARITY=0.6`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_SIMILARITY=0.65`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_SIMILARITY=0.7`: +0.000 [+0.000, +0.000], excludes zero: no
