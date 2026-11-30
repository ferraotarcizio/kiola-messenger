# Design Document

## Overview

A new business module `modules/ai_infra` stores the LLM models and runs the answering pipeline. A thin integration `integrations/llm` wraps the `openai` SDK and holds the prompt and the tool schemas. The inbound webhook queues a Celery task on a new `ai` queue. The task runs the pipeline and the messaging module stores the result.

```text
SMS in ─▶ webhook ─▶ record_inbound_message ─▶ commit ─▶ send_task(answer_inbound_message_task, queue ai)
                                                                 │
   worker-ai: eligibility checks ─▶ run_query ─▶ messaging.apply_ai_outcome ─▶ send_pending_sms_task
                                       │
        get_history ─▶ process_history ─▶ get_ai_provider ─▶ process_llm_responses
                                                                 │  tool loop (max 5 rounds)
                                  search_official_responses ─▶ embed_question + rag_infra.search_response
                                  respond_to_user  ─▶ outcome replied
                                  scale_to_specialist ─▶ outcome escalated

POST /ai-infra/query ─▶ run_query ─▶ transcript (no writes, no SMS)
```

`run_query` is pure: it reads and returns. Only the task writes, through `messaging.service.apply_ai_outcome`. The route and the task therefore share the exact pipeline.

## Scope and authorisation

`ai_models.institution_id` is `NULL` for the platform scope. No `scope` column exists, because it would repeat `institution_id` and could contradict it.

| Caller        | JWT `institution_id` | Scope used in every query            |
| ------------- | -------------------- | ------------------------------------ |
| `admin`       | the institution      | `institution_id = :id`               |
| `admin_major` | none                 | `institution_id IS NULL`             |
| other roles   | n/a                  | 401 `permission`                     |

The router depends on `get_caller_identity` (it accepts `admin_major`) and checks `role in {admin, admin_major}`. The service takes `scope: uuid.UUID | None` and builds one predicate (`_scope_clause`). List, update, select and delete use that predicate, so an id of another scope behaves as unknown (no IDOR). The `query` route is the only exception: it uses `Security.permission("admin")` and `get_member_identity`.

Runtime resolution (`get_ai_provider`) is one query: the preferred rows with `institution_id = :id OR institution_id IS NULL`, ordered so that the institution row comes first (`ORDER BY institution_id IS NULL`), `LIMIT 1`.

## Data model

`ai_models` (`app/modules/ai_infra/models.py`, class `AIModel`):

| Column               | Type                                | Notes                                           |
| -------------------- | ----------------------------------- | ----------------------------------------------- |
| `id`                 | UUID PK                             |                                                 |
| `institution_id`     | UUID FK `institutions.id`, NULL     | NULL = platform scope                           |
| `display_name`       | String(100)                         |                                                 |
| `model_name`         | String(100)                         | sent to the API                                 |
| `api_key`            | Text                                | Fernet token (`core/crypto.py`)                 |
| `base_url`           | String(500), NULL                   | NULL = OpenAI default                           |
| `is_preferred`       | Boolean, default false              |                                                 |
| `created_by`         | UUID FK `users.id`                  |                                                 |
| `created_at`, `updated_at` | `TimestampMixin`              |                                                 |

Indexes:

- `uq_ai_models_scope_lower_name`: unique on `(coalesce(institution_id, nil-uuid), lower(display_name))`.
- `uq_ai_models_scope_preferred`: unique on `coalesce(institution_id, nil-uuid)` `WHERE is_preferred`.
- `ix_ai_models_scope_created` on `(institution_id, created_at, id)` for the list.

`coalesce` is used instead of `NULLS NOT DISTINCT` so that it works in every SQLAlchemy 2.x release.

`conversations.escalation_note` (Text, NULL). One Alembic migration (down revision `a1b9c3d7e5f2`) adds the table and the column.

`MessageDirection`, `SenderType.AI` and `ConversationStatus` already exist and are reused. `UNSOLVED` is the "not resolved" flag. No new status is needed.

## Model services (`ai_infra/service.py`)

- `list_models(db, scope, params)`: one query, `ORDER BY created_at, id`, secrets masked, nothing decrypted.
- `create_model(db, scope, user_id, payload)`: validate, encrypt, then inside `_write`: take the scope lock, count (limit 20), check the name, insert, set `is_preferred` when the scope has none.
- `update_model(db, scope, model_id, payload)`: row `FOR UPDATE`, apply the fields in `model_fields_set`, keep the key when blank or masked.
- `select_model(db, scope, model_id)`: scope lock, then `UPDATE ai_models SET is_preferred = (id = :id) WHERE scope`. The model must exist in the scope first.
- `delete_model(db, scope, model_id)`: scope lock, `DELETE ... WHERE id AND scope`; 0 rows means not found.
- `get_ai_provider(db, institution_id) -> ResolvedModel(model_name, api_key, base_url)`.
- Errors: `AIModelNotFoundError`, `DuplicateAIModelNameError`, `AIModelLimitError`, `InvalidAIModelInputError`, `EncryptionNotConfiguredError`, `NoAIModelError`, `AIModelUnavailableError`, all under `AIInfraError` with a `message` returned in the envelope.

**Scope lock.** Create, select and delete take `pg_advisory_xact_lock(hashtextextended('ai_models:' || coalesce(:institution_id, 'platform'), 0))`. The platform scope has no row to lock, and one mechanism for both scopes keeps the code short. The partial unique indexes remain the last line of defence.

**Base URL validation** (`integrations/llm/urls.py`): scheme `https`, no credentials in the URL, a host that resolves only to public addresses (`ipaddress`: not private, loopback, link-local, reserved, multicast, unspecified). It runs on save and again before each call. DNS rebinding between the check and the call is a residual risk, so redirects are also disabled.

## LLM integration (`integrations/llm/`)

- `client.py`: `chat(model_name, api_key, base_url, messages, tools) -> ChatResult(content, tool_calls)`. It builds `OpenAI(api_key, base_url, timeout, max_retries=1, http_client=httpx.Client(follow_redirects=False))` per call and closes it afterwards. Chat Completions is used because compatible providers implement it. `openai` is added to `requirements.txt`.
- `instructions.py`: `SYSTEM_INSTRUCTIONS` (the rules of the product owner, in UK English, with a rule to reply in the user's language and no answers from general knowledge) and `build_system_prompt(group_title, initial_message)`: replaces `{Group Title}` and appends the initial message as a labelled block.
- `tools_schemas.py`: `SEARCH_TOOL`, `RESPOND_TOOL`, `ESCALATE_TOOL`, `TOOLS`, and the constants `MAX_SMS_CHARACTERS = 160`, `MAX_REPLY_MESSAGES = 4`, `MAX_NOTES_CHARACTERS = 500`.

Tool names:

| Tool                      | Arguments                                              | Effect                                   |
| ------------------------- | ------------------------------------------------------ | ---------------------------------------- |
| `search_official_responses` | `query: string (1..1000)`                            | RAG search; result goes back to the LLM  |
| `respond_to_user`         | `messages: string[1..4]`, each at most 160 characters  | terminal, outcome `replied`              |
| `scale_to_specialist`     | `notes: string (<= 500)`, `user_message: string (1..160)` | terminal, outcome `escalated`        |
| `stay_silent`             | `reason?: string (<= 200)`                             | terminal, outcome `silent`               |

## Query pipeline (`ai_infra/query_service.py`)

Naming follows `messaging/kit_service.py`.

- `process_history(history, query) -> list[dict]`: `system` (instructions, title, initial message), the turns as `user`/`assistant` messages, then the current query as the last `user` message. Tools are passed to the client, not stored in the list.
- `process_llm_responses(db, ctx, model, messages) -> QueryResult`: the loop. It ends the read transaction (`db.rollback()`) before each LLM call, so no connection is held while the model works.
  1. Call `chat` (at most `AI_MAX_ROUNDS`).
  2. Append the assistant message.
  3. No tool calls (plain text): never silence. The model is told that only the tools reach the user (`PLAIN_TEXT_NOTICE`, a `user` message) and the turn counts as an invalid attempt. Silence is the explicit tool `stay_silent`, which ends the loop with outcome `silent`.
  4. Otherwise run the tool calls in order. A search appends a `tool` message. The first terminal call ends the loop and later calls of the turn are ignored.
  5. `respond_to_user` is validated (1 to 4 strings, trimmed, 1 to 160 characters). On a violation the tool result is an error text and the loop continues (`MAX_INVALID_ATTEMPTS = 3`). Arguments that are not valid JSON get their own message, with an example object, because small models often break the quotes. The third violation escalates with the note "AI reply was invalid.".
  6. Rounds exhausted: escalate with the note "AI did not reach an answer.".
- `run_query(...) -> QueryResult(outcome, replies, user_message, escalation_note, messages, reason)`.
- Search tool: `embed_question(query)` then `rag_infra.service.search_response(db, institution_id, group_id, query, vector, max_responses=3)`. The result is a JSON list of `{content, section, pages}`, cut at 6000 characters. An empty list is returned as such, so the model can escalate. `EmbeddingError` and unexpected errors return `{"error": "search_unavailable"}`.
- Error mapping: `NoAIModelError`, `AIModelUnavailableError` and `LLM*Error` give outcome `unavailable` with a fixed reason. No exception text is copied into a result.
- Transcript: the OpenAI-format list without the system message. Tool results contain only passages of the caller's own institution and group.

**Prompt injection.** The citizen's text and the documents are untrusted. The model can act only through four tools, none of which takes an institution or group id, replies are limited to 160 characters, and the search is filtered by the ids of the server. The worst result of an injection is a wrong reply in that conversation.

## History (`messaging.service.get_history`)

At most three statements:

1. group title and, through outer joins on contact and conversation, the conversation id (`Group.id = :g AND Group.institution_id = :i`, `Contact.phone = :p`).
2. the latest message of the conversation with a `broadcast_id` (the initial message).
3. the last `limit` messages (`ORDER BY created_at DESC, id DESC LIMIT :limit`, excluding the initial message and, when given, `before_message_id` and later ones), reversed in Python.

The phone is only unique per institution, so the institution id is part of every predicate.

## Inbound integration

**No JWT on this path.** The SMS comes from the provider's webhook, which has no JWT. Its only credential is the provider's authenticity check (`verify_webhook`), and `institution_id` comes from the verified provider row. The task receives only the `message_id` and reads `institution_id`, `group_id` and the phone from the stored message and conversation, so nothing in the payload of the SMS can choose a tenant. The JWT is used only by the dry-run route (`POST /ai-infra/query`) and by the model-management routes.

`providers/webhooks.py::_process_inbound` calls `service.dispatch_ai_answer(message_id)` for each message recorded and not duplicate. It uses `celery_app.send_task("answer_inbound_message_task", args=[id], queue="ai", retry=False)` by name and swallows failures with a log line, like `_dispatch_send`.

`workers/ai_tasks.py::answer_inbound_message_task(message_id)`:

1. One joined `SELECT` loads message, conversation, contact, group and the two guards (a later inbound message exists, an outbound message exists after it). Skip rules of Requirement 11.2.
2. Stale message (older than `AI_MAX_AGE_MINUTES`): escalate without calling the LLM.
3. `run_query(..., before_message_id=message_id)`.
4. `messaging.service.apply_ai_outcome(db, message_id, replies=..., escalate=..., escalation_note=...)`.
5. `SoftTimeLimitExceeded` gives `unavailable` with the note "AI timed out.". Any other exception rolls back, logs the class name only and gives `unavailable`.

`apply_ai_outcome` (messaging module, takes plain values so that messaging never imports `ai_infra`): locks the conversation, discards the outcome when a newer inbound message exists, creates the AI messages with `created_at = now + i microseconds` (so that the order `(created_at, id)` is the order of the replies), sets status and `escalation_note`, updates `last_message_at`, commits, and queues one `send_pending_sms_task(message_ids=[...])`. `send_pending_messages` gains a `message_ids` filter. It already sends in `(created_at, id)` order inside one task, so the parts of an answer arrive in order.

The status is `UNSOLVED` only on escalation or `unavailable`. While a conversation is `UNSOLVED` the AI stays silent and the operator handles it. `set_conversation_status(SOLVED)` clears `escalation_note`.

## Resource limits

New Compose service:

```yaml
worker-ai:
  build: ./backend
  container_name: kiola-worker-ai
  command: celery -A app.workers.celery_app worker -Q ai -n ai@%h --concurrency=1 --prefetch-multiplier=1 --max-tasks-per-child=200 --max-memory-per-child=4300000 --loglevel=info
  env_file: [./backend/.env]
  environment:
    HF_HOME: /hf_cache
    OMP_NUM_THREADS: "2"
    TOKENIZERS_PARALLELISM: "false"
    EMBEDDING_IDLE_SECONDS: "300"
    RERANKER_IDLE_SECONDS: "300"
    RAG_MODEL_RESIDENCY: shared
  mem_limit: 5g
  cpus: 2
  volumes: [./backend:/app, hf_cache:/hf_cache]
  depends_on: [db, redis]
```

`--max-memory-per-child` is in KiB (about 4.1 GB). It must stay clearly above what the process holds with both models loaded (measured: 3.3 GB). At 3.5 GB Celery replaced the process after every task, so the models were loaded again each time and an answer took 30 s or more. `mem_limit` sits above it, so Celery recycles the child before Docker kills the container, and a runaway task can never take memory from `db` or the API.

Memory arithmetic (float32, see `embeddings/client.py`): the embedding model is about 2.4 GB and the reranker about 0.45 GB. Each process that loads them holds its own copy: the API (`/rag-infra/responses`), `worker-rag` during an ingestion and `worker-ai` during an answer. The worst case is about 3 GB x 3 = 9 GB plus PostgreSQL, Redis, MinIO and the Python processes. `worker-ai` uses `RAG_MODEL_RESIDENCY=shared` and an idle time of 300 s: it keeps both models (about 3 GB) between answers and frees them after five quiet minutes. It was `single` with 60 s at first, but a measurement on 4 CPUs showed a search of 8 to 20 s whenever a model had to be loaded, against 0.3 s with the models in memory, and every answer after a pause paid that load. `mem_limit: 5g` holds both models with room for the process.

Target host: the Oracle Cloud free tier (16 to 24 GB of RAM). The worst case of about 9 GB fits with room for PostgreSQL, Redis and MinIO. The free Ampere A1 shape is ARM (aarch64), so every image must have an arm64 build and `torch` must be installed from its aarch64 wheel. The 4 OCPUs are shared by all services, which is why `worker-ai` is capped at `cpus: 2`.

Queue protection without a lock: with one worker and `concurrency=1`, tasks never overlap. A burst of SMS is cheap because only the last inbound message of a conversation is answered (Requirement 11.2), and a backlog older than `AI_MAX_AGE_MINUTES` is escalated to a person without calling the LLM.

Settings (`.env.example`; the unused `LLM_API_KEY` is removed, since keys now live in `ai_models`): `AI_ALLOW_PRIVATE_BASE_URL=false`, `AI_REQUEST_TIMEOUT_SECONDS=90`, `AI_MAX_ROUNDS=5`, `AI_HISTORY_MESSAGES=10`, `AI_MAX_AGE_MINUTES=10`, `AI_SEARCH_MAX_PASSAGES=3`, `AI_TASK_SOFT_TIME_LIMIT_SECONDS=240`.

## Frontend

```text
components/providers/
  messages/Providers.tsx, ProviderDetails.tsx     (moved, imports updated)
  ai/AddAiProvider.tsx                            (add and edit dialog)
  ai/AiProviders.tsx                              (list page body)
app/dashboard/ai-models/list/page.tsx             (Suspense + AiProviders)
app/api/ai-infra/[[...path]]/route.ts             (JWT proxy, like app/api/providers)
lib/api/ai-infra.ts, types/ai-infra.ts
helpers/menuItems.ts                              (AI_MODELS group)
```

- `AddAiProvider` follows `ProviderDetails` (title id, focus handling, Escape, click outside) and uses `TextField`, `Button` (`primary` for Adicionar or Guardar, `text` for Cancelar) and the font tokens of `globals.css`. The API key uses `TextField type="password"`, which already has the eye toggle. In edit mode the value starts as `********` and clears on focus.
- `AiProviders` mirrors `Providers`: `ListItems`, `Confirmation`, `Snackbar`, `?action=add`, the preferred row with the primary border. Row actions: Editar, Apagar, Selecionar (not shown for the preferred model).
- `menuItems.ts`: `AI_MODELS` group (`Bot` icon, links `/dashboard/ai-models/list?action=add` and `/dashboard/ai-models/list`), added to `admin` (after `PROVIDERS`) and to `admin_major` (before `LOGOUT`).

## Design Decisions

- **`institution_id` NULL instead of a `scope` column.** One source of truth. The authorisation predicate is the same for every operation.
- **Preferred as a column, not a pointer on `institutions`.** The platform scope has no parent row to hold a pointer. A partial unique index enforces one preferred model per scope.
- **A preferred model can be deleted.** The confirmation warns about it, and the institution falls back to the platform model. Refusing, as the SMS providers do, would trap the last model of an institution.
- **Pure `run_query`, writes in the task.** The route and the task cannot diverge, and the dry run has no side effects.
- **Queue on `worker-ai`, not the API process.** A lost task in the API would be silent, and the LLM wait would hold request threads. The memory cost is accepted and bounded.
- **No retries and no late ack.** Same rule as the SMS task: a crash may lose an answer but never sends one twice.
- **Only the last inbound message is answered.** It bounds the cost of bursts and floods and keeps replies coherent.
- **Escalation note in a column.** The smallest change that lets an operator read why the AI escalated.
- **No `temperature`.** Some current models reject any value but the default.

## Known risks

- **160 characters are 160 only in GSM-7.** Portuguese letters such as ã, õ, á, í, ó, â, ê and ô are outside the basic GSM-7 alphabet. A message with one of them is sent as UCS-2 with 70 characters per segment, so a 160-character reply can be billed as 3 SMS. The limit stays at 160 logical characters, as decided. A segment counter can be added later.
- **A killed worker loses the task being run.** The citizen gets no answer and the conversation stays `SOLVED`. `mem_limit` and `--max-memory-per-child` make it rare.
- **DNS rebinding** of a `base_url` between validation and call is reduced (second check, no redirects) but not eliminated.
- **No per-contact rate limit.** A citizen can still cost the institution one LLM call per answered burst. A cap per contact and hour is a possible follow-up.

## Error Handling

Business failures return HTTP 200 with `success: false` and the locals `list_ai_models`, `ai_model_creation`, `ai_model_update`, `ai_model_selection`, `ai_model_removal` and `ai_query`. Unexpected errors return "Something went wrong: <ExceptionClass>" only, because database and SDK texts may carry the key. Authorisation failures return the standard 401 with `local: "permission"`.
