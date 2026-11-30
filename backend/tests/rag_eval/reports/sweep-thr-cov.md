# Sweep: thr-cov

Split `dev` (72 queries). Fixed settings: RAG_RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_MIN_LEXICAL_COVERAGE=0.6 | 0.850 | 0.819 | 0.826 | 0.133 | 0.250 | 0.017 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_MIN_LEXICAL_COVERAGE=0.7 | 0.817 | 0.786 | 0.793 | 0.133 | 0.167 | 0.050 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 0.667 | 0.833 | 0.333 |
| RAG_MIN_LEXICAL_COVERAGE=0.8 | 0.817 | 0.786 | 0.793 | 0.133 | 0.167 | 0.050 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 0.667 | 0.833 | 0.333 |
| RAG_MIN_LEXICAL_COVERAGE=0.9 | 0.783 | 0.752 | 0.760 | 0.133 | 0.167 | 0.083 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 0.500 | 0.833 | 0.333 |
| RAG_MIN_LEXICAL_COVERAGE=off | 0.783 | 0.752 | 0.760 | 0.133 | 0.167 | 0.083 | 0.917 | 0.872 | 0.881 | 0.667 | 1.000 | 0.500 | 0.833 | 0.333 |

MRR without the gate, difference against `RAG_MIN_LEXICAL_COVERAGE=0.6` (paired bootstrap, 95%):

- `RAG_MIN_LEXICAL_COVERAGE=0.7`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_LEXICAL_COVERAGE=0.8`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_LEXICAL_COVERAGE=0.9`: +0.000 [+0.000, +0.000], excludes zero: no
- `RAG_MIN_LEXICAL_COVERAGE=off`: +0.000 [+0.000, +0.000], excludes zero: no
