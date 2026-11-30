# Frozen baseline

Copy of the retrieval engine as it was before the revision of `.kiro/specs/rag-infra`
(Requirements 9 to 17). It exists only so that the benchmark can compare the old and the new
engine on the same data.

- `chunking.py`, `lexical.py`, `search.py`: verbatim copies of the files of
  `app/modules/rag_infra/`. Only the import of `lexical` in `search.py` points to this folder.
- `retrieval.py`: the old `service.search_response`, split into `candidates` and `admit` so that
  thresholds can be swept offline. Composed, it behaves like the original.
- Baseline behaviour: plain `pypdf` text, line-length paragraphs, every word pair is a lexical
  term, RRF with `k = 60` and equal weights, 20 candidates per list, admission by cosine 0.50 or
  lexical coverage 0.60, no roles, no reranker.

**Do not edit these files and do not use them in product code.** The product code migrates fully
(Rule 2: no backward compatibility). `tests/test_rag_eval_baseline.py` checks that the files did
not change.

`git tag rag-baseline-v1` could not be created: the revision that contains this engine is not
committed yet. Commit it and tag it if a second reference is wanted.
