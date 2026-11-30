# Sweep: thr-rerank

Split `dev` (72 queries). Fixed settings: RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_RERANKER_MIN_SCORE=off | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MIN_SCORE=0.001 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MIN_SCORE=0.01 | 0.842 | 0.819 | 0.821 | 0.117 | 0.250 | 0.033 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MIN_SCORE=0.05 | 0.767 | 0.744 | 0.748 | 0.133 | 0.167 | 0.100 | 0.917 | 0.872 | 0.881 | 0.667 | 0.833 | 0.833 | 0.833 | 0.333 |
| RAG_RERANKER_MIN_SCORE=0.2 | 0.683 | 0.658 | 0.665 | 0.117 | 0.167 | 0.200 | 0.917 | 0.872 | 0.881 | 0.667 | 0.667 | 0.667 | 0.833 | 0.333 |
| RAG_RERANKER_MIN_SCORE=0.5 | 0.583 | 0.577 | 0.569 | 0.083 | 0.167 | 0.317 | 0.917 | 0.872 | 0.881 | 0.667 | 0.500 | 0.500 | 0.833 | 0.333 |

MRR without the gate, difference against `RAG_RERANKER_MIN_SCORE=off` (paired bootstrap, 95%):

- `RAG_RERANKER_MIN_SCORE=0.001`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_RERANKER_MIN_SCORE=0.01`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_RERANKER_MIN_SCORE=0.05`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_RERANKER_MIN_SCORE=0.2`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_RERANKER_MIN_SCORE=0.5`: +0.000 [+0.000, +0.000], excludes zero: no
