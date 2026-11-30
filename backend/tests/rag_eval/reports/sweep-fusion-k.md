# Sweep: fusion-k

Split `dev` (72 queries). Fixed settings: RAG_FUSION_WEIGHT_LEXICAL=0.5.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_FUSION_K=60 | 0.775 | 0.726 | 0.727 | 0.167 | 0.250 | 0.050 | 0.858 | 0.755 | 0.770 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_K=20 | 0.792 | 0.729 | 0.734 | 0.150 | 0.250 | 0.050 | 0.875 | 0.780 | 0.790 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_K=100 | 0.775 | 0.726 | 0.727 | 0.167 | 0.250 | 0.050 | 0.858 | 0.755 | 0.770 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_FUSION_K=60` (paired bootstrap, 95%):

- `RAG_FUSION_K=20`: +0.024 [+0.003, +0.059], excludes zero: yes
- `RAG_FUSION_K=100`: +0.000 [+0.000, +0.000], excludes zero: no
