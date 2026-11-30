# Sweep: rerank-topn

Split `dev` (72 queries). Fixed settings: RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_RERANK_TOP_N=10 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=20 | 0.850 | 0.806 | 0.817 | 0.133 | 0.250 | 0.017 | 0.917 | 0.855 | 0.868 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=30 | 0.850 | 0.803 | 0.816 | 0.133 | 0.250 | 0.017 | 0.900 | 0.850 | 0.860 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANK_TOP_N=50 | 0.850 | 0.803 | 0.816 | 0.133 | 0.250 | 0.017 | 0.900 | 0.850 | 0.860 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_RERANK_TOP_N=10` (paired bootstrap, 95%):

- `RAG_RERANK_TOP_N=20`: -0.017 [-0.038, -0.001], excludes zero: yes
- `RAG_RERANK_TOP_N=30`: -0.022 [-0.046, -0.002], excludes zero: yes
- `RAG_RERANK_TOP_N=50`: -0.022 [-0.046, -0.002], excludes zero: yes
