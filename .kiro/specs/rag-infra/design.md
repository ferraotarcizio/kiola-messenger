# Design Document

## Overview

A business module `modules/rag_infra` owns the tables, the endpoints and the search. Thin integrations wrap the outside world: `integrations/storage` (MinIO through the S3 protocol), `integrations/embeddings` (the local embedding model) and, new in this revision, `integrations/reranker` (an optional local cross-encoder). A Celery task runs the slow ingestion, one document at a time.

The search is hybrid: a semantic ranking (embeddings) and a lexical ranking (BM25 over an inverted index kept in PostgreSQL) are merged with **weighted** Reciprocal Rank Fusion, adjusted by the structural role of each chunk and, if enabled, reordered by a reranker. Nothing in it depends on a language, a document type or a subject.

This revision answers the weaknesses found when the first version was tried on a real PDF:

1. Pairs of grammar words (such as "que e") were rare in a small group, so BM25 gave them a high weight and they filled the lexical list.
2. Equal-weight RRF used only positions. A chunk with the best cosine but no lexical hit lost to chunks that were in both lists.
3. One absolute cosine threshold (0.50) was too low inside a single-topic document (irrelevant chunks scored 0.60 to 0.70) and too high for a question in another language.
4. Plain text extraction mixed tables of contents, repeated page headers and body text, and lost headings, tables and list structure.

The fix is general. It uses the statistics of each group, the geometry of each PDF and measurements on a mixed benchmark. It does not use a word list, a keyword or a rule for one document. Anything tunable is a setting. Anything the infrastructure cannot solve is written down as a limit, not patched.

## Architecture

```text
Browser ──XHR──▶ Next route handler ──▶ POST /rag-infra/upload-documents
                                            │ validate, hash, store PDF in MinIO,
                                            │ insert document (pending), queue task
                                            ▼
                                  Celery worker-rag, queue `rag` (1 process, exits after each task)
                                    extraction.py   PDF ─▶ blocks (heading, paragraph, list, table, page element)
                                    structure.py    blocks ─▶ section paths, repeated page elements, roles
                                    chunking.py     blocks ─▶ chunks (≤ 800 chars) with section path, pages, role
                                    embed (batches of 4) ─▶ insert chunks + terms ─▶ ready
Browser ◀─poll─ GET /rag-infra/documents/{id}

POST /rag-infra/responses ─▶ embed_question(original question) ─▶ search_response (institution + group)
   ├─ semantic_search  cosine, RAG_CANDIDATES_PER_LIST                    (statement 1)
   ├─ lexical_search   BM25 over eligible terms, RAG_CANDIDATES_PER_LIST  (statement 2)
   ├─ fuse_rankings    weighted RRF (k, w_semantic, w_lexical)
   ├─ read details     text, cosine, section, pages, role                 (statement 3)
   ├─ rerank (optional) first RAG_RERANK_TOP_N, replace or fuse
   └─ admission        thresholds from settings ─▶ top N
```

- The API validates and queues. It never runs the ingestion.
- The worker is the only process that writes chunks.
- Search reads only `ready` documents, always filtered by institution and group.
- The question is embedded from its original text. Only the lexical query is derived from it.
- Redis is the Celery broker, PostgreSQL with pgvector holds documents and chunks, MinIO holds the original PDFs.

## Components and Interfaces

Backend, module `backend/app/modules/rag_infra/`:

- `enums.py`: `DocumentStatus` (`pending`, `processing`, `ready`, `failed`) and `ChunkRole` (`main`, `toc`, `references`).
- `models.py`: `Document` (new `metadata` JSONB), `DocumentChunk` (new `section_path`, `page_start`, `page_end`, `role`), `DocumentChunkTerm`.
- `schemas.py`: envelope responses. Result items keep their fields and gain optional `section`, `page_start`, `page_end`, `role`, `rerank_score`.
- `router.py`: unchanged endpoints and signatures.
- `service.py`: upload, list, get, delete, and `search_response` (the orchestrator, same signature).
- `extraction.py` (new): `extract_document(data) -> ExtractedDocument(blocks, metadata)` behind an `Extractor` protocol. The default implementation reads words with their position and font from the PDF, finds tables, orders the text by columns and builds blocks.
- `structure.py` (new, pure functions on blocks, no PDF needed): `heading_levels`, `section_paths`, `repeated_page_elements`, `classify_roles`.
- `chunking.py`: `split_chunks(blocks)`. It keeps the sentence splitting, the separator hierarchy, the packing and the overlap rule of the current version, and adds list, table and heading handling.
- `lexical.py`: `normalise`, `tokenize` (words and compound identifiers), `terms_of`, and `build_lexical_query(question) -> LexicalQuery` (words, compounds, candidate pairs). Used by ingestion and by search, so both sides normalise the same way.
- `search.py`: `semantic_search`, `lexical_search`, `fuse_rankings` (weighted).
- `ingestion.py`: `run_ingestion`.

Integrations:

- `integrations/storage/client.py`: `ensure_bucket`, `put_pdf`, `delete_object`, `get_object_bytes`.
- `integrations/embeddings/client.py`: unchanged.
- `integrations/reranker/client.py` (new): `rerank(question, passages) -> list[float]` and `release_model()`. Same lock, lazy load and idle release as the embedding client. Disabled when `RAG_RERANKER_MODEL` is empty. Any error returns `None` and the search continues without it.

Workers: unchanged (`ingest_document_task`, `fail_stalled_documents_task`, queue `rag`).

Frontend: unchanged.

Evaluation, `backend/tests/rag_eval/` (not part of the default test run):

```text
rag_eval/
  baseline/        frozen copy of the pre-revision chunking, lexical, fusion and admission (test code only)
  corpus/          documents (+ SOURCES.md with origin and licence), generators for the synthetic structure fixtures
  queries/         one JSONL per category: id, language, category, text, answerable, anchors, split
  metrics.py       Recall@K, Precision@K, MRR, nDCG@K, FPR, FNR, miss rate, latency, paired bootstrap
  pipelines.py     builds a pipeline (baseline or proposed) on a scratch group and runs a query
  run.py           CLI: runs both pipelines, sweeps settings on `dev`, reports on `test`
  reports/         Markdown + JSON output of each run
tests/test_rag_eval_metrics.py   unit tests of the metrics with hand-computed values
```

The baseline is a frozen snapshot because Rule 2 (no backward compatibility) applies to the product code, and the comparison still needs the old behaviour. The product code migrates fully. With equal weights and all pairs queried, the new fusion is mathematically the old RRF, so the snapshot is needed mainly for the old extraction, chunking and term rules.

## Settings

Every value below is a setting (Requirement 8.5). The first column says how the value is chosen. "Reproduces baseline" means the starting value gives the old behaviour, so that the first benchmark run measures the old engine with the new code.

| Setting | Starting value | How the final value is chosen |
|---|---|---|
| `RAG_CANDIDATES_PER_LIST` | 20 | sweep {20, 30, 50} on `dev` |
| `RAG_FUSION_K` | 60 | sweep {20, 60, 100} |
| `RAG_FUSION_WEIGHT_SEMANTIC` | 1.0 | fixed at 1.0, the lexical weight moves |
| `RAG_FUSION_WEIGHT_LEXICAL` | 1.0 (reproduces baseline) | sweep {0, 0.25, 0.5, 0.75, 1.0}. 0 is the "semantic only" control |
| `RAG_PAIR_MAX_DF_RATIO` | 1.0 (all pairs, reproduces baseline) | sweep {0.1, 0.2, 0.3, 0.5, 1.0} |
| `RAG_MIN_SIMILARITY` | 0.50 (baseline) | threshold sweep, Requirement 11.5 |
| `RAG_MIN_LEXICAL_COVERAGE` | 0.60 (baseline) | threshold sweep |
| `RAG_HEADING_FONT_RATIO` | 1.15 (not swept: the fixtures reach heading recall 1.00) | |
| `RAG_PAGE_BAND_RATIO` | sweep start 0.08 | sweep {0.05, 0.08, 0.12} |
| `RAG_REPEAT_PAGE_RATIO` | sweep start 0.5 | sweep {0.3, 0.5, 0.7} |
| `RAG_TOC_MIN_LINES` | sweep start 5 | sweep {3, 5, 8} |
| `RAG_REFERENCES_DENSITY` | sweep start 0.4 | sweep {0.2, 0.4, 0.6} |
| `RAG_RERANKER_MODEL` | empty (off) | evaluation, Requirement 12 |
| `RAG_RERANK_TOP_N` | 20 | sweep {10, 20, 30} for the chosen model |
| `RAG_RERANK_MODE` | `replace` | compare `replace` and `fuse` |
| `RAG_MODEL_RESIDENCY` | `shared` (reproduces baseline) | compare `shared` and `single` against the memory and 60 s budgets |

The "sweep start" values are only the first point of a search. They are not defaults until the report of Requirement 16 chooses them, and the choice is written back into this table with the report name.

## Data Models

`documents`: `id`, `institution_id`, `group_id`, `filename`, `size_bytes`, `sha256`, `storage_key`, `status`, `error`, `chunk_count`, `processed_chunks`, `embedding_model`, `created_by`, timestamps, and **`metadata` JSONB** (page count, the repeated page elements found, the extractor name and version).

- Composite FK `(group_id, institution_id)` to `groups(id, institution_id)`, like `conversations`.
- `UNIQUE (group_id, sha256)` for duplicates. `UNIQUE (id, institution_id, group_id)` as target of the chunk FK.
- Index `(institution_id, created_at DESC, id)` for the list.

`document_chunks`: `id`, `document_id`, `institution_id`, `group_id`, `chunk_index`, `content`, `token_count`, `embedding vector(1024)`, and **`section_path` TEXT NULL**, **`page_start` INT**, **`page_end` INT**, **`role` ChunkRole NOT NULL DEFAULT main**.

- Composite FK `(document_id, institution_id, group_id)` to `documents`, `ON DELETE CASCADE`.
- `UNIQUE (document_id, chunk_index)` and `UNIQUE (id, institution_id, group_id)`. Index `(institution_id, group_id)`.

`document_chunk_terms` (the inverted index): `chunk_id`, `institution_id`, `group_id`, `term`, `tf`. It now also holds compound identifiers. Primary key `(chunk_id, term)`, composite FK to `document_chunks` with `ON DELETE CASCADE`, index `(institution_id, group_id, term)`. The index still holds every word and every pair, so the choice of which pairs to query can change without reading the documents again.

One Alembic migration adds the new columns. Documents added before it must be deleted and added again.

Semantic query (illustrative, the code builds it with SQLAlchemy):

```sql
SELECT c.id, 1 - (c.embedding <=> :q) AS cosine
FROM document_chunks c JOIN documents d ON d.id = c.document_id
WHERE c.institution_id = :institution AND c.group_id = :group AND d.status = 'READY'
ORDER BY c.embedding <=> :q, c.id LIMIT :candidates;
```

Lexical query, one statement. The new part is the `eligible` step, which uses the statistics of the same group:

```sql
WITH scope AS (chunks of READY documents of the group, with token_count),
     stats AS (SELECT count(*) AS n, avg(token_count) AS avgdl FROM scope),
     df    AS (SELECT term, count(*) AS df FROM document_chunk_terms JOIN scope ... WHERE term = ANY(:terms) GROUP BY term),
     -- :pairs carries, for each candidate pair, its left word, its right word and whether it has a digit
     eligible AS (
        -- words and compounds always pass. A pair passes if it has a digit,
        -- or both of its words have df / n <= :pair_max_df_ratio
        ...),
     idf   AS (SELECT term, ln(1 + (n - df + 0.5) / (df + 0.5)) AS idf FROM df JOIN eligible USING (term), stats),
     total AS (SELECT GREATEST(sum(idf), floor_weight) FROM idf)
SELECT chunk_id, bm25, coverage ... GROUP BY chunk_id ORDER BY bm25 DESC, chunk_id LIMIT :candidates;
```

A third statement reads the text, the file name, the cosine, the section, the pages and the role of the fused candidates (at most twice `RAG_CANDIDATES_PER_LIST` rows). Reranking and admission run in Python on those rows.

## Design Decisions

### Lexical terms (Requirement 9)

- **Where the grammar-pair problem comes from.** In a group of 122 chunks the pair "que e" occurs in one chunk, so its idf is 4.4, higher than any real content word in the question. A measurement on the real group showed the six best BM25 chunks for "O que e malaria" were there only because of such pairs, and the correct chunk was at position 24 of the list (cut at 20). The cause is the statistic, not the word. The same thing will happen in any language and any small group.
- **Rule: a plain pair is queried only if both of its words are discriminating.** "Discriminating" means appearing in at most `RAG_PAIR_MAX_DF_RATIO` of the group's chunks. This is computed from the group itself, in the same SQL statement. It needs no stop-word list, so it follows the vocabulary of each group and works in any language written with spaces. A pair of two common words is dropped. A pair of two rarer words ("diagnostico diferencial") is kept.
- **Protected tokens.** A token with a digit (`2`, `9001`, `3.2.1`) is never subject to the ratio, and a pair that contains it is always queried. This keeps the case that justified pairs in the first place ("artigo 2" found in 2 chunks while "artigo" and "2" were in hundreds). Acronyms need no special case: a word is already a term, and its rarity gives it weight. The weak point of this rule is a pair such as "2 de", which has a digit and a grammar word. It is queried, and BM25 gives it a modest weight. The ablation table measures "digit pairs on or off" so the rule stays only if it helps.
- **Compound identifiers.** `\w+` cuts `ISO-9001` into `iso` and `9001` and `3.2.1` into `3`, `2`, `1`. Identifier-like runs are now kept whole and also split, so an exact reference matches exactly and a partial one still matches. The rule is based on characters (digits and the joiners `.`, `-`, `/`, `_`), not on language. Numbers with thousands separators are not normalised, because `1,000` and `1,5` mean different things in different locales. The benchmark measures this limit.
- **Diacritics.** NFKD plus removal of all combining marks damages scripts where marks are part of the letter (for example Devanagari vowel signs). Marks are removed only for scripts where they are optional (Latin, Greek, Arabic, Hebrew), read from the Unicode character name. This is a Unicode property, not a language list. Cyrillic was in the first draft of this list and was taken out: "й" and "ё" decompose into a letter and a mark, but they are letters of their own ("мой" and "мои" are different words), so removing the mark would join them.
- **Coverage counts the words that the group does not know.** A word of the question that no chunk holds weighs as a term found in a single chunk, the highest a word of the group can have. Pairs count only if they exist, because a pair is extra evidence and not part of what the question asks. Without this, a question about a subject that the group does not hold was judged by its grammar words alone (see "Stage 1 result").
- **No language detection, no stemming.** Word endings do not match (`sociedade` and `sociedades`). Misspelled words do not match lexically either: the semantic list is expected to carry those questions. The benchmark has a misspelled category. If its Recall@5 is clearly below the correct-spelling one, a trigram-similarity correction of query words against the group's own vocabulary (`pg_trgm`) will be evaluated as the next step. It is not built before the measurement shows the need.
- **Languages without spaces.** A run of Chinese or Japanese characters becomes one long token and the lexical list is of no use for it. The semantic list still works. A character n-gram fallback chosen by Unicode script will be evaluated only if the benchmark includes such a document. Otherwise it stays a documented limit.

### Fusion (Requirement 10)

- **Weighted RRF.** `score = Σ weight_l / (k + rank_l)`. With both weights 1.0 it is exactly the old RRF, so the baseline is a point on the same curve. The semantic list is the reference (weight 1.0) and the lexical weight is swept from 0 to 1. A weight of 0 is the "semantic only" control and tells us how much the lexical list is worth in each category.
- **The lexical list can only add.** A chunk with no lexical hit keeps its semantic contribution. This does not remove the relative advantage of a chunk that is in both lists, but a lower lexical weight limits it: with `w_lex = 0.25` a lexical hit at rank 1 adds about 0.004, which is about one semantic rank step at k = 60 near the top. The sweep decides the value.
- **The question for the semantic search is the original.** The query instruction of the embedding model is the only addition. Pruning of terms, case folding and any other derivation happen on the lexical side only.
- **Why not score-aware fusion.** Combining normalised cosine and BM25 values would use the margin that RRF ignores (0.82 against 0.68 in one test). It needs a normalisation of two scores that change with the group, the question and the model, and it would be tuned to those. RRF with weights is robust to that and is what was requested. Score-aware fusion is left as a later experiment if the weighted RRF leaves a measurable gap.
- **Depth.** The right chunk can be at position 24 in a list cut at 20. `RAG_CANDIDATES_PER_LIST` is a setting and is swept.

### Admission and thresholds (Requirement 11)

- **Two different decisions.** (a) *Does the group have an answer?* needs an absolute scale. (b) *How many of the best results to return?* can be relative. They were mixed in the first version. A relative margin cannot tell that the group has no answer: the best of any set of scores looks good compared with the rest. A rule such as a z-score of the cosine has the same flaw, because the top of 122 random scores is always about 2.5 standard deviations above the mean.
- **Absolute scale.** The cosine of a model has no fixed meaning across domains and language pairs. In one single-topic document irrelevant chunks scored 0.60 to 0.70. In the cross-lingual case relevant chunks scored below 0.50. One threshold cannot serve both, and any value chosen on one document is a fit to that document. The design therefore (1) keeps the thresholds as settings, (2) tunes them on a mixed benchmark and publishes the false positive and false negative curves, (3) records the embedding model with the value, and (4) evaluates a reranker, whose score is trained to mean relevance and is expected to travel better across domains and languages than a cosine.
- **Relative margin.** `RAG_RELATIVE_MARGIN` only trims the tail of the result list. It starts off. It is turned on only if the sweep shows it removes false results without losing relevant ones. An earlier suggestion of a margin of 0.10 was a guess from one document and is withdrawn.
- **Out-of-context.** The final test (an English question about HIV and dengue) returned nothing. This is consistent with the design, but it was a weak test: the PDF mentions both words. The benchmark has a real out-of-context category (questions unrelated to any document of the group) to measure the false positive rate.

### Extraction and chunking (Requirement 13)

- **Blocks first, chunks second.** `pypdf` gives lines without size, weight or position. Headings, tables and columns cannot be told apart from that. A layout extractor reads words with their position and font. From these the code builds blocks, so chunking works on structure and not on guessed line lengths.
- **Headings from the document's own statistics.** A heading is text larger or heavier than the body of that document (median size), or a short numbered line that does not end a sentence. The patterns are numeric and alphabetic enumerations, with no word of any language. When no font data exists, the current line-length rule is used.
- **Section path.** Each chunk keeps the headings above it. This gives the retrieval its missing context: a chunk starting with "Table 7" under "Severe malaria" or "Clause 4" under "Payment terms" is understood in the same way in every domain.
- **Context prefix: measured, not kept.** Putting the section path before the chunk text for the embedding and the terms was tried as a setting (`RAG_CONTEXT_PREFIX`). On `dev` it did not change MRR or nDCG@5 with a confidence interval that excludes zero (`reports/abl-prefix.md`), so the setting and its code were removed (stopping rule, Requirement 17.11). The section path is still stored and returned for the agent.
- **Tables.** A table is written as rows of cells separated by ` | `, the first row being the header, and the header repeats in each chunk when the table is cut. A table that runs over a page break is two tables with the same header. Borderless tables are found from the alignment of the words (no grid).
- **Top-level headings: measured, not kept.** A rule that opened a new chunk at each heading of the highest level changed no chunk boundary in the corpus (411 chunks with and without it), because the highest level is the document title. It was removed.
- **Lists.** A list stays with the line that introduces it, and an item stays with its marker.
- **Columns.** Words are ordered by a vertical gutter found from word positions, left column then right. A page with no clear gutter is read as one column.
- **No OCR.** A scanned PDF fails with `The PDF has no extractable text.`
- **Extractor options.**

| Option | Licence | Weight | Gives | Decision |
|---|---|---|---|---|
| `pypdf` (current) | BSD | small | text lines only | baseline |
| `pdfplumber` on `pdfminer.six` | MIT | small | words with position, font, table detection | **default candidate** |
| `PyMuPDF` | AGPL-3.0 or paid | small | fast, rich | **rejected**: a network service would have to publish its source |
| `Docling` | MIT | large (layout and table models, extra memory, slower) | best reading order and tables | **not planned**; evaluated only if `pdfplumber` fails the structure fixtures, and adopted only if the gain justifies the time per page, the memory and the image size |
| `unstructured` | Apache-2.0 | large | many formats | not evaluated (heavy, formats we do not accept) |

The ingestion has a time budget: 2000 chunks at about one second each. An extractor that makes a page take several seconds would be allowed only if it keeps an 80-page document within the minutes the progress bar already shows.

### Roles (Requirement 14)

- **Tag, never delete.** A role is a label (`main`, `toc`, `references`) stored with the chunk and returned to the agent. It is not a filter and, after measurement, it is not a weight either (see Stage 4). The only text left out of the chunks is a line that repeats in the top or bottom band of most pages, kept once in `documents.metadata`. That line has its digits replaced by a placeholder before comparison, so "Page 3" and "Page 4" are the same line.
- **Signals are structural, not lexical.** Table of contents: consecutive lines that end in a number. Reference list: a high density of citation shapes (a year in brackets, a DOI or URL, a bracketed number). No heading word ("index", "references") is used.
- **Demotion by weight: tried, removed.** `score × weight[role]` was swept on `dev` and lowered MRR (Stage 4). The code and the setting were removed.
- **Boilerplate and front matter** (title pages, credits) are not detected as a role. They are main text. If they prove harmful in the benchmark they will be a new role with the same demotion mechanism.

### Reranker (Requirement 12)

| Candidate | Licence | Parameters, size | Languages | Notes |
|---|---|---|---|---|
| `BAAI/bge-reranker-v2-m3` | Apache-2.0 | 568 M, F32 about 2.3 GB | 100+ (XLM-R large) | strongest multilingual option of the three. Standard `CrossEncoder`. |
| `Qwen/Qwen3-Reranker-0.6B` | Apache-2.0 | 596 M, BF16 on the hub, about 2.4 GB in F32 | 100+, instruction aware | same family as the embedder. It is a language model scored by "yes" and "no" logits and needs a small custom scorer. |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Apache-2.0 | 118 M, about 0.5 GB, ONNX int8 build available | 14 (includes Portuguese, English, French, Spanish, Arabic, Chinese, Hindi, Russian) | small and fast. It was trained on machine-translated MS MARCO, so it covers fewer languages. |
| `jina-reranker-v2-base-multilingual` | CC-BY-NC-4.0 | 278 M | multilingual | **excluded**: non-commercial licence |

(Licences, sizes and parameter counts were read from the model cards on the Hugging Face hub.)

- **Latency is not known yet.** The embedder, a 0.6 B model, took 0.95 s for an 800-character passage in float32 on the development machine. A reranker of that size reads a question and a passage together, so it should be expected to cost the same order per pair. Twenty candidates may then take from several seconds up to about twenty. This is an estimate and the benchmark replaces it. The small model should be about an order of magnitude faster. The inbound-SMS flow is asynchronous, so seconds are acceptable there, but the interactive endpoint and the memory of the VM set the real budget.
- **Memory.** The API process already holds the embedder (about 2.8 GB). A large reranker would add about 2.3 GB while loaded. Both are released after an idle time, and a search then pays the load time again. The RAM of the Oracle VM is the deciding fact and must be confirmed (see the open questions).
- **Where it runs.** Inside `search_response`, so the HTTP endpoint and the SMS flow are equal. The SMS worker would load the model in its own process, which has a memory cost to check.
- **Failure.** Any error is logged and the search returns the fusion order. A search never fails because of the reranker.
- **Mode.** `replace` uses the reranker order. `fuse` adds the reranker order as a third list in the weighted RRF. Both are measured.
- **Not a fix for languages the models do not know.** Local languages of Mozambique (for example Emakhuwa) are probably weak or missing in every candidate and in the embedder. No setting fixes that. It is a limit to state to the institutions: for those languages the system will often return nothing, which sends the message to a person.

### Evaluation (Requirements 16 and 17)

- **Relevance by anchor.** A query lists text spans that a correct answer must contain. A returned chunk is relevant if its normalised content includes an anchor. This is independent of how the chunks are cut, so the baseline and the proposed pipeline are compared on equal terms. A multi-chunk question lists several anchors, and Recall@K is the share of them covered by the first K chunks.
- **Metric definitions** (K = 1, 3, 5, 10).
  - Recall@K = anchors covered by the union of the first K chunks / anchors of the query.
  - Precision@K = chunks with at least one anchor among the first `min(K, returned)` / `min(K, returned)`. Dividing by the number returned, and not by K, keeps an abstention from being counted twice (it already lowers recall and the false negative rate). A query with no chunk returned is left out and counted as an abstention.
  - MRR = mean of 1 / rank of the first chunk with an anchor, 0 when none.
  - nDCG@K = DCG / ideal DCG. The gain of a chunk is the number of anchors it covers that no better-ranked chunk covered. The ideal list is built greedily from the chunks of the pipeline's own corpus (the chunk that covers most uncovered anchors first). A fixed ideal of one anchor per chunk would punish a pipeline whose chunks are larger and hold two anchors, and the two pipelines cut chunks differently.
  - False positive rate = unanswerable queries with at least one chunk returned / unanswerable queries.
  - False negative rate (abstention) = answerable queries with no chunk returned / answerable queries.
  - Miss rate@K = answerable queries that return chunks but none with an anchor in the first K / answerable queries. This is the "wrong answer" failure and it is the one the citizen notices.
  - Latency = p50 and p95 per stage and in total on the CPU, cold and warm. The report names the CPU and the memory.
- **Corpus.**
  - At least eight documents, six domains (medical, legal, financial, scientific, technical, administrative). Portuguese and English are the main languages. One more language (Spanish or French) is a generalisation check, and a non-Latin sample is optional.
  - At least two documents with parallel Portuguese and English versions: the same content in each language makes cross-lingual recall measurable in both directions. Public bilingual texts with a free licence (for example EU legislation, which is published in both languages, and open-access papers with both abstracts) are the first choice. Each entry in `SOURCES.md` records origin and licence, and only what may be stored in the repository is committed.
  - Synthetic PDFs, generated by code with known content, for the structure features: ruled and borderless tables, nested lists, a table of contents, repeated headers and footers, a reference list, two columns, and heading levels. Their ground truth lets us measure the role and heading detectors directly (precision and recall) and not only through retrieval.
  - Private documents (such as the malaria PDF used so far) can be added by an environment variable. They appear in the report and are not used to choose any setting.
- **Queries.** Eleven files of 12 queries each: factual, conceptual, procedural, misspelled, acronym or identifier, cross-lingual, out-of-context, **out-of-context-hard**, multi-chunk, structural (table or list) and navigation (table of contents and reference list). The hard negatives ask about a topic that sounds like the group (a passport fee against an administrative regulation, a wind turbine against a pump manual) but is not in it. They were added after the first baseline run, because unrelated negatives ("who painted the Mona Lisa?") are too easy: they say nothing about the case that matters. Questions are written by hand with their anchors. A validator test checks that each anchor (or one of its alternatives) occurs in its group's documents, that an unanswerable query has no anchor, that a cross-lingual question is asked in another language than the document that holds the answer, that no anchor is long enough to be cut by a chunk boundary, and that every category and language has enough queries.
- **Tuning and reporting.** Settings are tuned on the `dev` split and reported on the `test` split. Per-domain and per-language results are shown, and a setting that wins in one domain and loses clearly in another is flagged in the design instead of being averaged away.
- **Statistics.** A paired bootstrap on queries gives a 95% interval for every difference between two pipelines. A difference smaller than its interval is not reported as a gain.
- **Ablation.** Each change is added alone and in sequence: eligible pairs, compound identifiers, weighted RRF, structure-aware chunks, context prefix, roles, reranker. Without it a better result could not be credited to a cause.
- **Stopping rule.** A stage stops when two tuning rounds in a row do not improve its main metric by more than the half-width of the interval. The queries that still fail are listed by cause. No rule for one document is added to fix them.
- **Embedding cache.** Embeddings are stored on disk by model name and text hash. A full first run embeds about a thousand chunks (roughly fifteen minutes on the CPU). Later runs read the cache.

### Other decisions kept from the previous revision

- **Vectors on chunks, not documents.** A search compares passages.
- **Exact search, no HNSW.** The filter leaves hundreds or a few thousand rows, so a sequential scan takes milliseconds and never misses a result.
- **One embedding model, CPU only, float32.** Qwen3-Embedding-0.6B is multilingual, Apache 2.0 and not gated. Float32 took 0.95 s per passage against 4.9 s for bfloat16 on the development machine.
- **Memory.** The worker runs one process and exits after each task. The API process frees the model after 10 minutes without use.
- **Own queue and worker.** A document takes about a minute or more on a CPU, so it must not hold SMS and email tasks behind it.
- **Two attempts**, **real progress** (committed per batch), **serial queue**, **three documents per group**, **chunk limit of 2000**, **question in the body**, **storage client by protocol**.
- **Reformulating questions is the agent's job.** A long question made of filler words dilutes both rankings. The engine stays independent of the LLM.

## Trade-offs

| Choice | Gain | Cost | Why chosen |
|---|---|---|---|
| Pairs decided at query time from group statistics | no re-ingestion to change the rule, no word list, adapts to each group | a pair of two common words, such as a real phrase, is no longer matched lexically | the semantic list covers phrases, and the ratio is swept |
| Keep every pair in the index | the rule can change freely | larger index | the index is small next to the embeddings |
| Weighted RRF over score-aware fusion | no score calibration, the baseline is a special case | ignores the margin between cosines | simple and requested. Score-aware fusion stays as a later experiment |
| Thresholds as swept settings, not constants | visible and honest trade-off, no fit to one document | no single magic number, more work before defaults exist | the only approach that is not tuned to a sample |
| Reranker optional and measured | possible gain in order and in the decision to answer | memory, latency, one more model to keep | enabled only if it passes the gates |
| Roles label, never delete or demote | a detector error costs nothing | a table of contents can still take a slot | measured: demoting lowered MRR |
| Layout extractor | headings, tables, columns, page elements | slower ingestion, a new dependency, borderless tables are weak | structure is what the retrieval was missing |
| Context prefix | each chunk knows its section | may add noise to the lexical side, changes the embeddings | decided by ablation |
| Frozen baseline in test code | honest comparison | duplicated code in tests | Rule 2 is respected in the product |

## Known Limits

These are stated now, so they are not discovered later and patched with special cases:

- Languages without spaces and languages the embedder was not trained on (including the local languages of Mozambique) will have weak or no results.
- Misspelled words do not match lexically. The semantic list has to carry them.
- Word endings do not match lexically.
- Scanned PDFs are refused (no OCR).
- Borderless tables, footnotes and unusual layouts may be read in a wrong order.
- Text inside images (such as an infographic) is not read unless the PDF holds it as text, and then it may come out in a jumbled order.
- One absolute cosine threshold cannot be right for every language pair. The benchmark shows how wrong it is, and the reranker is the proposed remedy.
- A question made of filler words still needs the agent to shorten it.

## Baseline benchmark (task 8.5)

Report: `backend/tests/rag_eval/reports/baseline.md` (and `.json`). The frozen baseline engine, 144 queries (12 files of 12), 120 of them answerable, 4 groups, 10 documents, 426 chunks, model `Qwen/Qwen3-Embedding-0.6B`, on 4 CPUs. Nothing was tuned: these are the numbers to beat. The run is reproducible: two runs give identical metrics (`compare_runs.py`). Chunk ids are fixed for the benchmark, and ordered the same way for every pipeline, because ties are broken by id: with random ids a 12-query category moved by up to 0.08 in MRR, and with ids that sort differently per pipeline two identical rankings looked different. That is the size of noise that a category-level difference has to exceed.

The file `short_generic` (short, generic questions such as "What is hypertension?" asked of single-topic documents) was added after the first run, once the first terms experiment showed that the benchmark had no query of the kind that started this revision. It was written to describe a class of question, without reading the results for it. It is reported like every other category.

| Metric (all queries) | Baseline |
|---|---|
| Recall@5 | 0.854 (95% interval 0.792 to 0.912) |
| MRR | 0.747 (0.680 to 0.809) |
| nDCG@5 | 0.766 (0.700 to 0.826) |
| Miss rate@5 (chunks returned, no anchor) | 0.117 |
| False negative rate (abstained on an answerable query) | 0.017 |
| **False positive rate** (answered an unanswerable query) | **0.917** (easy negatives 1.000, hard negatives 0.833) |
| Search time without the question embedding | p50 34 ms, p95 49 ms (16 and 30 ms in the first run: the machine is noisy at this scale) |
| Question embedding | 12.7 s cold (model load included), p50 261 ms warm |
| Resident memory of the process | 123 MB before the model, 2894 MB after |

What the baseline report shows, before any change:

1. **The abstention decision is the largest failure, and it is not the cosine.** Every one of the 12 unrelated questions ("Who painted the Mona Lisa?") was answered, with a top cosine of 0.2 to 0.4. The admission rule let their chunks through only by the **lexical coverage** branch (34 chunks by coverage, 0 by cosine). Cosine alone would have rejected them. The hard negatives are admitted by cosine (24 chunks, top cosine up to 0.62) and by coverage (9 chunks).
2. **One cosine threshold has little room.** The best cosine of unanswerable queries has p10 / p50 / p90 of 0.20 / 0.36 / 0.57. For answerable queries it is 0.48 / 0.67 / 0.80 in the same language and 0.49 / 0.57 / 0.72 across languages. The ranges overlap between 0.48 and 0.57. This is the evidence for evaluating a reranker (Requirement 12.5).
3. **Ranking is good where the text is plain and the question is specific.** Recall@5 is 1.000 for the structural category and 0.917 for factual, procedural, acronym and navigation questions.
4. **The weak points are the ones the revision targets.** Short generic questions on single-topic documents (recall@5 **0.583**, MRR 0.519, the worst category), misspelled questions (0.750, MRR 0.604), Spanish (0.625), and cross-lingual questions (0.833, MRR 0.688).
5. **Cross-lingual retrieval already works** with the semantic list alone (recall@5 0.833 for 12 questions). The cost is in the threshold and not in the retrieval.
6. **The baseline cost is small and it is the reference for Gate 7.** The search adds a few tens of milliseconds to a 261 ms question embedding. The embedder takes 2.9 GB of resident memory, so the "baseline peak" for the memory gate is about 2.9 GB.

## Stage 1 result: terms (tasks 9.1 to 9.3)

Reports: `reports/terms-stage.md` (baseline against proposed on `test`), `reports/sweep-pair-ratio.md` and `reports/sweep-protect-digits.md` (sweeps on `dev`).

| Pipeline | Split | Recall@5 | MRR | nDCG@5 | FPR | FNR |
|---|---|---|---|---|---|---|
| baseline | test | 0.867 | 0.745 | 0.769 | 0.917 | 0.033 |
| proposed (terms only) | test | 0.842 | 0.722 | 0.749 | **0.333** | 0.050 |
| baseline | all | 0.854 | 0.747 | 0.766 | 0.917 | 0.017 |
| proposed (terms only) | all | 0.808 | 0.715 | 0.733 | **0.292** | 0.050 |

What was learned:

1. **The change that matters is not the one that was planned.** The pair eligibility rule (`RAG_PAIR_MAX_DF_RATIO`) and the protection of digits (`RAG_PAIR_PROTECT_DIGITS`) **do not change the ranking**: with the admission switched off, MRR and nDCG@5 are identical to the baseline for every ratio from 1.0 to 0.1 and with the protection on or off. The semantic list carries the ranking on this benchmark.
2. **What moved the false positive rate was the divisor of the lexical coverage.** The first SQL dropped a word that no chunk holds from the divisor. "Qual é a capital da Austrália?" was then judged by "qual", "é", "a" and "da" alone, and a chunk with "qual" reached a coverage of 0.83. A word of the question that the group does not know now counts, with the weight of a term found in a single chunk (a weight of document frequency 0 was tried first and was too severe: one inflected word that the group does not hold removed a chunk that matched two of three terms). With it, none of the 6 unrelated questions of `test` got an answer (the baseline answered all of them), and the false positive rate of all unanswerable questions fell from 0.917 to 0.292.
3. **The price is a lower recall and MRR with the admission rule of the baseline.** Recall@5 0.854 to 0.808 and MRR 0.747 to 0.715, because answerable questions whose lexical coverage used to pass by inflation are now abstained (FNR 0.017 to 0.050). The ranking itself is unchanged. Gate 3 (no regression) is **not met yet**, and it is expected to be met by the stages that follow (weighted fusion, the thresholds of task 14, the reranker), not by this one. This stage reaches the abstention targets (FPR 0.292 at most 0.30, FNR 0.050 at most 0.05) with no margin.
4. **The `RAG_PAIR_MAX_DF_RATIO` plateau.** Values from 0.5 to 0.1 give the same results. The default is 0.3, the middle of the plateau. This is a choice for robustness and not for a gain. If the next stages show no use for it either, it should be removed, not kept as an unused setting.
5. **The short generic questions are the open problem.** Their recall@5 in `dev` is 0.333 (2 of 6) before and after the change. They need the ranking stages: the fusion weights, the context prefix and the reranker.
6. **A hidden hard-coded rule would be caught.** The renaming property (Property 18) was checked by a mutation: a rule that dropped the words starting with "a" made it fail at once.
## Stage 2 result: weighted fusion (tasks 10.1 and 10.2)

Reports: `reports/sweep-fusion-k.md`, `sweep-fusion-weight.md`, `sweep-candidates.md` (sweeps on `dev`, 72 queries, MRR difference by paired bootstrap).

| Setting | Chosen | Evidence |
|---|---|---|
| `RAG_FUSION_K` | 20 | MRR (without the admission gate) +0.024 against 60, interval [+0.003, +0.059], excludes zero. 100 gives the same ranking as 60 |
| `RAG_FUSION_WEIGHT_LEXICAL` | 0.5 (semantic 1.0) | Weights 0.25 to 1.0 are not separable on 72 queries (all intervals but one include zero). 0.5 was the highest MRR among them (+0.023 against 1.0). Weight 0 (semantic only) has a similar MRR and the best `short_generic`, so the lexical list is worth little on this corpus and its main use is the abstention coverage |
| `RAG_CANDIDATES_PER_LIST` | 30 | Same MRR as 20 (+0.000), but `short_generic` Recall@5 0.333 to 0.500 because the right chunk can be below position 20 |

The honest reading is that the fusion weights alone do not reach the MRR and nDCG targets. They are small settings that do no harm, and the next stages carry the rest.

## Stage 3 result: structure (tasks 11.1 to 11.6)

Reports: `reports/structure-stage.md` (baseline against proposed), `reports/s-prefix.md` and `abl-prefix.md` (section path before the text), `reports/s-text.md` (`pypdf` text extractor instead of the layout extractor). The structure check `python -m tests.rag_eval.structure_check` compares the extractor with `corpus/truth/*.json`.

**Ranking.** Structure does not move the ranking on this corpus. The proposed pipeline has MRR 0.747 and nDCG@5 0.766 on all 144 queries, the same as the baseline. The three ablations (section path before the text, layout against text extractor, a chunk break at the top heading) have intervals that include zero. The first and the last were removed from the code (stopping rule). The layout extractor stays because the roles (task 12), the tables and the page numbers depend on it and it costs no ranking quality.

**Extractor comparison (task 11.5)**, on the 10 PDFs (78 pages):

| Extractor | Headings found | Tables found | Table of contents found | Reference list found | Time | Peak memory |
|---|---|---|---|---|---|---|
| `pypdf` text | none (recall 0.00 in 10 of 10 documents) | 0 of 11 tables | 0 of 6 | 0 of 1 | 4 ms per page | 38 MB |
| `pdfplumber` layout | recall 1.00 in 10 of 10, precision 0.82 to 0.97 | 11 of 11 (every row) | 6 of 6 | 1 of 1 (6 of 6 entries) | 62 ms per page | 191 MB |

An 80-page document takes about 5 seconds to read, far below the ingestion budget. `Docling` was not evaluated: the layout extractor passes the fixtures, so the condition of the decision (see "Docling") did not happen. The precision below 1.00 comes from lines that the truth does not list as headings (the document title and a "Contents" line), not from body text. The PDFs are synthetic or public and clean. A scanned or irregular PDF can do worse, and the private malaria PDF has not been measured.

**Chunks.** 411 chunks against 426 for the old cutting. Tables are kept whole with their header, and a chunk keeps its section path, its pages and its role.

**Abstention.** FPR on all queries 0.333 and FNR 0.042 (baseline 0.917 and 0.017). This came from the coverage divisor of stage 1 and not from the structure.

## Stage 4 result: roles (tasks 12.1 to 12.3)

Report: `reports/sweep-role-weights.md` (sweep on `dev`, 72 queries, MRR without the admission gate, paired bootstrap against no weights).

| Weights | MRR | Difference against no weights |
|---|---|---|
| none | 0.756 | |
| toc 0.5 | 0.716 | -0.040 [-0.099, +0.010] |
| toc 0.25 | 0.710 | -0.047 [-0.111, +0.009] |
| toc 0.5, references 0.7 | 0.702 | -0.054 [-0.121, +0.003] |
| toc 0.1, references 0.1 | 0.694 | -0.063 [-0.136, +0.001] |

Every weight lowers MRR and none helps, so `RAG_ROLE_WEIGHTS` and its code were removed (stopping rule). The cause was not investigated further: the benchmark has no question that a table of contents pollutes, so a demotion has nothing to gain here, and the questions of the structural and navigation categories may need those chunks. The detector itself is accurate on the corpus (precision and recall 1.00 for the table of contents and the reference list, see Stage 3). The role stays as a stored label and a returned field, and a chunk never mixes roles. A document where a table of contents drowns the answers is a case the benchmark does not contain. If one appears, the label is already there for a weight to be added and measured.
## Stage 5 result: reranker and thresholds (tasks 13 and 14)

Reports: `reports/sweep-rerank-mmarco.md`, `sweep-rerank-topn*.md`, `sweep-rerank-mode.md`, `sweep-rerank-bge.md`, `sweep-thr-sim.md`, `sweep-thr-cov.md`, `sweep-thr-rerank.md` (all `dev`).

| Candidate | MRR without gate (dev) | Resident memory | Time for 21 pairs | Decision |
|---|---|---|---|---|
| none | 0.756 | | | |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (top 10) | 0.872 (+0.115 [+0.040, +0.194]) | +451 MB with the embedder loaded; cold load 4.4 s | 0.15 s | **ships** |
| `BAAI/bge-reranker-v2-m3` (top 10) | 0.858 (+0.101) | about 2.0 GB alone; load 8 s | 1.5 s | not better, 2.3× the memory |
| `Qwen3-Reranker-0.6B` | not evaluated | 2.3 GB alone, load 523 s on first download | 2.0 s | stopped: the owner asked for the essentials |

- `RAG_RERANK_TOP_N=10` (plateau 10 to 20, 5 and 7 are lower, 15 and above lose 0.014 to 0.022 with an interval that excludes zero for 20 and 30). `RAG_RERANK_MODE=replace` (`fuse` is not different: -0.015 [-0.068, +0.042]).
- Gates: memory +0.45 GB (limit +0.6 GB), a search with a cold reranker load takes about 5 s (limit 60 s). `RAG_MODEL_RESIDENCY=single` exists and was not needed to pass the memory gate, so `shared` stays the default. It was implemented and its code path is small, but its latency cost (one embedder load of about 13 s per question) was not benchmarked.
- **Thresholds.** The first sweeps changed nothing because the benchmark `Admission()` ignored `RAG_MIN_*` for the new pipeline. This was fixed. With the fix: raising `RAG_MIN_SIMILARITY` above 0.50 or `RAG_MIN_LEXICAL_COVERAGE` above 0.60 trades fewer false positives for more false negatives (0.55: FNR 0.067, 0.60: FNR 0.100; coverage 0.7: FNR 0.050 and `acronym_identifier` falls to 0.667). The values 0.50 and 0.60 stay. A reranker score threshold (`RAG_RERANKER_MIN_SCORE`) was tried and removed: the false positive rate never went below 0.167 and the false negative rate rose from 0.017 to 0.10 at 0.05.

## Final result (task 16, `reports/final.md`)

| Split | Pipeline | MRR | nDCG@5 | Recall@5 | FPR | FNR |
|---|---|---|---|---|---|---|
| test (held out, 72 queries) | baseline | 0.745 | 0.769 | 0.867 | 0.917 | 0.033 |
| test | proposed | 0.768 | 0.789 | 0.858 | 0.417 | 0.067 |
| all (144) | baseline | 0.747 | 0.766 | 0.854 | 0.917 | 0.017 |
| all | proposed | 0.794 | 0.807 | 0.854 | 0.333 | 0.042 |

By category (all, proposed): misspelled Recall@5 0.833 (baseline 0.750), short_generic 0.750 (baseline 0.583), out-of-context FPR 0.000 and out-of-context-hard FPR 0.667 (baseline 1.000 and 0.833).

**Targets.** Met: false positive rate fell from 0.917 to 0.333, false negative rate on all queries is 0.042 (limit 0.05), memory and time gates, no regression of Recall@5. **Not met:** MRR 0.794 (target 0.85), nDCG@5 0.807 (target 0.87), misspelled Recall@5 0.833 (target 0.85), FPR 0.333 on all and 0.417 on `test` (limit 0.30), FNR 0.067 on `test`. The test split has 72 queries, so these numbers have wide intervals.

## Known limits (from the final run)

- Questions about a subject that is close to the documents but not in them (hard negatives) are still answered 2 times in 3. A similarity or coverage threshold cannot separate them without losing true answers, and the reranker score did not either. A bigger model or an explicit "answerable" classifier is the next step.
- The ranking targets need a stronger reranker than the one that fits the memory budget. `bge-reranker-v2-m3` did not do better on this benchmark.
- The structure detectors were measured on synthetic and public PDFs only. A scanned or irregular PDF can do worse. The private malaria PDF was not measured.
- Local languages of Mozambique are not covered by any of the models.

## Baseline measurements (history)

These were made on one 685-passage legal PDF and one 82-page medical PDF during the first version. They explain why this revision exists. They are not used to choose any value.

- Legal PDF: passages ending in a complete sentence went from 90% to 99%. The query "artigo 2" went from position 30 (semantic only) to positions 1 and 2.
- Medical PDF, 122 chunks: "O que e malaria" put the definition passage last. The BM25 list had six chunks at the top because of the pairs "que e", "e malaria" and "o que", and the definition was at position 24. "sintomas de malária grave" put a table of contents (cosine 0.68) above the passage that lists the signs (cosine 0.82), because the table of contents was also at position 4 of the lexical list. Questions of one word returned the table of contents and the credits page with cosines of 0.62 to 0.70.

## Correctness Properties

1. **Tenant isolation.** For any question, institution and group, every returned chunk has that institution's id and that group's id.
2. **Ready only.** For any search, every returned chunk belongs to a document whose status is `ready`.
3. **Bounded results.** For any `max_responses` from 1 to 10, the result has at most that many items. Without a reranker they are ordered by non-increasing score.
4. **Empty is not an error.** For any group without a `ready` document, a search returns `success: true` and an empty list.
5. **No duplicates.** For any group, two uploads with the same file content never leave two documents.
6. **Consistent progress.** For any document, `0 <= processed_chunks <= chunk_count`, and `status = ready` implies `processed_chunks = chunk_count` and `chunk_count > 0`.
7. **Clean retry.** For any document, after a failed attempt and a retry, no chunk index appears twice.
8. **Cascade delete.** For any deleted document, no chunk and no MinIO object remain for it.
9. **Caller identity only.** For any request, the institution used is the one in the JWT, whatever the body or query contains.
10. **Fusion is order-stable.** For any set of rankings and non-negative weights, a chunk found in more lists never scores below the same chunk found in fewer, and equal scores are ordered by id.
11. **Lexical statistics are scoped.** For any group, the document frequencies, the chunk count and the average length use only `ready` chunks of that group.
12. **Chunks are bounded and complete.** For any text, every chunk has 1 to 800 characters, no NUL byte, and every word of the text outside the repeated page elements appears in some chunk.
13. **Overlap only inside a paragraph.** For any text, a chunk that begins with repeated text begins inside a paragraph that the previous chunk did not finish.
14. **Terms follow chunks.** For any chunk, its terms are those of its indexed text, and deleting the chunk or its document leaves no term behind.
15. **Baseline equivalence.** With `k = 60`, both weights 1.0 and `RAG_PAIR_MAX_DF_RATIO = 1.0`, the fusion of two lists equals the baseline RRF.
16. **Lexical never subtracts.** For any chunk, adding a lexical list with any non-negative weight does not lower its fusion score.
17. **Empty lexical gives the semantic order.** For any semantic ranking, an empty lexical ranking gives the same order.
18. **No hard-coded word.** For any set of chunks and a question, replacing every word by a new word through a one-to-one map that keeps length, case pattern, digits and punctuation gives the same lexical ranking.
19. **The original question reaches the embedder.** For any question, the text passed to the embedding client equals the trimmed question. Only the lexical query is derived from it.
20. **Roles never delete.** For any document, the union of its chunk texts contains every word of the extracted text, except the repeated page elements, which are stored in `documents.metadata`.
21. **Role is no filter.** The admission of a chunk does not depend on its role.
22. **Headings stay with their text.** For any chunk that ends where a heading begins, the heading is at the start of the next chunk.
23. **Table header repeats.** For any table cut into several chunks, each chunk starts with the header row.
24. **Contract is additive.** For any result, the old fields are present with the same names and types. New fields are only added.
25. **Reranker is optional.** For any search, a missing, failing or disabled reranker gives the fusion order and no error.

## Error Handling

- Business failures return the envelope with `success: false`, a short English message and the endpoint's `local`.
- Unexpected errors return `Something went wrong: <detail>`.
- A failed ingestion stores a short message in `documents.error`. Stack traces go to the log only.
- A reranker failure is logged and ignored (Property 25).
- The watchdog frees a document left in `processing` by a crashed worker. It counts 10 minutes since the last progress update, so a slow document that keeps advancing is not cut off.

## Testing Strategy

Fast tests (default run, fake embedder and fake reranker, no model is loaded):

- Isolation by institution and by group in the semantic and lexical search, `ready` only (Properties 1, 2, 9, 11).
- Upload rules, listing, delete, ingestion progress, retry and watchdog (Properties 5 to 8).
- Lexical terms: compound identifiers, diacritics by script, eligible pairs from group statistics, protected digit tokens, empty lexical query, the renaming property (Property 18). Samples in several scripts and languages.
- Fusion: weighted RRF, baseline equivalence, never subtracts, empty lexical (Properties 10, 15, 16, 17).
- Admission with each setting on and off, and the roles (Property 21).
- Extraction and structure, on generated PDFs with known content: heading levels, section paths, repeated page elements, table of contents and reference detection, columns, list and table chunking (Properties 12, 13, 20, 22, 23). Hypothesis properties for chunk size and completeness.
- The reranker client: disabled, failing, a fake scorer, `replace` and `fuse` (Property 25).
- API contract: old fields unchanged, new fields added (Property 24).
- Metrics: hand-computed expected values for Recall, Precision, MRR, nDCG, FPR, FNR, miss rate and the bootstrap.
- Benchmark validator: anchors exist, categories and languages are complete, no `test` query used by a sweep.

Benchmark (explicit run, real models, not in CI by default): the report of Requirement 16.

## Acceptance Criteria for Approval

See Requirement 17. In short:

1. **Guarantees:** isolation, `ready` only, the endpoint contract and every existing test pass at 100%.
2. **No hard-coding:** the renaming property passes and no `RAG_*` value is a literal.
3. **No regression** against the baseline, overall and per category, beyond the 95% interval, for Recall@5, MRR, nDCG@5, false positive rate and false negative rate.
4. **Improvement:** MRR and nDCG@5 improve overall with an interval that excludes zero. Approved targets: MRR at least 0.85, nDCG@5 at least 0.87, Recall@5 of the misspelled category at least 0.85 (baseline 0.784, 0.802 and 0.750).
5. **Abstention:** the false positive rate on out-of-context queries (unrelated and hard) is at most 0.30, with a false negative rate of at most 0.05 (baseline 0.917 and 0.019).
6. **Cross-lingual:** Recall@5 is not below the baseline, and the gap to the same-language result is reported.
7. **Latency and cost:** p95 search latency without a reranker grows by at most 20% and ingestion time per page by at most 2×. A search, model loads included, takes at most 60 seconds at p95. The reranker is on by default only if it passes 3 to 6 and its peak memory is at most the baseline's plus 0.6 GB (or equal in `single` mode).
8. **Stopping rule** followed, and the failing queries listed as limits.

## Decisions of the Owner

1. **Memory: the minimum possible.** The size of the VM is unknown, so the design assumes the smallest one. The system must not add resident memory by default. Memory, not time, is the binding limit.
2. **Time: a search may take up to 60 seconds**, including the load of any model. This is generous for a CPU and it lets the system trade time for memory (see "Model residency" below).
3. **Languages: English and Portuguese first.** The benchmark and the gates weigh these two, in both directions. A third language is only a generalisation check. Local languages of Mozambique stay a known limit.
4. **Benchmark documents:** free-licence public documents and synthetic PDFs are allowed. The malaria PDF stays private, appears in the reports and is never used to choose a setting.
5. **Docling: not planned.** It is evaluated only if the light extractor fails the structure fixtures (see below).

### Model residency

With a 60 second budget and minimal memory, keeping two models loaded at the same time is the expensive choice. `RAG_MODEL_RESIDENCY=single` keeps one model in memory: the embedder loads, embeds the question and is released, then the reranker loads, scores the candidates and is released. A model load from the local cache takes seconds, so the search stays well inside 60 seconds and the peak memory is that of the larger model, not the sum. `shared` keeps both loaded until idle and is faster for repeated questions. The benchmark measures both against the budgets of Requirement 17.10. The reranker that ships is the smallest one that passes the gates: `mmarco-mMiniLMv2-L12-H384-v1` (about 0.5 GB, and Portuguese and English are among its 14 languages) is the first candidate. `bge-reranker-v2-m3` and `Qwen3-Reranker-0.6B` are measured on the development machine for information, and ship only if they fit the memory budget in `single` mode and give a gain that the small model does not.

### Docling

The light extractor (`pdfplumber`) is built first. `Docling` is evaluated only if the structure fixtures show that `pdfplumber` cannot reach the accuracy the owner approves for tables, headings or reading order. Reasons: it adds layout and table models, more memory during ingestion, more time per page and a larger image, and the project asked for the minimum.
