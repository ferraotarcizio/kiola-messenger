# Sweep: fusion-weight

Split `dev` (72 queries). Fixed settings: none.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_FUSION_WEIGHT_LEXICAL=1.0 | 0.775 | 0.708 | 0.717 | 0.167 | 0.250 | 0.050 | 0.858 | 0.732 | 0.755 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_WEIGHT_LEXICAL=0 | 0.808 | 0.732 | 0.742 | 0.133 | 0.250 | 0.050 | 0.875 | 0.764 | 0.780 | 0.667 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_WEIGHT_LEXICAL=0.25 | 0.775 | 0.718 | 0.723 | 0.167 | 0.250 | 0.050 | 0.842 | 0.738 | 0.752 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_WEIGHT_LEXICAL=0.5 | 0.775 | 0.726 | 0.727 | 0.167 | 0.250 | 0.050 | 0.858 | 0.755 | 0.770 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_FUSION_WEIGHT_LEXICAL=0.75 | 0.775 | 0.717 | 0.723 | 0.167 | 0.250 | 0.050 | 0.858 | 0.746 | 0.763 | 0.333 | 0.667 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_FUSION_WEIGHT_LEXICAL=1.0` (paired bootstrap, 95%):

- `RAG_FUSION_WEIGHT_LEXICAL=0`: +0.032 [-0.043, +0.112], excludes zero: no
- `RAG_FUSION_WEIGHT_LEXICAL=0.25`: +0.006 [-0.045, +0.058], excludes zero: no
- `RAG_FUSION_WEIGHT_LEXICAL=0.5`: +0.023 [-0.009, +0.060], excludes zero: no
- `RAG_FUSION_WEIGHT_LEXICAL=0.75`: +0.014 [+0.001, +0.034], excludes zero: yes
