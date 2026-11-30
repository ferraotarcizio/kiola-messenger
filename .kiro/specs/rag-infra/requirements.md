# Requirements Document

## Introduction

Institutions add PDF documents to a group. Kiola splits each document into passages, turns every passage into an embedding and stores it per institution and group. A search then returns the passages of one group that best match a citizen's question. This feature stops at retrieval: writing the SMS reply with an LLM and escalating to an operator belong to the inbound-SMS feature.

The retrieval engine must be **document-agnostic, domain-agnostic and multilingual**. It must work for medical, legal, financial, scientific, technical and administrative documents in any language, without a word list, a keyword, a page number or a rule tied to one document. Where a number cannot be avoided (a weight, a threshold, a ratio) it is a setting, and its value is chosen from measurements on a mixed benchmark, never from one document.

## Glossary

- **Document**: one PDF added to one group of one institution.
- **Block**: a unit of extracted structure: a heading, a paragraph, a list item, a table or a repeated page element, with its page and its position.
- **Section path**: the chain of headings above a block, for example `3 > 3.1 Definition`.
- **Chunk**: a passage of at most 800 characters cut from the blocks of a document, with its section path, pages and role.
- **Role**: what a chunk is in the document: `main`, `toc` (table of contents or index) or `references`. A role only tags. It never removes or demotes text.
- **Embedding**: a 1024-dimension vector produced by `Qwen/Qwen3-Embedding-0.6B`.
- **Similarity**: `1 - cosine distance`. Higher is better.
- **Ingestion**: extract blocks, cut chunks, embed them, extract their lexical terms and store everything.
- **Term**: a word, a compound identifier (words joined by `.`, `-`, `/` or `_` that contain a digit, for example `3.2.1` or `ISO-9001`) or a pair of neighbouring words, normalised (see Requirement 9).
- **BM25**: a ranking formula that scores a chunk by the terms it shares with the question. A term found in few chunks of the group weighs more than a term found in most of them.
- **RRF** (Reciprocal Rank Fusion): a way to merge several rankings into one using only the position of each chunk in each list.
- **Weighted RRF**: RRF where each list has a weight. With equal weights it is the same as RRF.
- **Lexical coverage**: the share of the question's total term weight that a chunk contains (0 to 1).
- **Reranker**: a cross-encoder that reads the question and one passage together and returns a relevance score. It is optional.
- **Baseline pipeline**: the retrieval as it was before this revision (all word pairs queried, equal-weight RRF, plain text extraction, no roles, no reranker). It is frozen as test code and used only for comparison.
- **Proposed pipeline**: the retrieval defined by this document.
- **Anchor**: a verbatim text span of a source document that a correct answer must contain. Relevance is judged by anchors, never by chunk ids, because two pipelines cut chunks differently.
- **Answerable query**: a benchmark question whose answer is in the group's documents. An **unanswerable** (out-of-context) query has no answer there.

## Requirements

### Requirement 1: Add a document

**User Story:** As an admin or operator, I want to add a PDF to a group, so that answers for that group come from approved sources.

#### Acceptance Criteria

1. THE endpoint `POST /rag-infra/upload-documents` SHALL accept the multipart fields `group_id` and `file`. The `institution_id` SHALL come from the caller's JWT and never from the request.
2. WHEN the file is not a PDF (extension `.pdf` and first bytes `%PDF-`) THEN the system SHALL reject it with `Only PDF files are allowed!`. WHEN it is larger than 3 MB or empty THEN the system SHALL reject it with `The file exceeds the 3 MB limit!` or `The file is empty!`.
3. WHEN the group does not belong to the institution THEN the system SHALL answer `Group not found!`. WHEN the group is inactive THEN it SHALL answer `You cannot upload documents to an inactive group!`.
   WHEN the group already has 3 documents that are not `failed` THEN the system SHALL answer `A group cannot have more than 3 documents!`. A repeated file is still answered as a duplicate.
4. WHEN a document with the same SHA-256 already exists in the group THEN the system SHALL answer `The document already exists!`.
5. THE system SHALL store the original PDF in the MinIO bucket `kiola-messenger` under `documents/{institution_id}/{group_id}/{document_id}.pdf`, create the document as `pending`, queue its ingestion and answer at once with the document data.
6. WHEN storing or queueing fails THEN the system SHALL remove what it created and answer with `success: false`.
7. EVERY response SHALL use the Kiola envelope with `local: "upload_documents"`.

### Requirement 2: Background ingestion

**User Story:** As an institution, I want documents processed in the background, so that I do not wait on the page and the server memory stays under control.

#### Acceptance Criteria

1. THE ingestion SHALL run on its own queue `rag`, consumed by a dedicated worker `worker-rag`, so SMS and email tasks never wait behind it. That worker SHALL process one document at a time (`--concurrency=1`). Each task SHALL run in a child process that exits afterwards (`--max-tasks-per-child=1`), so the operating system takes back all memory before the next document starts.
2. THE task SHALL set the document to `processing`, extract the structured blocks of the PDF (Requirement 13) and, WHEN no text is found, set it to `failed` with `The PDF has no extractable text.` and not retry.
3. THE task SHALL cut the blocks into chunks of at most 800 characters and save `chunk_count`, following Requirement 13. No rule SHALL depend on a language, a type of document or a subject.
4. THE task SHALL embed the chunks in batches of 4. After each batch it SHALL insert the chunks, update `processed_chunks` and commit, so progress is visible.
5. WHEN every chunk is stored THEN the document SHALL become `ready`.
6. WHEN an error may be temporary THEN the task SHALL try at most twice. After the second failure the document SHALL become `failed` with a short English message and no stack trace.
7. A second attempt SHALL start clean: it removes the chunks of the first attempt and sets `processed_chunks` to 0.
8. A periodic task SHALL set to `failed` (`Processing was interrupted.`) every `processing` document with no progress update for 10 minutes.
9. WHEN the document no longer exists at the start of the task THEN the task SHALL end quietly.
10. WHEN a PDF yields more than 2000 chunks THEN the document SHALL become `failed` with `The PDF has too much text.` and not be retried.
11. THE task SHALL store with every chunk its token count and its terms (Requirement 9), with the number of times each appears.
12. THE task SHALL store with every chunk its section path, first and last page and role, and with the document its metadata (Requirements 13 and 14).

### Requirement 3: Embedding model

**User Story:** As the project owner, I want one free, multilingual model that runs on a CPU, so that no GPU or paid API is needed.

#### Acceptance Criteria

1. THE system SHALL use one embedding model only, named in `EMBEDDING_MODEL` (`Qwen/Qwen3-Embedding-0.6B`), with 1024 dimensions, running on the CPU in float32. No Hugging Face token SHALL be required.
2. THE model files SHALL be cached in a Docker volume and downloaded once.
3. Questions SHALL be embedded with the model's query instruction and passages without it. Vectors SHALL be normalised.
4. THE model SHALL be loaded on first use in each process. The worker child frees it on exit. The API process SHALL free it after 10 minutes without a question (`EMBEDDING_IDLE_SECONDS=600`) and load it again on the next one.
5. THE system SHALL record the model name on each document.

### Requirement 4: Search the group's passages

**User Story:** As the platform, I want the best passages for a question inside one group, so that answers never mix sources and exact terms are found as well as similar meanings.

#### Acceptance Criteria

1. THE function `search_response(db, institution_id, group_id, question, embedded_question, max_responses=5)` SHALL keep this signature and SHALL return only chunks of `ready` documents with that `institution_id` and `group_id`.
2. `max_responses` SHALL be 1 to 10, default 5.
3. THE search SHALL run these stages in order: `semantic_search`, `lexical_search`, `fuse_rankings` (weighted RRF, Requirement 10), the optional reranker (Requirement 12) and the admission rule (Requirement 11). Each ranking SHALL contribute `RAG_CANDIDATES_PER_LIST` candidates (default 20).
4. THE lexical search SHALL follow Requirement 9. No stop-word list, stemming or rule tied to a language or a subject SHALL be used.
5. WHEN the group has no documents, or no candidate is admitted, THEN the result SHALL be an empty list with `success: true`.
6. THE endpoint `POST /rag-infra/responses` SHALL accept `{ group_id, question, max_responses }` in the body. The question SHALL be trimmed and 1 to 1000 characters. The router SHALL call `embed_question(question)` and pass the question and the vector to `search_response`.
7. THE institution SHALL come from the JWT. WHEN the group is not in it THEN the answer SHALL be `Group not found!`. THE `local` SHALL be `responses`.
8. EACH result SHALL keep the fields `chunk_id`, `document_id`, `filename`, `content`, `similarity` (cosine), `lexical_coverage` (null when the chunk was not a lexical hit) and `score`. THE system MAY add the fields `section`, `page_start`, `page_end`, `role` and `rerank_score` (null when no reranker ran). New fields SHALL only be added, never renamed or removed.
9. THE results SHALL be ordered best first by the final ranking. `score` SHALL be the fusion score. WHEN a reranker is active the order follows Requirement 12 and `score` is not required to be non-increasing.
10. THE search SHALL run in at most three SQL statements and SHALL NOT depend on the agent or on any LLM. `search_response` SHALL be callable from the inbound-SMS flow, which has no JWT.

### Requirement 5: List, read and delete documents

**User Story:** As an institution, I want to see and remove documents, so that outdated sources stop being used.

#### Acceptance Criteria

1. THE endpoint `GET /rag-infra/documents` SHALL be paginated with `core/pagination.py` and accept the optional filters `group_id` and `status`. Each item SHALL include the group name, fetched in the same query.
2. THE endpoint `GET /rag-infra/documents/{document_id}` SHALL return the status, `chunk_count`, `processed_chunks` and `error`.
3. THE endpoint `DELETE /rag-infra/documents/{document_id}` SHALL remove the MinIO object, the chunks and the row. WHILE the document is `processing` it SHALL answer `The document is being processed!`.
4. EVERY endpoint SHALL be limited to the caller's institution. Another institution's id SHALL answer `Document not found!`.

### Requirement 6: Add-document page

**User Story:** As an admin or operator, I want a simple page to add a document and see its progress, so that I know when it is usable.

#### Acceptance Criteria

1. THE menu item `Documentos → Adicionar` SHALL open `/dashboard/documents/add`, which shows `UploadDocuments` with the title `Adicionar documentos ao grupo`.
2. THE group dropdown SHALL be required and list every active group, loading all pages.
3. THE button `Selecionar documento` SHALL appear only after a group is chosen. It SHALL open the file explorer limited to PDF. THE page SHALL reject other types and files over 3 MB before sending.
4. THE button `Enviar` SHALL be disabled until a group and a valid file are chosen.
5. THE page SHALL show a `LoadingBar`: first the real upload percentage, then the real processing percentage (`processed_chunks / chunk_count`). It SHALL end green with a tick on `ready` and red with a cross and the message on `failed`.
6. WHILE a document is uploading or processing THEN the dropdown, `Selecionar documento` and `Enviar` SHALL be disabled.
7. WHEN the page opens and the institution has a `pending` or `processing` document THEN it SHALL show that document's bar and keep the controls disabled.
8. LEAVING the page SHALL NOT cancel the ingestion.

### Requirement 7: Document list page

**User Story:** As an institution, I want a list of documents with their state, so that I can manage them.

#### Acceptance Criteria

1. THE menu item `Documentos → Listar` SHALL open `/dashboard/documents/list`, which shows `ListDocuments` with filename, group, size, state and date.
2. THE list SHALL use `ListItems` pagination.
3. A `pending` or `processing` row SHALL show the `LoadingBar`, and the page SHALL poll while any row is in progress.
4. DELETE SHALL ask for confirmation with the shared `Confirmation` component and show the backend message.

### Requirement 8: Infrastructure and settings

**User Story:** As a developer, I want the schema, containers and settings ready, so that the feature runs from a clean checkout and every tunable value is visible.

#### Acceptance Criteria

1. ALEMBIC migrations SHALL create the `vector` extension, the tables `documents`, `document_chunks` and `document_chunk_terms`, their indexes, and the new columns of Requirements 2.12, 13 and 14.
2. THE compose file SHALL add the volume `hf_cache` to the API and to `worker-rag`, and start `worker-rag` with `-Q rag --concurrency=1 --max-tasks-per-child=1`.
3. THE API SHALL create the bucket at start-up when it is missing. `.env.example` SHALL list `MINIO_BUCKET=kiola-messenger`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_IDLE_SECONDS` and every `RAG_*` setting of the design, each with a one-line comment.
4. THE image SHALL install the CPU build of PyTorch.
5. EVERY weight, threshold, ratio and depth used by retrieval or extraction SHALL be a setting read at run time. No such value SHALL be a literal in the logic. A literal is allowed only for a Unicode property or a protocol constant.
6. THE documents added before this revision SHALL be deleted and added again. No migration of old chunks or terms SHALL be kept.

### Requirement 9: Language-neutral lexical terms

**User Story:** As the platform, I want the keyword half of the search to find exact terms (names, acronyms, numbers, identifiers, references) in any language without being fooled by grammar words.

#### Acceptance Criteria

1. THE system SHALL normalise text with Unicode NFKC and case folding. It SHALL remove combining marks only for scripts where they are optional (Latin, Greek, Arabic, Hebrew), decided from the Unicode character name. For other scripts the marks SHALL be kept. Cyrillic is not in the list: "й" and "ё" are letters of their own, and removing the mark would join different words.
2. THE system SHALL split text into words (runs of word characters) and SHALL also keep every **compound identifier**: a run of word characters joined by `.`, `-`, `/` or `_` that contains at least one digit. A compound SHALL be indexed together with its parts, so `ISO-9001` matches `ISO-9001`, `iso` and `9001`, and `3.2.1` matches `3.2.1`.
3. THE index SHALL keep every word, every compound and every pair of neighbouring words of a chunk, with counts. Which terms are used SHALL be decided when the question is processed, from the statistics of the group.
4. THE question SHALL always query its words and compounds. A pair of words SHALL be queried only WHEN it contains a token with a digit, OR both of its words are found in at most `RAG_PAIR_MAX_DF_RATIO` of the chunks of the group. The statistics SHALL come from the `ready` chunks of the same group, in the same statement.
5. NO stop-word list, language detection, stemming or fixed vocabulary SHALL be used for this decision.
6. THE lexical coverage SHALL be computed over the eligible terms. A word or compound of the question that no chunk of the group holds SHALL count in the divisor with the weight of a term found in a single chunk. A pair that does not exist in the group SHALL NOT count. The divisor SHALL never be smaller than the weight of a term found in a single chunk of the group, so a question made only of common words cannot reach a high coverage.
7. A question that has no eligible term SHALL give an empty lexical list and no error.
8. WHEN the same renaming is applied to every word of a set of chunks and of a question, keeping the length, the case pattern, the digits and the punctuation, THEN `lexical_search` SHALL return the same ranking. This proves that no word is hard-coded.

### Requirement 10: Original question and weighted fusion

**User Story:** As the platform, I want the meaning of the question kept intact and the two rankings merged without the weaker one hiding the stronger one.

#### Acceptance Criteria

1. THE embedding of the question SHALL be computed from the original text of the question, trimmed, with the model's instruction only. No lower-casing, stop-word removal, term pruning or translation SHALL touch it. Only the lexical query SHALL be derived from the question.
2. THE function `fuse_rankings` SHALL compute `score = sum(weight_l / (k + rank_l))` over the lists in which the chunk appears. `k` SHALL be `RAG_FUSION_K`. The weights SHALL be `RAG_FUSION_WEIGHT_SEMANTIC` and `RAG_FUSION_WEIGHT_LEXICAL`, both greater than or equal to 0.
3. WITH `k = 60` and both weights 1.0 the result SHALL be identical to the baseline RRF.
4. A chunk with no lexical hit SHALL receive its semantic contribution unchanged. The lexical list SHALL only add to a score, never subtract.
5. WHEN the lexical list is empty (no eligible term, another language, no match) THEN the final order SHALL equal the semantic order.
6. THE admission of a chunk (Requirement 11) SHALL NOT depend on the chunk being in the lexical list.
7. EQUAL scores SHALL be ordered by chunk id, so the result is repeatable.

### Requirement 11: Admission and thresholds

**User Story:** As the platform, I want to return nothing when the group has no answer, and to return every useful passage when it has, with limits that I can tune and prove.

#### Acceptance Criteria

1. THE admission rule SHALL use these settings: `RAG_MIN_SIMILARITY`, `RAG_MIN_LEXICAL_COVERAGE`, `RAG_RELATIVE_MARGIN` and, with a reranker, `RAG_RERANKER_MIN_SCORE`. An unset setting SHALL disable its condition: a disabled cosine or coverage condition cannot admit a candidate, and WHEN both are unset there is no gate and every candidate is admitted.
2. WITHOUT a reranker a candidate SHALL be returned WHEN its cosine is at least `RAG_MIN_SIMILARITY` OR its lexical coverage is at least `RAG_MIN_LEXICAL_COVERAGE`.
3. `RAG_RELATIVE_MARGIN`, when set, SHALL drop the candidates whose cosine is more than that margin below the best admitted candidate. It decides how many of the best results to return. It SHALL NOT decide whether the group has an answer.
4. NO default value SHALL be chosen from one document. Each default SHALL be written in the design together with the benchmark report that produced it (Requirement 16), the embedding model name, and the false positive and false negative rates it gives on the held-out queries.
5. THE benchmark SHALL publish, for each threshold setting, the curve of false positive rate and false negative rate against the value, per domain and per language pair, so that the operating point is a visible trade-off.
6. A change of embedding model SHALL require running the sweep again before the new defaults are accepted.

### Requirement 12: Optional multilingual reranker

**User Story:** As the platform, I want to evaluate a free, local reranker that improves the order and the decision to answer, and to enable it only if it is worth its cost.

#### Acceptance Criteria

1. THE reranker SHALL be disabled WHEN `RAG_RERANKER_MODEL` is empty. In that case no reranker model SHALL be imported or loaded.
2. THE candidates SHALL be multilingual, free to use commercially, runnable on a CPU with no external API and no token. THE evaluation SHALL cover at least `BAAI/bge-reranker-v2-m3`, `Qwen/Qwen3-Reranker-0.6B` and `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Models with a non-commercial licence SHALL NOT be used.
3. THE evaluation SHALL measure for each candidate: the metrics of Requirement 16, the latency per search for `RAG_RERANK_TOP_N` candidates on the CPU, the resident memory, the download size and the licence.
4. WHEN enabled, the reranker SHALL score the first `RAG_RERANK_TOP_N` candidates after fusion. `RAG_RERANK_MODE` SHALL be `replace` (the final order is the reranker order) or `fuse` (the reranker order is a third list in the weighted RRF). The evaluation SHALL compare both.
5. WHEN a reranker score is below `RAG_RERANKER_MIN_SCORE`, if set, THE candidate SHALL NOT be returned. Scores SHALL be normalised to 0..1 and documented.
6. THE reranker SHALL live in `integrations/reranker/client.py`, with the same load, idle release and lock rules as the embedding client. WHEN it cannot load or fails THEN the search SHALL log the error and continue with the fusion order. A search SHALL never fail because of the reranker.
7. THE reranker SHALL run inside `search_response`, so the HTTP endpoint and the inbound-SMS flow behave the same.
8. THE reranker SHALL be enabled by default only if it passes the gates of Requirement 17.
9. THE target VM is the smallest that runs the system, so memory is the binding limit and time is not (a search may take up to 60 seconds). THE model that ships SHALL be the smallest one that passes the gates. Larger candidates SHALL be measured on the development machine for information and SHALL ship only if they fit the memory budget of Requirement 17.10.
10. THE setting `RAG_MODEL_RESIDENCY` SHALL be `shared` (models stay loaded until idle) or `single` (one model in memory at a time: the embedder is released before the reranker loads, and the reranker before the next question). `single` trades load time for memory. THE evaluation SHALL measure it against the 60 second budget.

### Requirement 13: Generic structure-aware extraction and chunking

**User Story:** As an institution, I want the passages to keep the structure of my document, so that a table row, a list item or a rule is read together with the title and the section it belongs to.

#### Acceptance Criteria

1. THE extraction SHALL return blocks (heading, paragraph, list item, table, repeated page element) with the page, the position and, when the PDF gives it, the font size and weight. It SHALL sit behind one interface, so that another extractor can be compared.
2. A block SHALL be a **heading** WHEN its font is larger or heavier than the body text of the same document by more than `RAG_HEADING_FONT_RATIO`, OR it matches a generic numbering pattern (digits, letters or roman numerals with separators) and is a short line that does not end a sentence. The body size SHALL be the median of the document. No word such as "chapter" or "article" SHALL be used.
3. WHEN the PDF has no font information THEN the system SHALL fall back to the line-length rule of the current paragraph detection.
4. THE system SHALL build the section path of every block from the headings above it.
5. A **list** SHALL stay together with the line that introduces it, and an item SHALL NOT be separated from its marker. A **table** SHALL be written as rows of cells separated by ` | `, the first row being the header. WHEN a table is cut into several chunks THEN its header row SHALL be repeated in each of them.
6. THE chunks SHALL still have at most 800 characters, end at the highest boundary that fits, keep the overlap rule inside a paragraph and carry no NUL byte. A heading SHALL stay with the text after it.
7. THE chunk text used for the embedding and for the lexical terms SHALL be the stored `content` and nothing else. A section path put before the text was measured (Requirement 16) and gave no significant gain, so it is not part of the product.
8. THE chunk SHALL store `section_path`, `page_start`, `page_end` and `role`. THE document SHALL store a `metadata` object (page count and the repeated page elements of Requirement 14).
9. A scanned PDF with no text layer SHALL fail with `The PDF has no extractable text.` Optical character recognition is out of scope.
10. THE evaluation SHALL compare at least two extractors: a light layout extractor under a permissive licence, and the current `pypdf` text extraction as baseline. A heavy layout-model extractor (Docling) SHALL be evaluated only WHEN the structure fixtures show that the light extractor cannot reach the accuracy the owner approves. It SHALL NOT be a default. The decision SHALL be recorded in the design with accuracy, time per page, memory and image size.
11. NO rule SHALL refer to a language, a domain, a document, a page number or a fixed phrase.

### Requirement 14: Structural roles without loss of information

**User Story:** As the platform, I want to tell the main content from tables of contents, repeated headers and footers, and bibliographies, so that they stop crowding the results, without ever deleting something that could answer a question.

#### Acceptance Criteria

1. A **repeated page element** is a line, with digits replaced by a placeholder, that appears in the top or bottom band of at least `RAG_REPEAT_PAGE_RATIO` of the pages (and at least two pages) at about the same position. Such lines SHALL be kept in `documents.metadata`, once, and SHALL NOT be part of the chunk text.
2. A **table of contents** is a run of at least `RAG_TOC_MIN_LINES` consecutive lines that end in a number, with or without leader dots. Chunks made of it SHALL get the role `toc`.
3. A **reference list** is a run of blocks whose share of citation patterns (a year in brackets, a DOI or URL, a bracketed number) is at least `RAG_REFERENCES_DENSITY`. Chunks made of it SHALL get the role `references`.
4. EVERY other chunk SHALL have the role `main`.
5. A role SHALL NOT change the score of a chunk or make it inadmissible. A weight per role was measured on the benchmark and lowered MRR, so it is not part of the product (Requirement 17.11).
6. A role detector MAY be wrong. Its error SHALL cost at most a wrong label, never a deletion. EXCEPT the repeated page elements of criterion 1, no text of the document SHALL be absent from the chunks.
7. THE benchmark SHALL contain questions whose answer is only in a table of contents or in a reference list, to prove that roles do not hide them.
8. THE factors, the ratios and `RAG_TOC_MIN_LINES` SHALL be chosen from the benchmark and the structure fixtures, and recorded in the design.

### Requirement 15: Cross-lingual retrieval

**User Story:** As a citizen, I want to ask in my language and get the answer from a document written in another one.

#### Acceptance Criteria

1. THE semantic search SHALL be the language-independent path: it SHALL work with a question and a document in different languages, with no translation and no language detection.
2. THE lexical search SHALL NOT penalise that case (Requirement 10.4 and 10.5). Identifiers, numbers, acronyms and names that are the same in both languages MAY still help through the lexical list.
3. PORTUGUESE and English are the priority languages. THE benchmark SHALL include parallel Portuguese and English versions of the same documents, and questions in both directions (Portuguese to English, English to Portuguese) and in the same language. A third language (Spanish or French) SHALL be included as a generalisation check. Other scripts are optional smoke tests. It SHALL report Recall@K and the false negative rate per language pair, next to the same-language result.
4. THE admission thresholds SHALL be validated per language pair. WHEN one absolute cosine threshold cannot serve both the same-language and the cross-lingual case THEN the design SHALL record the trade-off and the evaluation of the reranker as the calibrated alternative (Requirement 12.5).
5. THE languages and scripts that the embedding model or the tokeniser cannot serve (for example languages without spaces, or languages the model was not trained on) SHALL be listed as known limits, measured and not hidden.

### Requirement 16: Evaluation harness and metrics

**User Story:** As the project owner, I want to compare the baseline and the proposed pipelines on the same data with the same metrics, so that every change is justified by numbers.

#### Acceptance Criteria

1. THE harness SHALL live in `backend/tests/rag_eval/` and SHALL NOT run in the default test run. It SHALL be started explicitly.
2. THE benchmark SHALL have at least eight documents in at least six domains (medical, legal, financial, scientific, technical, administrative). Portuguese and English SHALL be the main languages, with parallel Portuguese and English versions of at least two documents. At least one more language SHALL be present as a generalisation check. A non-Latin script sample is optional. It SHALL include documents with tables, lists, headings, a table of contents, repeated headers and footers, a reference list and a two-column page.
3. EVERY document SHALL have a `SOURCES.md` entry with its origin and licence. Only documents that may be stored in the repository SHALL be committed. Other documents MAY be added privately through a path in an environment variable. A private document SHALL appear in the reports and SHALL NOT be used to choose any setting.
4. THE queries SHALL be stored as data with: id, language, category, text, `answerable`, the anchors and the split (`dev` or `test`). Categories SHALL be: factual, conceptual, procedural, misspelled, acronym or identifier, cross-lingual, out-of-context, multi-chunk, structural (table or list) and navigation (table of contents or reference list). Out-of-context SHALL have two files: unrelated questions, and **hard** questions from the same domain as the group whose topic is absent from its documents. There SHALL be at least 12 queries per file.
5. THE settings of Requirements 10 and 11 SHALL be tuned on `dev` only. The reported results SHALL come from `test`.
6. THE metrics SHALL be, for K in 1, 3, 5 and 10:
   - **Recall@K**: the share of the query's anchors that appear in the union of the first K chunks.
   - **Precision@K**: the share of the first `min(K, returned)` chunks that contain at least one anchor. A query with no chunk returned is left out of precision and counted in the false negative rate.
   - **MRR**: the mean of 1 / rank of the first chunk that contains an anchor (0 when there is none).
   - **nDCG@K**: the gain of a chunk is the number of anchors it covers that no better-ranked chunk covered. The ideal list is built greedily from the chunks of the pipeline's own corpus, so a pipeline that puts two anchors in one chunk is not punished.
   - **False positive rate**: the share of unanswerable queries that return at least one chunk.
   - **False negative rate (abstention)**: the share of answerable queries that return no chunk.
   - **Miss rate@K**: the share of answerable queries that return chunks but none with an anchor in the first K.
   - **Latency**: p50 and p95, in total and per stage (question embedding, semantic, lexical, fusion, rerank), on the CPU, cold and warm, with the machine described.
7. A chunk SHALL be judged by its normalised content (case folded, no accents, white space collapsed), so relevance does not depend on chunk boundaries.
8. THE report SHALL show baseline and proposed side by side, per category, per language, per language pair and per domain, with a 95% paired bootstrap interval. It SHALL include an ablation table that adds one change at a time (terms, weights, roles, structure, context prefix, reranker).
9. THE embeddings of the benchmark SHALL be cached on disk by model name and text hash, so a repeated run does not embed again.
10. THE metric functions SHALL have unit tests with expected values computed by hand.

### Requirement 17: Automated tests and acceptance gates

**User Story:** As the project owner, I want fast tests that protect the guarantees, and clear gates that say when the new engine is better than the old one.

#### Acceptance Criteria

1. THE default test run SHALL cover, with a fake embedder and a fake reranker: isolation by institution and by group in the semantic and in the lexical search, `ready` only, rejected uploads, duplicates, inactive groups, the empty search, the failed state of a PDF without text, the chunk rules, the BM25 weights, the weighted fusion, the admission rule, the roles, the reranker fallback and the API contract (old fields unchanged, new fields only added).
2. THE default test run SHALL include property tests for the invariants of Requirements 9.8, 10.3, 10.4, 10.5, 13.6 and 14.6.
3. THE benchmark SHALL be built from documents of different domains and languages and SHALL contain the query categories of Requirement 16.4.
4. **Gate 1, guarantees.** Isolation, `ready` only, the endpoint contract and the existing tests SHALL pass at 100%.
5. **Gate 2, no hard-coding.** The renaming property (9.8) SHALL pass, and no `RAG_*` value SHALL be a literal in the logic (8.5).
6. **Gate 3, no regression.** On `test`, the proposed pipeline SHALL NOT be worse than the baseline in Recall@5, MRR, nDCG@5, false positive rate or false negative rate, overall or in any category, beyond the 95% interval.
7. **Gate 4, improvement.** On `test`, the proposed pipeline SHALL improve MRR and nDCG@5 overall, with an interval that excludes zero. The absolute targets were approved by the project owner after the baseline report (task 8.5): **MRR at least 0.85**, **nDCG@5 at least 0.87**, **Recall@5 of the misspelled category at least 0.85**, and no category worse than the baseline beyond the 95% interval.
8. **Gate 5, abstention.** The false positive rate over all out-of-context queries (unrelated and hard) SHALL be **at most 0.30**, with a false negative rate **of at most 0.05**, at the chosen operating point. The baseline is 0.917 and 0.019.
9. **Gate 6, cross-lingual.** The cross-lingual Recall@5 SHALL be at least the baseline's, and the gap to the same-language Recall@5 SHALL be reported.
10. **Gate 7, latency and cost.** Without a reranker, the p95 search latency SHALL NOT grow by more than 20% over the baseline. The reranker SHALL be enabled by default only if it passes Gates 3 to 6 with a gain that excludes zero AND it fits the budgets below. Ingestion time per page SHALL NOT be more than twice the baseline's.
    - **Time:** the total latency of a search, including the load of any model, SHALL be at most 60 seconds at p95 on the CPU of the target VM.
    - **Memory:** the peak resident memory of the API process with a reranker SHALL NOT exceed the baseline peak (the embedder alone) by more than 0.6 GB, or SHALL equal it in `single` residency mode. This value follows the owner's instruction to use the minimum possible memory and may be changed by the owner.
11. **Stopping rule.** WHEN two consecutive tuning rounds of one stage do not improve the main metric by more than the half-width of its interval THEN that stage SHALL stop. The remaining failing queries SHALL be listed by cause in the design as limits of the infrastructure. No rule tied to a document SHALL be added to chase them.
