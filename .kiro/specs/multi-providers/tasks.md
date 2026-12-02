# Implementation Plan: Multi-Providers

## Overview

The plan follows the design order: configuration and dependencies, crypto module, migration and models, adapter base and registry, the five adapters (one task each), provider service and router, webhooks, messaging service changes, the Celery task, Test Kit adjustments with the removal of the old gateway code, a backend checkpoint, then the frontend and a final checkpoint. Backend paths are relative to `backend/app/` unless stated, and frontend paths to `frontend/src/`. The design is the source of truth. The user-mandated folder names (`integrations/multi_providers/` with an underscore, `components/providers/`, `modules/providers/`) are used as written. Property tests (the design's 20 correctness properties) and unit tests are optional sub-tasks marked with `*`.

## Tasks

- [x] 1. Configuration and dependencies
  - [x] 1.1 Update settings and dependencies
    - `backend/.env.example`: remove `SMS_GATEWAY`; add `PROVIDER_ENCRYPTION_KEY` (with the Fernet generation command in a comment) and `PUBLIC_BASE_URL=http://localhost:8000`; keep `SMS_WEBHOOK_SIGNING_SECRET`
    - `backend/requirements.txt`: add `cryptography` (`httpx` is already listed)
    - `backend/requirements-dev.txt`: add `twilio` (test oracle for the Twilio signature only); outbound HTTP is tested with `httpx.MockTransport`, so `respx` is not added
    - Update the untracked local `backend/.env` the same way (it still holds `SMS_GATEWAY`)
    - Confirm that `docker-compose.yml` passes the new variables to both the API and the worker (through `env_file: ./backend/.env`)
    - _Requirements: 1.4, 5.1_
  - [ ]* 1.2 Write unit tests for configuration
    - `.env.example` defines the two new keys and no `SMS_GATEWAY`
    - _Requirements: 1.4_

- [x] 2. Crypto module
  - [x] 2.1 Create `core/crypto.py`
    - `MASK`, `CryptoConfigurationError`, `CryptoDecryptionError`, `require_key()`, `encrypt_secrets()`, `decrypt_secrets()`, `webhook_token(provider_id)`
    - Fernet per secret field; the key is read at call time from `PROVIDER_ENCRYPTION_KEY`
    - _Requirements: 5.1, 5.2, 5.3, 5.5, 5.6, 7.3_
  - [ ]* 2.2 Write property test for encryption at rest
    - **Property 1: Secrets are encrypted at rest and round trip**
    - **Validates: Requirements 5.1**
  - [ ]* 2.3 Write unit tests for the crypto module
    - Missing or invalid key; a wrong key raises `CryptoDecryptionError`; `webhook_token` is deterministic, differs per provider and changes with the key
    - _Requirements: 5.1, 5.5, 7.3_

- [x] 3. Migration and models
  - [x] 3.1 Create the provider enums and models
    - `modules/providers/{__init__,enums,models}.py`: `ProviderType` (four real values, stored by member name), `Provider` with the check `jsonb_typeof(credentials) = 'object'`, `uq_providers_institution_lower_name` and `ix_providers_institution_created`
    - `modules/institutions/models.py`: `Institution.preferred_provider_id` (`use_alter=True`, `ON DELETE SET NULL`, indexed), no ORM relationship
    - Import the new model in `db/registry.py` and `alembic/env.py`
    - _Requirements: 1.1, 1.2, 1.3_
  - [x] 3.2 Create the Alembic migration
    - `alembic/versions/b8e5f1a3c9d2_create_providers.py` with `down_revision = "a7d2e9c4b318"`: table and indexes, then the institution column, index and foreign key; the downgrade reverses them
    - _Requirements: 1.1, 1.2, 1.3_
  - [ ]* 3.3 Write unit tests for the migration
    - `downgrade -1` then `upgrade head` succeeds; deleting a provider sets the preference to NULL; the unique lower-name index rejects case variants
    - _Requirements: 1.2, 1.3_

- [x] 4. Adapter base and registry
  - [x] 4.1 Create `integrations/multi_providers/base.py` and `http.py`
    - `CredentialField`, the neutral dataclasses, `ProviderAdapter` (concrete `send`, `validate_credentials`, default `reply`), the error classes, `sanitise_error`, `to_e164`
    - `make_client()`: `httpx.Client` with a 10 s timeout and no redirects
    - _Requirements: 4.8, 5.4, 7.1, 7.2, 8.5_
  - [x] 4.2 Create `integrations/multi_providers/registry.py`
    - `REAL_TYPES`, `get_adapter()` (raises `UnsupportedProviderTypeError`), `all_adapters()`; imports the five adapters, so it is written after tasks 5 to 9 (see the dependency graph)
    - _Requirements: 7.1_
  - [ ]* 4.3 Write unit tests for the base contract
    - `validate_credentials` (strips, unknown keys, `required`, `required_any`, length, control characters); `sanitise_error` hides values of four or more characters and cuts to 255; `to_e164` is idempotent
    - _Requirements: 4.4, 5.4, 7.2, 8.5_
  - [ ]* 4.4 Write property test for outbound conversion
    - **Property 11: Outbound conversion**
    - Parametrised over the registry, with the fixtures of tasks 6 to 9
    - **Validates: Requirements 7.2**
  - [ ]* 4.5 Write property test for send response parsing
    - **Property 12: Send response parsing**
    - Use `httpx.MockTransport` with documented success and error responses
    - **Validates: Requirements 7.2, 8.3, 8.5**
  - [ ]* 4.6 Write property test for the inbound round trip
    - **Property 13: Inbound conversion round trip**
    - **Validates: Requirements 7.2**

- [x] 5. Virtual adapter
  - [x] 5.1 Create `integrations/multi_providers/virtual.py` and move the signature module
    - `VirtualAdapter` (`send` never fails and returns `delivered=True`; HMAC `verify_webhook`; JSON `convert_webhook`; `convert_status` returns `[]`) and `new_message_id()`
    - Move `integrations/sms/signature.py` to `integrations/multi_providers/signature.py` with `smart_relocate`; it now raises `ProviderConfigurationError`
    - _Requirements: 7.1, 7.2, 7.6, 9.2, 12.2_
  - [ ]* 5.2 Write unit tests for the Virtual adapter
    - Message id format; signature accept and reject; blank secret or header is rejected
    - _Requirements: 7.2, 7.5, 7.6, 9.2_

- [x] 6. Twilio adapter
  - [x] 6.1 Create `integrations/multi_providers/twilio.py`
    - Form-encoded send (`MessagingServiceSid` else `From`, `StatusCallback`), Basic auth, response parsing, `X-Twilio-Signature` over the `PUBLIC_BASE_URL` URL (`hmac.compare_digest`), inbound and status conversion, status mapping, empty TwiML `reply`
    - `account_sid` must be alphanumeric and is percent-quoted in the URL
    - _Requirements: 3.6, 7.2, 7.3, 9.5_
  - [ ]* 6.2 Write fixtures and unit tests for Twilio
    - `tests/fixtures/multi_providers/twilio.py` with `build_inbound`, `build_status`, `sign` and documented success and error responses
    - Own signature compared with `twilio.request_validator.RequestValidator` as oracle; TwiML bytes and content type
    - _Requirements: 7.3, 7.5_

- [x] 7. Vonage adapter
  - [x] 7.1 Create `integrations/multi_providers/vonage.py`
    - Send to `rest.nexmo.com/sms/json` with Basic auth and a number without `+`; success when `messages[0].status == "0"`; JSON inbound; delivery receipts; `sig` check with the five algorithms and a 5 minute window, otherwise the URL token
    - _Requirements: 3.6, 7.2, 7.3, 9.5_
  - [ ]* 7.2 Write fixtures and contract tests for Vonage
    - `tests/fixtures/multi_providers/vonage.py`; every signature algorithm, the token fallback, multi-part `message-id` and error codes
    - _Requirements: 7.3, 7.5_

- [x] 8. Infobip adapter
  - [x] 8.1 Create `integrations/multi_providers/infobip.py`
    - `POST {base_url}/sms/3/messages` with `Authorization: App`, JSON body and delivery webhook URL; `results[]` inbound and reports; URL token check; base URL validation (https, no userinfo, port, path or query, allow-listed host) at validation and at send time
    - _Requirements: 3.6, 4.6, 7.2, 7.3, 9.5_
  - [ ]* 8.2 Write fixtures and contract tests for Infobip
    - `tests/fixtures/multi_providers/infobip.py`; `results[]` with several items; status mapping; token accept and reject
    - _Requirements: 7.3, 7.5_
  - [ ]* 8.3 Write property test for the base URL allow list
    - **Property 5: Infobip base URL allow list**
    - **Validates: Requirements 4.6**

- [x] 9. Telnyx adapter
  - [x] 9.1 Create `integrations/multi_providers/telnyx.py`
    - `POST /v2/messages` with a Bearer key (`from` else `messaging_profile_id`, `webhook_url`); `message.received`, `message.sent` and `message.finalized` events; Ed25519 check over `timestamp|raw_body` (raw 32-byte key, DER fallback, 300 s tolerance)
    - _Requirements: 3.6, 7.2, 7.3, 9.5_
  - [ ]* 9.2 Write fixtures and contract tests for Telnyx
    - `tests/fixtures/multi_providers/telnyx.py` with a generated Ed25519 key; tampered body, stale timestamp, ignored events
    - _Requirements: 7.3, 7.5_

- [x] 10. Provider service and router
  - [x] 10.1 Create `modules/providers/urls.py` and `schemas.py`
    - `webhook_urls()` (with `?token=` when `webhook_token_required`), `public_request_url()`
    - Request and response models without Pydantic constraints; reuse the envelopes of `messaging.schemas`
    - _Requirements: 3.5, 3.7, 11.4_
  - [x] 10.2 Create `modules/providers/runtime.py`
    - `ProviderRuntime.resolve()`: Virtual when there is no provider id, otherwise decrypt once and cache by `(provider_id, credentials)`
    - _Requirements: 5.3, 8.3_
  - [x] 10.3 Create `modules/providers/service.py`
    - Errors, `list_providers` (one query, Virtual entry on page 1), `create_provider`, `update_provider`, `select_provider`, `delete_provider` with the institution row lock
    - _Requirements: 1.5, 2.3, 3.1, 3.2, 3.3, 3.4, 3.7, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 5.1, 5.3, 5.5, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7_
  - [x] 10.4 Create `modules/providers/router.py` and include it
    - `Security.permission("admin")` on the router; `GET /types`, `GET`, `POST`, `PATCH /{id}`, `POST /{id}/select`, `DELETE /{id}`; `local` values from the design; unexpected errors return only the exception class name
    - `api_router.py`: include the router
    - _Requirements: 2.1, 2.2, 2.4, 3.1, 3.5, 5.4, 5.7_
  - [ ]* 10.5 Write property test for unique names
    - **Property 6: Names are unique per institution ignoring case**
    - **Validates: Requirements 1.3, 4.4**
  - [ ]* 10.6 Write property test for tenant isolation
    - **Property 7: Provider management is tenant isolated**
    - **Validates: Requirements 1.5, 2.3, 6.5**
  - [ ]* 10.7 Write property test for the preferred provider invariant
    - **Property 8: Preferred provider invariant**
    - Stateful sequence test, plus a two-session `concurrency` case for select and delete
    - **Validates: Requirements 3.3, 6.1, 6.2, 6.3, 6.4, 6.6**
  - [ ]* 10.8 Write property test for pagination
    - **Property 9: Pagination with the synthetic Virtual entry**
    - **Validates: Requirements 3.1, 3.2**
  - [ ]* 10.9 Write property test for updates
    - **Property 3: Updates keep blank secrets**
    - **Validates: Requirements 4.2, 4.3**
  - [ ]* 10.10 Write property test for invalid credentials
    - **Property 4: Invalid credentials change nothing**
    - **Validates: Requirements 3.6, 4.4, 4.5**
  - [ ]* 10.11 Write unit tests for the provider routes
    - Operator, `admin_major` and missing token answer 401 with `local: "permission"`; envelope keys and `local` values; `/types` lists the four types; `virtual` is read-only; missing key answers `PROVIDER_ENCRYPTION_KEY is not configured.`
    - _Requirements: 2.1, 2.2, 2.4, 3.5, 4.7, 5.5_

- [x] 11. Webhooks module
  - [x] 11.1 Create `modules/providers/webhooks.py`
    - `APIRouter(prefix="/webhooks/sms")`; the Virtual route first, then the generic inbound and status routes
    - Flow: raw body, one provider query, decrypt, verify (403 for unknown, malformed, mismatched, removed or failed), convert, one commit per item, `adapter.reply`
    - The provider is not compared with the institution's preferred provider: any registered provider of the institution is accepted when the authenticity check passes
    - An event the route does not handle returns `[]` and is acknowledged with 200
    - Envelope with `local` `sms_inbound` or `sms_status`; 500 returns the exception class name
    - _Requirements: 9.1, 9.2, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 9.10, 9.11, 9.12, 6.8, 5.3_
  - [x] 11.2 Mount the router and remove the old webhook
    - `main.py`: include the new router outside `/api/v1` in place of the old one
    - Delete `modules/messaging/webhooks.py`; `/webhooks/sms/inbound` now answers 404
    - _Requirements: 9.3, 12.4_
  - [ ]* 11.3 Write property test for webhook authenticity
    - **Property 15: Webhook authenticity**
    - Every provider with its fixtures; any change answers 403 and stores nothing
    - **Validates: Requirements 7.3, 9.2, 9.4**
  - [ ]* 11.4 Write property test for webhook idempotency
    - **Property 16: Webhook idempotency**
    - **Validates: Requirements 9.6, 9.9**
  - [ ]* 11.5 Write unit tests for the webhook routes
    - Unknown, malformed, removed and mismatched ids answer 403; an inbound for a non-preferred registered provider is accepted; Twilio always receives TwiML; invalid payload and ignored events; the 500 envelope; the Virtual route is matched first
    - _Requirements: 9.1, 9.2, 9.4, 9.5, 9.7, 9.8, 9.11, 9.12_

- [x] 12. Messaging service changes
  - [x] 12.1 Confine inbound recording and delivery reports to the institution
    - `record_inbound_message(db, institution_id, provider_id, ...)`: no preference check; the mode follows the provider type that received the message: Virtual (`provider_id is None`) resolves by `(from, to)` through `Group.sender_address` within the institution, real providers by the latest outbound message to the phone within the institution; dedupe confined to the institution; remove the old fallback
    - `apply_delivery_report(db, institution_id, ...)`: joined to `Conversation` and filtered by institution
    - Neither `record_inbound_message` nor `apply_delivery_report` is checked against the preference
    - _Requirements: 9.6, 9.9, 9.10, 9.12, 10.1, 10.2, 10.3, 10.4, 10.6, 10.7, 12.3_
  - [x] 12.2 Resolve the provider per institution in `send_pending_messages`
    - Drop the `gateway` argument and the gateway imports; add the `Institution` and `Provider` joins to the chunk query; use `ProviderRuntime`, `OutboundMessage` and `status_url`; map `ProviderError`, `CryptoConfigurationError` and `CryptoDecryptionError` to a sanitised `FAILED` error
    - The group sender address is passed to Virtual only; `from_` stays `None` for real providers
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 12.2, 12.3_
  - [ ]* 12.3 Write property test for reply resolution
    - **Property 18: Reply resolution**
    - The mode follows the provider type that received the message, whatever the preference
    - **Validates: Requirements 10.2, 10.3, 10.4, 10.6**
  - [ ]* 12.4 Write property test for institution confinement
    - **Property 17: Webhooks are confined to the institution of the provider**
    - **Validates: Requirements 9.4, 9.10, 10.1**
  - [ ]* 12.5 Write property test for send-time resolution
    - **Property 19: Send-time resolution and outcome mapping**
    - Fake registry adapter; two-session `concurrency` case for `SKIP LOCKED`
    - **Validates: Requirements 8.2, 8.3, 8.5, 12.2**
  - [ ]* 12.6 Write property test for delivery status mapping
    - **Property 14: Delivery status mapping**
    - **Validates: Requirements 7.2, 9.9**
  - [ ]* 12.7 Write property test for the statement count
    - **Property 10: Constant statement count**
    - **Validates: Requirements 3.4, 8.4, 12.3**
  - [ ]* 12.8 Write property test for secret leakage
    - **Property 2: Secrets never leak**
    - Provider routes, captured logs, webhook responses and the `error` of failed messages
    - **Validates: Requirements 5.2, 5.4, 8.5**
  - [ ]* 12.9 Write unit tests for the messaging service
    - `NoConversationForPhoneError` messages; an inbound message through a non-preferred registered provider is recorded; a missing encryption key fails only real-provider messages; an inactive contact is not sent
    - _Requirements: 8.5, 8.8, 9.12, 10.1, 10.4, 10.6, 10.7_
  - [ ]* 12.10 Write property test for inbound from non-preferred providers
    - **Property 20: Inbound accepted for any registered provider**
    - Several registered providers and every choice of preference (including Virtual): each authenticated inbound is recorded; after a provider is removed its inbound and status webhooks answer 403 and store nothing
    - **Validates: Requirements 6.8, 9.4, 9.12, 10.6, 10.7**

- [x] 13. Celery task
  - [x] 13.1 Update `workers/sms_tasks.py`
    - Remove the gateway factory and its error branch; call `service.send_pending_messages(db, broadcast_id=..., message_id=...)` inside `with make_client()`; keep the task name and close the session
    - _Requirements: 8.1, 8.3, 8.5_
  - [ ]* 13.2 Write unit tests for the task
    - The session is always closed; the HTTP client is passed to the service; the broker kwargs are unchanged
    - _Requirements: 8.1, 8.3_

- [x] 14. Test Kit adjustments and removal of the old gateway
  - [x] 14.1 Update `modules/messaging/kit_service.py`
    - Import from `integrations/multi_providers/`; `virtual_inbound_path(institution_id)`; `post_inbound(app, institution_id, raw, signature)`
    - _Requirements: 7.4, 12.1_
  - [x] 14.2 Update `modules/messaging/kit_router.py`
    - `ProviderConfigurationError` replaces `GatewayConfigurationError`; pass `identity.institution_id` to `post_inbound`
    - Keep the routes admin only (`Security.permission("admin")` on the router; operators get 401 with `local: "permission"`)
    - _Requirements: 7.4, 12.1, 12.2_
  - [x] 14.3 Delete `integrations/sms/` and clean up
    - Remove the package and any stale reference (`scripts/create_test_kit.py`, comments); no compatibility layer
    - _Requirements: 7.4, 12.4_
  - [ ]* 14.4 Write unit tests for the Test Kit
    - A device reply lands through the new Virtual URL, also while a real provider is preferred
    - Outbound Test Kit messages are delivered through the Virtual Adapter while Virtual is preferred
    - _Requirements: 12.1, 12.2, 12.5_
  - [ ]* 14.5 Write smoke tests for the cleanup
    - `app.integrations.sms` cannot be imported; `/webhooks/sms/inbound` answers 404
    - _Requirements: 9.3, 12.4_

- [x] 15. Checkpoint - Backend complete
  - Run `alembic upgrade head`, `downgrade -1`, then `upgrade head` again
  - Run `ruff check` and `ruff format --check` in `backend/`
  - Smoke test against the Docker stack (`docker compose up -d --build`): the API and worker start, the openapi document lists `/api/v1/providers` and the new webhook routes, an admin lists the providers and sees the Virtual entry, and an operator receives the 401 permission envelope
  - Ensure all tests pass, ask the user if questions arise.

- [x] 16. Frontend
  - [x] 16.1 Create the dedicated proxy `app/api/providers/[[...path]]/route.ts`
    - Allow-list: first segment `types`, `virtual` or a UUID; second segment only `select`; methods `GET`, `POST`, `PATCH`, `DELETE`; query keys `page` and `page_size`; token from `getSessionToken`; 401 and 502 envelopes with `local: "providers_proxy"`; `params` is a `Promise`
    - Implements Requirement 11.7: a dedicated route handler, because the messaging proxy prefixes `/messaging/` and its `ALLOWED_ROOTS` cannot reach `/providers`; the Webhooks are not reachable through it
    - _Requirements: 11.7_
  - [x] 16.2 Add types and API helpers
    - `types/providers.ts`: `ProviderType`, `CredentialField`, `ProviderTypeInfo`, `Provider`, `WebhookUrls`
    - `lib/api/providers.ts`: `listProviderTypes`, `listProviders`, `createProvider`, `updateProvider`, `selectProvider`, `deleteProvider` through one `request<T>` with the normalisation of `lib/api/messaging.ts`
    - _Requirements: 11.2, 11.4, 11.5_
  - [x] 16.3 Add the "Providers" menu item in `helpers/menuItems.ts`
    - Grouped item (icon `Radio`) with "Adicionar" (`/dashboard/providers/list?action=add`) and "Listar" (`/dashboard/providers/list`), in the `admin` list only, before `LOGOUT`
    - _Requirements: 11.1_
  - [x] 16.4 Create `components/providers/ProviderDetails.tsx`
    - Modal with the `Confirmation` overlay classes, Escape and backdrop close; type `Dropdown` (add) or text (edit); name and one field per descriptor (`type="password"` for secrets, hint to keep a masked value, `required_any` hint)
    - After a create, switch to edit mode and show the inbound and status webhook URLs returned by the backend with a "Copiar" `Button` each (label "Copiado" for two seconds); a hint that Vonage and Infobip URLs contain a secret; unavailable message without `PUBLIC_BASE_URL`
    - _Requirements: 11.4, 11.5, 11.6_
  - [x] 16.5 Create `app/dashboard/providers/list/page.tsx`
    - `"use client"`, `Suspense` around `useSearchParams`; `ListItems` with "Nome", "Tipo", "Estado"; preferred row highlighted; "Virtual (teste)" first on page 1
    - Actions: Virtual none, preferred `[Editar]`, others `[Remover, Selecionar, Editar]`; `Confirmation` for Remover; `Snackbar` with the backend message; `?action=add` opens `ProviderDetails` and closing it calls `router.replace(LIST_PATH)`
    - _Requirements: 11.2, 11.3, 11.5, 11.6_

- [x] 17. Final checkpoint - Ensure all tests pass
  - Run `npx tsc --noEmit`, `npm run lint` and `npm run build` in `frontend/`
  - Run the manual verification script from the design (Twilio Trial account and a public tunnel)
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The optional test tasks were not written before the submission deadline, so they stay unchecked. In particular there are no automated contract tests for the Vonage, Infobip and Telnyx adapters yet: they follow the documented payloads and are not exercised against live accounts.
- Only Twilio (Trial account) can be tested live before the deadline. Vonage, Infobip and Telnyx are contract-tested against fixtures built from documented payloads; the items marked U in the design's payload reference must be confirmed at first real use.
- Backend tests run from `backend/` with `pytest` against the Compose PostgreSQL; each test task writes its own `tests/test_multi_providers_*.py` file. Outbound HTTP uses `httpx.MockTransport`.
- The frontend has no test runner. Task 17 relies on `tsc`, `eslint`, `next build` and the manual script.
- Task 4.2 imports all five adapters, and tasks 11 and 12 depend on each other's signatures, so the dependency graph does not follow the task numbers. Between tasks 5.1 and 14.3 the old `integrations/sms` code is still present and some imports are transitional.
- Known limitations (design, "Known Limitations"): only Twilio is live-tested, one real number cannot tell two groups of the same institution apart, a reply that arrives at an old provider's number after switching is recorded and may attach to a conversation whose last outbound message went through another provider, a very fast delivery report can be lost, and the items marked U in the design are confirmed at first real use.
- Tasks that write the same file are placed in different waves.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1", "3.1", "4.1"] },
    { "id": 2, "tasks": ["2.2", "2.3", "3.2", "4.3", "5.1", "6.1", "7.1", "8.1", "9.1"] },
    { "id": 3, "tasks": ["3.3", "4.2", "5.2", "6.2", "7.2", "8.2", "8.3", "9.2", "12.1"] },
    { "id": 4, "tasks": ["4.4", "4.5", "4.6", "10.1", "10.2"] },
    { "id": 5, "tasks": ["10.3", "11.1", "12.2"] },
    { "id": 6, "tasks": ["10.4", "11.2", "13.1", "14.1"] },
    { "id": 7, "tasks": ["10.5", "10.6", "10.7", "10.8", "10.9", "10.10", "10.11", "11.3", "11.4", "11.5", "12.3", "12.4", "12.5", "12.6", "12.7", "12.8", "12.9", "12.10", "13.2", "14.2"] },
    { "id": 8, "tasks": ["14.3", "14.4"] },
    { "id": 9, "tasks": ["14.5"] },
    { "id": 10, "tasks": ["15"] },
    { "id": 11, "tasks": ["16.1", "16.2", "16.3"] },
    { "id": 12, "tasks": ["16.4"] },
    { "id": 13, "tasks": ["16.5"] },
    { "id": 14, "tasks": ["17"] }
  ]
}
```
