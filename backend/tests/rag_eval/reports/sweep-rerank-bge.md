# Sweep: rerank-bge

Split `dev` (72 queries). Fixed settings: RAG_RERANK_TOP_N=10.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_RERANKER_MODEL= | 0.833 | 0.764 | 0.772 | 0.133 | 0.250 | 0.017 | 0.867 | 0.756 | 0.770 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MODEL=BAAI/bge-reranker-v2-m3 | 0.858 | 0.820 | 0.828 | 0.117 | 0.250 | 0.017 | 0.942 | 0.858 | 0.877 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_RERANKER_MODEL=` (paired bootstrap, 95%):

- `RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`: +0.115 [+0.040, +0.194], excludes zero: yes
- `RAG_RERANKER_MODEL=BAAI/bge-reranker-v2-m3`: +0.101 [+0.024, +0.183], excludes zero: yes
