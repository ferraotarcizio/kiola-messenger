# Implementation Plan: RAG Infrastructure

## Overview

Backend first (`backend/app/modules/rag_infra/`, the two integrations and the Celery worker), then the frontend (`frontend/src/`). Tests were written together with the code and are not optional: tenant isolation is the main promise of the feature. The feature stops at retrieval: the LLM reply and the escalation to an operator belong to the inbound-SMS feature.

## Tasks

- [x] 1. Infrastructure, storage and embeddings
  - [x] 1.1 Add dependencies, containers and settings
    - `requirements.txt`: `python-multipart`, `boto3`, `pypdf`, `sentence-transformers`; the CPU build of PyTorch is installed first in the `Dockerfile`
    - `docker-compose.yml`: volume `hf_cache`, dedicated service `worker-rag` (`-Q rag --concurrency=1 --max-tasks-per-child=1`)
    - `backend/.env.example`: `MINIO_BUCKET=kiola-messenger`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_IDLE_SECONDS`, `RAG_MIN_SIMILARITY`
    - _Requirements: 3.1, 3.2, 8.2, 8.3, 8.4_
  - [x] 1.2 Create the storage client
    - `integrations/storage/client.py` with `ensure_bucket` (called at API start-up), `put_pdf`, `get_object_bytes`, `delete_object`
    - _Requirements: 1.5, 8.3_
  - [x] 1.3 Create the embeddings client
    - `embed_documents`, `embed_question` (query instruction, normalised) and `release_model`, forced to float32 on the CPU
    - Idle release after 10 minutes in the API process (lock plus daemon timer)
    - _Requirements: 3.1, 3.3, 3.4_

- [x] 2. Data model, document service and ingestion
  - [x] 2.1 Create models and migration
    - `DocumentStatus`, `Document`, `DocumentChunk`, composite FKs, unique constraints, progress CHECK, indexes
    - Alembic migration `c4d8a1f2e6b7` with `CREATE EXTENSION IF NOT EXISTS vector`; models registered in `db/registry.py` and `alembic/env.py`
    - _Requirements: 3.5, 8.1_
  - [x] 2.2 Implement the document service and the search
    - `upload_document` (validation, hash, duplicate and inactive-group checks, MinIO write, queueing, clean-up on failure), `list_documents` (one joined query, paginated), `get_document`, `delete_document`
    - `search_response` filtered by institution, group and `ready` status, with `RAG_MIN_SIMILARITY` and `max_responses` from 1 to 10, in one statement that computes the distance once
    - `count_documents` and the limit of 3 documents per group (group row locked while counting)
    - _Requirements: 1.1 to 1.7, 4.1 to 4.3, 4.7, 5.1 to 5.4_
  - [x] 2.3 Implement ingestion and the Celery tasks
    - `extract_text`, `split_chunks`, `run_ingestion` with progress committed per batch of 16
    - `ingest_document_task` (two attempts, memory release) routed to the queue `rag`, and the watchdog `fail_stalled_documents_task` on Celery Beat
    - _Requirements: 2.1 to 2.10_

- [x] 3. API
  - [x] 3.1 Create schemas and the router
    - `POST /rag-infra/upload-documents`, `GET /rag-infra/documents`, `GET` and `DELETE /rag-infra/documents/{id}`, `POST /rag-infra/responses`
    - Register the router in `api_router.py`; the group is checked before the model is loaded
    - _Requirements: 1.1, 1.7, 4.4 to 4.6, 5.1 to 5.4_

- [x] 4. Backend tests
  - [x] 4.1 Write the backend tests
    - Search and isolation (including a Hypothesis property), upload rules, listing, delete, ingestion with a fake embedder, retry, watchdog, router envelope, tasks and the embeddings client
    - **Property 1: Tenant isolation**
    - **Property 2: Ready only**
    - **Property 3: Bounded and ordered results**
    - **Property 4: Empty is not an error**
    - **Property 5: No duplicates**
    - **Property 6: Consistent progress**
    - **Property 7: Clean retry**
    - **Property 8: Cascade delete**
    - **Property 9: Caller identity only**
    - _Requirements: 8.5_

- [x] 5. Frontend
  - [x] 5.1 Add the shared `LoadingBar`
    - `components/common/LoadingBar.tsx` with states `idle`, `active`, `success`, `error`, a percentage and `progressbar` semantics
    - _Requirements: 6.5, 7.3_
  - [x] 5.2 Add the frontend API layer
    - `types/documents.ts`, `helpers/documents.ts`, `lib/api/documents.ts` (XHR upload with progress), `lib/groups.ts` (all active groups), `pageSize` in `listGroups`
    - `app/api/rag-infra/[...path]/route.ts`: allow-listed proxy that adds the JWT
    - _Requirements: 6.2, 6.3, 6.5_
  - [x] 5.3 Build the add-document page
    - `hooks/useDocumentUpload.ts`, `components/documents/UploadDocuments.tsx`, route `/dashboard/documents/add`
    - _Requirements: 6.1 to 6.8_
  - [x] 5.4 Build the document list page
    - `components/documents/ListDocuments.tsx`, route `/dashboard/documents/list`, polling while a row is in progress, delete with confirmation
    - _Requirements: 7.1 to 7.4_

- [x] 6. Final checkpoint
  - [x] 6.1 Check the whole flow
    - Add a PDF, watch the progress, ask a question, delete the document, confirm that memory returns after the task and that MinIO and the database are empty
    - _Requirements: all_

- [x] 7. Hybrid search and structure-aware chunks
  - [x] 7.1 Add the lexical module and the inverted index
    - `lexical.py` (`fold`, `tokenize`, `terms_of`, `query_terms`), the model `DocumentChunkTerm`, `DocumentChunk.token_count`, and a migration
    - _Requirements: 2.11, 8.1_
  - [x] 7.2 Replace the chunk cutting
    - `chunking.py` with paragraph detection from line lengths, sentence splitting, the separator hierarchy, packing and the overlap rule; `ingestion.py` stores the terms with every batch
    - _Requirements: 2.3, 2.11_
  - [x] 7.3 Implement the hybrid search
    - `search.py` (`semantic_search`, `lexical_search` with BM25 in SQL, `fuse_rankings` with RRF), `service.search_response` with the admission rule, the new response fields and defaults, and the settings `RAG_MIN_SIMILARITY=0.50` and `RAG_MIN_LEXICAL_COVERAGE=0.60`
    - _Requirements: 4.1 to 4.10, 8.3_
  - [x] 7.4 Write the tests and measure on a real document
    - **Property 10: Fusion is order-stable**
    - **Property 11: Lexical statistics are scoped**
    - **Property 12: Chunks are bounded and complete**
    - **Property 13: Overlap only inside a paragraph**
    - **Property 14: Terms follow chunks**
    - _Requirements: 8.5_

- [x] 8. Evaluation foundation (before any retrieval change)
  - [x] 8.1 Freeze the baseline
    - Copy the current `chunking.py`, `lexical.py`, the fusion function, the lexical SQL and the admission rule to `backend/tests/rag_eval/baseline/` as test code. A hash test (`test_rag_eval_baseline.py`) keeps the files frozen. The tag `rag-baseline-v1` could not be made because the revision is not committed
    - _Requirements: 16.1, 16.8_
  - [x] 8.2 Write the metrics
    - `metrics.py` with Recall@K, Precision@K, MRR, nDCG@K, false positive rate, false negative rate, miss rate@K, latency percentiles and the paired bootstrap. `tests/test_rag_eval_metrics.py` with hand-computed expected values
    - _Requirements: 16.6, 16.7, 16.10_
  - [x] 8.3 Build the corpus
    - At least eight documents in six domains. Portuguese and English are the main languages, with two parallel pt/en documents. One more language as a generalisation check. `SOURCES.md` with origin and licence for each
    - Generators for the synthetic structure PDFs: ruled and borderless tables, nested lists, table of contents, repeated headers and footers, reference list, two columns, heading levels
    - Optional private documents through an environment variable, excluded from tuning
    - _Requirements: 16.2, 16.3_
  - [x] 8.4 Write the queries
    - JSONL per category (factual, conceptual, procedural, misspelled, acronym or identifier, cross-lingual, out-of-context, multi-chunk, structural, navigation), at least 12 each, with anchors, language, `answerable` and the `dev` or `test` split
    - A validator test: every anchor occurs in its group (a fact may repeat, so not exactly once), unanswerable queries have none, every category and language is covered. A second out-of-context file with hard negatives was added after the first baseline run
    - _Requirements: 16.4, 16.5, 17.3_
  - [x] 8.5 Build the runner and measure the baseline
    - `pipelines.py`, `run.py` with the embedding cache, the side-by-side report, the per-category, per-language, per-domain and per-language-pair tables, the threshold curves and the ablation table. Run it for the baseline only
    - **Checkpoint:** the owner reads the baseline report and sets the absolute targets, the latency budget and the memory budget (Gates 4 and 7)
    - _Requirements: 16.8, 16.9, 17.7, 17.10_

- [x] 9. Lexical terms
  - [x] 9.1 Rewrite tokenisation and query terms
    - `lexical.py`: NFKC and case folding, diacritics removed only for Latin, Greek, Arabic and Hebrew, words plus compound identifiers, `build_lexical_query` with candidate pairs and their digit flag
    - _Requirements: 9.1, 9.2, 9.3, 9.5_
  - [x] 9.2 Make pairs eligible from the group statistics
    - `search.py`: extend the lexical statement with the `eligible` step (`RAG_PAIR_MAX_DF_RATIO`, digit protection), coverage over eligible terms only, `RAG_CANDIDATES_PER_LIST`
    - _Requirements: 9.4, 9.6, 9.7, 4.3_
  - [x] 9.3 Test it
    - Compound identifiers, diacritics by script, eligible pairs, digit protection, empty lexical query, samples in several scripts
    - **Property 18: No hard-coded word** (renaming property)
    - **Property 14: Terms follow chunks**
    - **Property 11: Lexical statistics are scoped**
    - _Requirements: 9.8, 17.1, 17.2_

- [x] 10. Weighted fusion
  - [x] 10.1 Implement weighted RRF and the settings
    - `fuse_rankings(rankings, weights, k)`, the settings `RAG_FUSION_K`, `RAG_FUSION_WEIGHT_SEMANTIC`, `RAG_FUSION_WEIGHT_LEXICAL`, with equal weights reproducing the baseline
    - Confirm that `embed_question` receives the trimmed original question and nothing else
    - _Requirements: 10.1 to 10.7, 8.5_
  - [x] 10.2 Test it
    - **Property 10: Fusion is order-stable**
    - **Property 15: Baseline equivalence**
    - **Property 16: Lexical never subtracts**
    - **Property 17: Empty lexical gives the semantic order**
    - **Property 19: The original question reaches the embedder**
    - _Requirements: 17.1, 17.2_

- [x] 11. Structure-aware extraction and chunking
  - [x] 11.1 Add the extractor interface and the layout extractor
    - `extraction.py` with the `Extractor` protocol, `Block`, `ExtractedDocument`, the layout implementation (words with position and font, tables, column order) and a `pypdf` implementation kept for comparison
    - Add `pdfplumber` to `requirements.txt` and rebuild the image
    - _Requirements: 13.1, 13.9, 13.10_
  - [x] 11.2 Add the structure functions
    - `structure.py`: heading detection by font statistics and numbering patterns, the line-length fallback, section paths, repeated page elements
    - _Requirements: 13.2, 13.3, 13.4, 14.1_
  - [x] 11.3 Cut chunks from blocks
    - `chunking.py`: lists with their introduction, tables as `cell | cell` rows with the header repeated, headings with their text, section path and pages. The optional context prefix and the top-heading break were measured, gave no gain and were removed
    - _Requirements: 13.5, 13.6, 13.7, 13.11_
  - [x] 11.4 Store the new data
    - Migration for `document_chunks.section_path`, `page_start`, `page_end`, `role` and `documents.metadata`. Update the models, the ingestion and the result schema (new optional fields only)
    - _Requirements: 2.12, 13.8, 8.1, 4.8_
  - [x] 11.5 Compare the extractors
    - Run `tests/rag_eval/structure_check.py` and the benchmark with `pypdf` and the layout extractor. Accuracy, time per page and memory are recorded in the design (Stage 3). Evaluate `Docling` only if the layout extractor fails the accuracy the owner approves
    - _Requirements: 13.10, 17.10_
  - [x] 11.6 Test it
    - Generated PDFs with known content. Hypothesis properties for size and completeness
    - **Property 12: Chunks are bounded and complete**
    - **Property 13: Overlap only inside a paragraph**
    - **Property 22: Headings stay with their text**
    - **Property 23: Table header repeats**
    - _Requirements: 17.1, 17.2_

- [x] 12. Roles
  - [x] 12.1 Classify roles
    - `structure.classify_roles` for `toc` and `references` from structural signals only, `ChunkRole`, the settings `RAG_TOC_MIN_LINES`, `RAG_REFERENCES_DENSITY`, `RAG_REPEAT_PAGE_RATIO`, `RAG_PAGE_BAND_RATIO`
    - _Requirements: 14.1 to 14.4_
  - [x] 12.2 Apply role weights (measured, removed)
    - A weight per role (`RAG_ROLE_WEIGHTS`) lowered MRR on `dev` in every setting (`reports/sweep-role-weights.md`) and was removed. The role stays a label
    - _Requirements: 14.5, 4.10_
  - [x] 12.3 Test it
    - Detector precision and recall on the structure fixtures, navigation questions still answered
    - **Property 20: Roles never delete**
    - **Property 21: Role is no filter**
    - _Requirements: 14.6, 14.7, 17.1_

- [x] 13. Reranker
  - [x] 13.1 Add the integration
    - `integrations/reranker/client.py` with lazy load, lock, idle release, float32 on the CPU and a safe fallback, disabled when `RAG_RERANKER_MODEL` is empty
    - _Requirements: 12.1, 12.6_
  - [x] 13.2 Wire it into the search
    - `search_response`: rerank the first `RAG_RERANK_TOP_N`, modes `replace` and `fuse`, `RAG_RERANKER_MIN_SCORE`, the `rerank_score` field
    - _Requirements: 12.4, 12.5, 12.7, 4.8, 4.9_
  - [x] 13.3 Evaluate the candidates (Qwen3 stopped by the owner, see the design)
    - Run `mmarco-mMiniLMv2-L12-H384-v1` first, then `bge-reranker-v2-m3` and `Qwen3-Reranker-0.6B` on the development machine for information. Measure `shared` and `single` residency. Record the metrics, latency, peak memory, download size and licence in the design
    - Add the setting `RAG_MODEL_RESIDENCY` to the embeddings and reranker clients
    - _Requirements: 12.2, 12.3, 12.9, 12.10_
  - [x] 13.4 Test it
    - **Property 25: Reranker is optional** (disabled, failing and fake scorer)
    - _Requirements: 17.1_

- [x] 14. Thresholds and cross-lingual validation
  - [x] 14.1 Sweep the thresholds (the relative margin and the reranker threshold were dropped: no gain)
    - `RAG_MIN_SIMILARITY`, `RAG_MIN_LEXICAL_COVERAGE`. Publish the false positive and false negative curves per domain and per language pair
    - _Requirements: 11.1 to 11.6_
  - [x] 14.2 Validate cross-lingual retrieval
    - Report Recall@K and the false negative rate per language pair against the same-language result. Record the trade-off of a single threshold and list the languages that are known limits
    - _Requirements: 15.1 to 15.5_

- [x] 15. Tuning and defaults
  - [x] 15.1 Tune on `dev` in stages
    - Order: terms (9), weights and depth (10), structure and prefix (11), roles (12), reranker (13), thresholds (14). Apply the stopping rule of Requirement 17.11 to each stage. Do not tune on `test` and do not tune on private documents
    - _Requirements: 16.5, 17.11_
  - [x] 15.2 Write the defaults
    - Copy the chosen values to the settings table in `design.md` with the report name, to `.env.example` with a comment each, and to the code defaults. List the queries that still fail, by cause, as known limits
    - _Requirements: 8.3, 8.5, 11.4_

- [x] 16. Final checkpoint
  - [x] 16.1 Check the gates
    - Run the default tests, `ruff` and the benchmark on `test`. Check Gates 1 to 7 of Requirement 17 and present the report for approval
    - _Requirements: 17.4 to 17.10_

## Notes

- Task 9 is complete (code, 36 new tests, the renaming property checked by a mutation, and the stage report in the design). It added `config.py` (every `RAG_*` setting is read there), split `service.search_response` into `find_candidates` and `apply_admission`, and added the pipeline `proposed` and `sweep.py` to the benchmark. Gate 3 is not met yet by the terms alone: see "Stage 1 result" in the design. The ranking is unchanged, and the abstention targets are reached.
- Task 8 is complete (baseline report: `backend/tests/rag_eval/reports/baseline.md`). The benchmark runs with `docker compose exec backend python -m tests.rag_eval.run --name <name> --pipelines baseline`. Embeddings are cached, so a rerun takes about a minute. Tasks 9 to 16 wait for the owner to set the targets of Gates 4 and 7 (checkpoint of task 8.5).
- Tasks 1 to 7 are complete (first version and first hybrid search). Backend: 67 tests pass and `ruff` is clean. Frontend: `tsc` and `eslint` are clean. Tasks 8 to 16 are the revision defined in Requirements 9 to 17 and are not started.
- No code is changed until this spec is approved. Task 8 comes first so that every later change is measured against the same baseline.
- The measurements recorded below belong to the first version and one document each. They explain the revision. They are not used to choose any value.
- Ingestion has its own queue and worker (`worker-rag`) so that SMS and email tasks never wait behind a document.
- Float32 is forced for the model: on the development CPU, bfloat16 took 4.9 s per passage and float32 took 0.95 s.
- A PDF above 2000 chunks is refused with `The PDF has too much text.`
- A group holds at most 3 documents that are not `failed`. Search time in the worst case (3 x 2000 chunks, 46 000 chunks in the table) is about 21 ms.
- Embedding batches have 4 chunks: the throughput is the same as with 16 and the progress bar moves about every 4 seconds.
- The search is hybrid: semantic (cosine) + lexical (BM25 over an inverted index kept in PostgreSQL) + Reciprocal Rank Fusion, with no rule tied to a language or a subject. A chunk is returned if its cosine is at least `RAG_MIN_SIMILARITY` (0.50) or its lexical coverage is at least `RAG_MIN_LEXICAL_COVERAGE` (0.60). Both are starting values to tune with real documents.
- Documents added before revision `d7a3c9e5b214` have no terms and were cut with the old rule. They must be deleted and added again.
- Measured on a 685-passage legal PDF: passages ending in a complete sentence went from 90% to 99%, and the query "artigo 2" went from position 30 (semantic only) to 1 and 2. A long question made of filler words about the same article is still not answered, and the agent is expected to rewrite such a question into a short query.
- `RAG_MIN_SIMILARITY=0.50` and `RAG_MIN_LEXICAL_COVERAGE=0.60` are the baseline values. They come from one legal document and are replaced by the threshold sweep of task 14.1.
- UI labels are in Portuguese, code and comments in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3", "2.1", "5.1"] },
    { "id": 1, "tasks": ["2.2", "2.3", "5.2"] },
    { "id": 2, "tasks": ["3.1", "5.3", "5.4"] },
    { "id": 3, "tasks": ["4.1"] },
    { "id": 4, "tasks": ["6.1"] },
    { "id": 5, "tasks": ["7.1"] },
    { "id": 6, "tasks": ["7.2", "7.3"] },
    { "id": 7, "tasks": ["7.4"] },
    { "id": 8, "tasks": ["8.1", "8.2", "8.3"] },
    { "id": 9, "tasks": ["8.4"] },
    { "id": 10, "tasks": ["8.5"] },
    { "id": 11, "tasks": ["9.1", "10.1", "11.1", "13.1"] },
    { "id": 12, "tasks": ["9.2", "10.2", "11.2", "13.2"] },
    { "id": 13, "tasks": ["9.3", "11.3", "12.1"] },
    { "id": 14, "tasks": ["11.4", "12.2"] },
    { "id": 15, "tasks": ["11.5", "11.6", "12.3", "13.3", "13.4"] },
    { "id": 16, "tasks": ["14.1", "14.2"] },
    { "id": 17, "tasks": ["15.1"] },
    { "id": 18, "tasks": ["15.2"] },
    { "id": 19, "tasks": ["16.1"] }
  ]
}
```
