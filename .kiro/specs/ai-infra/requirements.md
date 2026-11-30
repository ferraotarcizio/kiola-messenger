# Requirements Document

## Introduction

The `ai_infra` module lets Kiola answer a citizen's SMS with an LLM. Admins register LLM models (any OpenAI-compatible API). The inbound-SMS flow builds the conversation context, lets the model search the institution's official documents (RAG) and then reply, escalate to a human, or stay silent. A dry-run route lets an admin test the same pipeline without sending anything.

## Glossary

- **AI model**: a stored LLM configuration: display name, model name, API key, optional base URL.
- **Scope**: who owns a model. `institution` (created by an `admin`, used by that institution only) or `platform` (created by `admin_major`, used by every institution that has no preferred model of its own). The scope is stored as `institution_id`, which is `NULL` for the platform scope.
- **Preferred model**: the one model of a scope that is used to answer. A scope has at most one.
- **Query**: one run of the answering pipeline for one citizen question.
- **Outcome**: the decision of a query: `replied`, `escalated`, `silent` or `unavailable`.
- **Envelope**: the response shape `{success, message, local}`, extended with `data`.

## Requirements

### Requirement 1: Register an AI model

**User Story:** As an admin, I want to register an LLM with its API key, so that Kiola can answer my citizens' questions with it.

#### Acceptance Criteria

1. WHEN `POST /ai-infra/models` is called THEN the system SHALL store `display_name`, `model_name`, `api_key` and the optional `base_url`.
2. WHEN the caller is an `admin` THEN the model SHALL belong to the caller's institution. WHEN the caller is an `admin_major` THEN the model SHALL have the platform scope. The scope SHALL come from the JWT only, never from the request.
3. WHEN the scope already has 20 models THEN the system SHALL return "A scope cannot have more than 20 AI models!" and store nothing.
4. WHEN `display_name` matches (case-insensitively) another model of the same scope THEN the system SHALL return "An AI model with this name already exists!".
5. WHEN `display_name`, `model_name` or `api_key` is blank, or a value is too long THEN the system SHALL return an envelope error and store nothing.
6. WHEN `base_url` is absent THEN the system SHALL use the OpenAI endpoint. WHEN it is given THEN it SHALL be an `https` URL whose host does not resolve to a loopback, private, link-local or reserved address, unless `AI_ALLOW_PRIVATE_BASE_URL=true`.
7. THE `api_key` SHALL be stored encrypted with the key of `core/crypto.py` and SHALL never appear in a response, a log or an error message. Responses show it as `********`.
8. WHEN the scope has no preferred model THEN the new model SHALL become the preferred one. Otherwise it SHALL NOT.
9. WHEN `PROVIDER_ENCRYPTION_KEY` is missing THEN the system SHALL refuse to store a key.

### Requirement 2: List AI models

**User Story:** As an admin, I want to see my models, so that I can manage them.

#### Acceptance Criteria

1. WHEN `GET /ai-infra/models` is called THEN the system SHALL return one page of the caller's scope (own institution for `admin`, platform for `admin_major`), oldest first, each with id, display name, model name, base URL, masked API key, `is_preferred` and creation date.
2. THE list SHALL be read with one query and paginated as described in the `pagination` spec.
3. THE routes of this module SHALL answer 401 (`local: "permission"`) to any role other than `admin` and `admin_major`. The `query` route is the exception (see Requirement 10).

### Requirement 3: Edit an AI model

**User Story:** As an admin, I want to change a model and replace its API key whenever necessary.

#### Acceptance Criteria

1. WHEN `PATCH /ai-infra/models/{id}` is called THEN the system SHALL apply only the fields present in the payload.
2. WHEN `api_key` is blank or equal to the mask THEN the stored key SHALL be kept. WHEN it holds another value THEN the stored key SHALL be replaced.
3. WHEN the id is malformed, unknown or belongs to another scope THEN the system SHALL return "AI model not found!" and change nothing.
4. THE same validation and name rules of Requirement 1 SHALL apply.

### Requirement 4: Choose the preferred model

**User Story:** As an admin, I want to choose which model answers, so that I can switch models without deleting any.

#### Acceptance Criteria

1. WHEN `POST /ai-infra/models/{id}/select` is called THEN the system SHALL make that model the only preferred one of its scope, in one transaction.
2. THE database SHALL refuse two preferred models in one scope (partial unique index).
3. WHEN the model is already preferred THEN the call SHALL succeed and change nothing.
4. WHEN the id is malformed, unknown or belongs to another scope THEN the system SHALL return "AI model not found!".

### Requirement 5: Delete an AI model

**User Story:** As an admin, I want to delete a model I no longer use.

#### Acceptance Criteria

1. WHEN `DELETE /ai-infra/models/{id}` is called THEN the system SHALL delete the model only if it belongs to the caller's scope. The scope SHALL come from the JWT: an `admin` deletes models of their institution, an `admin_major` deletes platform models.
2. WHEN the id is malformed, unknown or belongs to another scope THEN the system SHALL return "AI model not found!".
3. WHEN the deleted model was preferred THEN the scope SHALL have no preferred model, and an institution falls back to the platform preferred model (Requirement 6).

### Requirement 6: Resolve the model of a query

**User Story:** As the platform, I want each institution to use its own model, and otherwise the platform one.

#### Acceptance Criteria

1. THE service `get_ai_provider(db, institution_id)` SHALL return the preferred model of the institution. WHEN there is none THEN it SHALL return the preferred platform model. WHEN there is none THEN it SHALL raise `NoAIModelError`.
2. THE service SHALL read both candidates in one query and SHALL decrypt only the chosen key.
3. WHEN the key cannot be decrypted THEN the service SHALL raise `AIModelUnavailableError` without revealing any value.

### Requirement 7: LLM client

**User Story:** As a developer, I want one small client for any OpenAI-compatible API, so that models can be swapped freely.

#### Acceptance Criteria

1. THE client `integrations/llm/client.py` SHALL call Chat Completions through the `openai` SDK with `model_name`, `api_key`, `base_url`, `messages` and `tools`, and SHALL return the assistant message and its tool calls.
2. THE client SHALL create one SDK client per call, SHALL NOT follow redirects, SHALL use the timeout of `AI_REQUEST_TIMEOUT_SECONDS` (default 90, because a free-tier model can take 45 s for one call) and one SDK retry.
3. THE client SHALL map SDK failures to `LLMAuthError`, `LLMTimeoutError`, `LLMRateLimitError` (HTTP 429, a kind of `LLMUnavailableError`) or `LLMUnavailableError`, with fixed messages that never contain the key, the URL or the provider text.
4. THE client SHALL NOT send `temperature` or token limits, because some models reject them.
5. THE `base_url` SHALL be validated again immediately before each call.

### Requirement 8: Instructions and tools

**User Story:** As the product owner, I want the assistant's behaviour defined in one reviewable place.

#### Acceptance Criteria

1. THE file `integrations/llm/instructions.py` SHALL hold the system instructions of "Kiola AI" in UK English (the rules of the product owner, which make the model reply in the language of the user) with the placeholder `{Group Title}`. The placeholder SHALL be replaced with plain string replacement, not `str.format`, because the title is free text.
2. THE instructions SHALL tell the model that, when a search returns no results, it should try searching in the user's language. WHEN the official sources still do not answer THEN the model SHALL NOT answer from general knowledge and SHALL escalate to a human specialist. The `notes` of the escalation SHALL say what the user asked and what the official documents do not cover, so that the institution can improve them, and the model SHALL also give a short `user_message` in the user's language, saying that the question was forwarded to a specialist.
3. THE file `integrations/llm/tools_schemas.py` SHALL define four tools in the OpenAI function format:
   - `search_official_responses(query)`;
   - `respond_to_user(messages)`, an array of 1 to 4 strings of at most 160 characters each;
   - `scale_to_specialist(notes, user_message)`, with a required `user_message` of 1 to 160 characters;
   - `stay_silent(reason?)`, the only way to not reply, with an optional `reason` of at most 200 characters that is kept in the log and never sent.
4. THE tools SHALL NOT take an institution id or a group id. The server supplies both.

### Requirement 9: Conversation history

**User Story:** As the assistant, I want the group title, the initial message and the recent turns of the conversation, so that I answer in context.

#### Acceptance Criteria

1. THE service `messaging.service.get_history(db, institution_id, group_id, phone, before_message_id=None, limit=10)` (the caller passes `AI_HISTORY_MESSAGES`) SHALL return the group title, the initial message and the last `limit` turns, oldest first.
2. THE initial message SHALL be the body of the most recent broadcast message of the conversation, or `None` when there is none. It SHALL NOT repeat as a turn.
3. INBOUND messages SHALL be `user` turns. OUTBOUND messages (AI or person) SHALL be `assistant` turns.
4. WHEN `before_message_id` is given THEN that message and every later one SHALL be left out.
5. WHEN the group does not belong to the institution THEN the service SHALL raise `GroupNotFoundError`. WHEN the phone has no conversation in the group THEN it SHALL return no turns.
6. THE service SHALL use at most three statements, whatever the number of messages.

### Requirement 10: Query pipeline and route

**User Story:** As an admin, I want to test the assistant on a question without sending any SMS.

#### Acceptance Criteria

1. THE service `run_query(db, institution_id, group_id, phone, query, before_message_id=None)` SHALL build the messages (`process_history`), resolve the model (`get_ai_provider`) and run the tool loop (`process_llm_responses`). It SHALL write nothing to the database and send no SMS.
2. THE loop SHALL call the LLM at most `AI_MAX_ROUNDS` times (default 5).
3. WHEN the LLM calls `search_official_responses` THEN the system SHALL embed the query, call `rag_infra.service.search_response` with the server-supplied institution and group (at most 3 passages) and return the passages (text, section and pages only, at most 6000 characters) as the tool result. WHEN the search fails THEN the tool result SHALL say the search is unavailable.
4. WHEN the LLM calls `respond_to_user` THEN the loop SHALL end with outcome `replied` and the messages as the replies.
5. WHEN the LLM calls `scale_to_specialist` THEN the loop SHALL end with outcome `escalated`, the notes (cut to 500 characters) and the user message. A call without a user message is invalid (criterion 8), so the citizen always learns that the question went to a person.
6. THE first terminal tool call of a turn SHALL end the loop, and later calls of the same turn SHALL be ignored.
7. WHEN the LLM calls `stay_silent` THEN the outcome SHALL be `silent` (with the reason, if any), and nothing SHALL be sent. WHEN the LLM ends a turn with plain text and no tool call THEN the system SHALL NOT read it as silence, because a weak model often writes its answer as plain text: it SHALL tell the model that only the tools reach the user and give it another turn, counted as an invalid attempt (criterion 8).
8. WHEN a reply or an escalation is invalid (arguments that are not valid JSON, an empty reply, a reply longer than 160 characters, or more than 4 replies) THEN the system SHALL return the reason as the tool result and let the LLM try again, up to 3 invalid calls in one query. WHEN the third call is also invalid, or the rounds run out, THEN the outcome SHALL be `escalated` with a note saying so. The reason for arguments that are not valid JSON SHALL say so and show an example of the expected object.
9. WHEN no model is configured, the key is invalid, or the LLM times out or fails THEN the outcome SHALL be `unavailable`, with a reason that holds no secret.
10. WHEN `POST /ai-infra/query` is called by an `admin` with `query`, `group_id` and `destination_number` THEN the system SHALL run the pipeline and return `data` (with `success: false` and the reason as `message` when the outcome is `unavailable`) with `query`, `institution_id`, `group_id`, `destination_number`, `outcome`, `replies`, `escalation_note` and `messages` (the transcript in OpenAI format, tool calls and tool results included, system message left out). Nothing SHALL be persisted.
11. THE `institution_id` SHALL come from the JWT only. Other roles, including `admin_major` and `operator`, SHALL get the 401 `permission` envelope.
12. WHEN the query is blank or longer than 1000 characters, the group is unknown to the institution, or the phone is not E.164 THEN the system SHALL return an envelope error.

### Requirement 11: Answer inbound SMS

**User Story:** As a citizen, I want an answer to my SMS, and as an operator, I want to see what the AI could not answer.

#### Acceptance Criteria

1. WHEN the webhook records a new (not duplicate) inbound message THEN it SHALL queue `answer_inbound_message_task` on the `ai` queue after the commit, and SHALL answer the provider without waiting. A failure to queue SHALL be logged and SHALL NOT fail the webhook.
2. THE task SHALL skip the message (no LLM call, no write) WHEN any of these holds: the contact is inactive or opted out; the group is not active; the conversation is `UNSOLVED`; a later inbound message exists in the conversation (its own task answers); an outbound message already exists after it.
3. WHEN the message is older than `AI_MAX_AGE_MINUTES` (default 10) THEN the task SHALL not call the LLM and SHALL escalate with the note "AI answer was delayed.".
4. WHEN the outcome is `replied` THEN the system SHALL store each reply as an OUTBOUND message of `sender_type AI` and `delivery_status PENDING`, in order, and SHALL queue one send task for all of them so that they are sent in order.
5. WHEN the outcome is `escalated` THEN the system SHALL set the conversation to `UNSOLVED` and store the notes in `conversations.escalation_note`. WHEN a user message is present THEN it SHALL be stored and sent as in criterion 4.
6. WHEN the outcome is `unavailable` THEN the system SHALL set the conversation to `UNSOLVED` with the note "AI unavailable." followed by the fixed reason (for example "The AI model rejected the API key."), and send nothing.
7. WHEN the outcome is `silent` THEN the system SHALL change nothing and SHALL log it.
8. THE conversation SHALL be locked while the outcome is applied, and a newer inbound message found at that point SHALL discard the outcome.
9. WHEN an operator sets the conversation to `SOLVED` THEN `escalation_note` SHALL be cleared.
10. THE task SHALL have a soft time limit of `AI_TASK_SOFT_TIME_LIMIT_SECONDS` (default 240 s, because an SMS answer after a few minutes is normal) and a hard limit 60 s later (300 s). WHEN the soft limit is hit THEN the conversation SHALL be handed to a person with the note "AI timed out.". The limit SHALL reach the task even when it is raised inside the LLM call or the search, and neither SHALL turn it into a model failure.
11. THE task SHALL NOT be retried and SHALL NOT be acknowledged late, so a message is never answered twice.
12. THE conversation response SHALL include `escalation_note`, and the conversation page SHALL show it as "Nota da IA" while the conversation is `UNSOLVED`.

### Requirement 12: Resource limits

**User Story:** As the operator of the VPS, I want AI answering to be unable to starve the other services.

#### Acceptance Criteria

1. THE AI task SHALL run only in a dedicated Compose service `worker-ai` on queue `ai`, with `--concurrency=1`, `--prefetch-multiplier=1`, `--max-tasks-per-child` and `--max-memory-per-child`.
2. THE service SHALL have a Docker memory limit and a CPU limit, a thread limit for the model libraries (`OMP_NUM_THREADS`) and a short model idle time (`EMBEDDING_IDLE_SECONDS`, `RERANKER_IDLE_SECONDS`), so that the models are freed when the queue is quiet.
3. THE values SHALL be set in `docker-compose.yml` and documented, with the memory arithmetic, in the design.

### Requirement 13: Menu and page structure

**User Story:** As an admin, I want a clear place to manage models.

#### Acceptance Criteria

1. THE menu SHALL keep the "Providers" group (SMS) unchanged and SHALL add a group "Modelos IA" with "Adicionar" and "Listar", for `admin` and `admin_major`.
2. THE components of the SMS providers SHALL move from `components/providers/` to `components/providers/messages/` with only their imports changed.
3. THE AI components SHALL live in `components/providers/ai/`.

### Requirement 14: Add and edit dialog

**User Story:** As an admin, I want one form to add or edit a model.

#### Acceptance Criteria

1. THE component `AddAiProvider.tsx` SHALL ask for Display name, Model name, API key and URL (optional, with the OpenAI address as hint), and SHALL have the buttons "Adicionar" (or "Guardar" when editing) and "Cancelar", both from `common/Button.tsx`.
2. THE API key field SHALL be the password `TextField`, with its show/hide eye for the text the user types.
3. WHEN editing THEN the fields SHALL be prefilled, and the API key SHALL show `********`. WHEN the user focuses it THEN it SHALL clear. WHEN it is left blank or unchanged THEN the stored key SHALL be kept. WHEN the user types a value THEN the key SHALL be replaced.
4. WHEN the backend returns an error THEN the dialog SHALL show its message and keep the typed values.
5. THE dialog SHALL close on Cancelar, on Escape and on a click outside the box, like `ProviderDetails`.

### Requirement 15: List page

**User Story:** As an admin, I want to see my models and act on them.

#### Acceptance Criteria

1. THE page `/dashboard/ai-models/list` SHALL show Name, Model, URL and State (the preferred one marked) with `ListItems`, paginated. `?action=add` SHALL open the add dialog.
2. THE actions SHALL be Editar, Apagar and, for a model that is not preferred, Selecionar.
3. WHEN the user clicks Apagar THEN the page SHALL ask for confirmation first. The text SHALL warn when the model is the preferred one.
4. WHEN an action succeeds THEN the page SHALL reload and show the backend message in a success `Snackbar`. WHEN it fails THEN the page SHALL show the message in an error `Snackbar`.
5. THE page SHALL call the backend through a Next.js route handler that attaches the JWT from the httpOnly cookie.
