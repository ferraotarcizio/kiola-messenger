# Sweep: protect-digits

Split `dev` (66 queries). Fixed settings: RAG_PAIR_MAX_DF_RATIO=0.5.

| setting | recall@5 | mrr | ndcg@5 | miss@5 | fpr | fnr | recall@5 (no gate) | mrr (no gate) | ndcg@5 (no gate) | R@5 misspelled | R@5 acronym_identifier | R@5 factual | FPR out_of_context_hard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.898 | 0.792 | 0.810 | 0.093 | 0.917 | 0.000 | 0.917 | 0.775 | 0.802 | 1.000 | 1.000 | 0.833 | 0.833 |
| RAG_PAIR_PROTECT_DIGITS=true | 0.824 | 0.748 | 0.760 | 0.111 | 0.250 | 0.056 | 0.917 | 0.775 | 0.802 | 0.667 | 1.000 | 0.833 | 0.500 |
| RAG_PAIR_PROTECT_DIGITS=false | 0.824 | 0.748 | 0.760 | 0.111 | 0.250 | 0.056 | 0.917 | 0.775 | 0.802 | 0.667 | 1.000 | 0.833 | 0.500 |
