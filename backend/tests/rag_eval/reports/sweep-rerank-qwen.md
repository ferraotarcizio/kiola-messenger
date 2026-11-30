# Sweep: rerank-qwen

Split `dev` (72 queries). Fixed settings: RAG_RERANK_TOP_N=10.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_RERANKER_MODEL=tomaarsen/Qwen3-Reranker-0.6B-seq-cls | 0.733 | 0.556 | 0.578 | 0.217 | 0.250 | 0.017 | 0.583 | 0.405 | 0.406 | 0.667 | 1.000 | 1.000 | 0.667 | 0.500 |

MRR without the gate, difference against `RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (paired bootstrap, 95%):

- `RAG_RERANKER_MODEL=tomaarsen/Qwen3-Reranker-0.6B-seq-cls`: -0.467 [-0.564, -0.370], excludes zero: yes
