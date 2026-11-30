# Sweep: role-weights

Split `dev` (72 queries). Fixed settings: none.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 short_generic | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.842 | 0.750 | 0.763 | 0.150 | 0.917 | 0.000 | 0.858 | 0.734 | 0.755 | 0.333 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_ROLE_WEIGHTS= | 0.833 | 0.764 | 0.772 | 0.133 | 0.250 | 0.017 | 0.867 | 0.756 | 0.770 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_ROLE_WEIGHTS=toc:0.5 | 0.825 | 0.745 | 0.757 | 0.150 | 0.250 | 0.017 | 0.808 | 0.716 | 0.723 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_ROLE_WEIGHTS=toc:0.25 | 0.825 | 0.745 | 0.757 | 0.150 | 0.250 | 0.017 | 0.808 | 0.710 | 0.723 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_ROLE_WEIGHTS=toc:0.5,references:0.7 | 0.825 | 0.732 | 0.747 | 0.150 | 0.250 | 0.017 | 0.792 | 0.702 | 0.707 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_ROLE_WEIGHTS=toc:0.5,references:0.5 | 0.825 | 0.732 | 0.747 | 0.150 | 0.250 | 0.017 | 0.792 | 0.700 | 0.707 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |
| RAG_ROLE_WEIGHTS=toc:0.1,references:0.1 | 0.825 | 0.732 | 0.747 | 0.150 | 0.250 | 0.017 | 0.792 | 0.694 | 0.707 | 0.667 | 1.000 | 1.000 | 0.833 | 0.500 |

MRR without the gate, difference against `RAG_ROLE_WEIGHTS=` (paired bootstrap, 95%):

- `RAG_ROLE_WEIGHTS=toc:0.5`: -0.040 [-0.099, +0.010], excludes zero: no
- `RAG_ROLE_WEIGHTS=toc:0.25`: -0.047 [-0.111, +0.009], excludes zero: no
- `RAG_ROLE_WEIGHTS=toc:0.5,references:0.7`: -0.054 [-0.121, +0.003], excludes zero: no
- `RAG_ROLE_WEIGHTS=toc:0.5,references:0.5`: -0.056 [-0.126, +0.003], excludes zero: no
- `RAG_ROLE_WEIGHTS=toc:0.1,references:0.1`: -0.063 [-0.136, +0.001], excludes zero: no
