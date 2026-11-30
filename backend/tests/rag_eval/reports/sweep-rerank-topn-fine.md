# Sweep: rerank-topn-fine

Split `dev` (72 queries). Fixed settings: RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_RERANK_TOP_N=10 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=5 | 0.833 | 0.814 | 0.815 | 0.133 | 0.250 | 0.017 | 0.867 | 0.837 | 0.836 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=7 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.883 | 0.843 | 0.847 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=15 | 0.850 | 0.808 | 0.817 | 0.133 | 0.250 | 0.017 | 0.917 | 0.858 | 0.869 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_RERANK_TOP_N=10` (paired bootstrap, 95%):

- `RAG_RERANK_TOP_N=5`: -0.035 [-0.080, +0.001], excludes zero: no
- `RAG_RERANK_TOP_N=7`: -0.029 [-0.073, +0.001], excludes zero: no
- `RAG_RERANK_TOP_N=15`: -0.014 [-0.034, +0.002], excludes zero: no
