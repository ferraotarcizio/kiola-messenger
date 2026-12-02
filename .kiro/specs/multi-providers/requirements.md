# Requirements Document

## Introduction

Each institution registers its own SMS providers and chooses one as preferred. All outbound sending for that institution goes through the preferred provider, while inbound replies are accepted from any provider registered by the institution. Supported providers are the built-in Virtual provider (used by the Test Kit) plus Twilio, Vonage, Infobip and Telnyx. One adapter per provider converts between the neutral message payload and the provider payload. This replaces the single global SMS gateway selected by `SMS_GATEWAY`; the old gateway code, the generic inbound webhook and `messaging/webhooks.py` are removed.

Inbound replies are accepted through any provider registered by the institution, whether or not it is the preferred one, as long as the authenticity check passes (Requirements 9 and 10). Switching the preferred provider therefore never loses replies. A reply is refused only when the provider configuration no longer exists, or when the institution and provider ids do not match. Delivery reports follow the same access rule as before.

Only Twilio (Trial account) can be prepared for live testing before the submission deadline of 4 December 2026. Vonage, Infobip and Telnyx are built from their documented payloads, with no live tests. Contract tests with fixtures are planned as optional tasks and were not written before the deadline.

Out of scope: RAG, LLM, MSG91, Africa's Talking, Plivo, Sinch, WhatsApp and MMS.

Three names differ from the project structure rules or from the original suggestion. They were mandated by the user and are recorded in the design:

- the adapter package is `backend/app/integrations/multi_providers/` (underscore, because a hyphen is not importable in Python);
- the dialog is `frontend/src/components/providers/ProviderDetails.tsx` (not in `components/common`);
- the backend module is `backend/app/modules/providers/`.

## Glossary

- **System**: the Kiola Messenger backend and frontend.
- **Institution_Admin**: a user with role `admin` in an institution.
- **Provider**: an SMS provider configuration owned by one institution, stored in the `providers` table with a type, a unique name and credentials whose secret fields are encrypted.
- **Provider_Type**: one of `twilio`, `vonage`, `infobip`, `telnyx`. `virtual` is a built-in type with no database row.
- **Virtual_Provider**: the synthetic, implicit provider used by the Test Kit. It is preferred while `institutions.preferred_provider_id` is NULL and cannot be edited or removed.
- **Preferred_Provider**: the provider referenced by `institutions.preferred_provider_id`, or the Virtual_Provider when that column is NULL.
- **Adapter**: the class per Provider_Type exposing `validate_credentials`, `convert_payload`, `send`, `parse_send_response`, `verify_webhook`, `convert_webhook`, `convert_status` and `reply`.
- **Credential_Descriptor**: a `CredentialField` (name, label, secret flag, required flag, help text) returned by an Adapter for the dynamic form. An Adapter may also declare `required_any` groups, of which at least one field must be filled.
- **Neutral_Payload**: the provider-independent representation of an inbound message, outbound message or delivery report.
- **Webhook**: a public route that receives inbound messages or delivery reports from a provider, outside `/api/v1`, without a JWT.
- **Webhook_Token**: a per-provider secret derived from the provider id and `PROVIDER_ENCRYPTION_KEY`, carried as `?token=` in the Webhook URLs of Infobip and Vonage.
- **Worker**: the Celery process that sends pending messages.
- **Envelope**: the response shape `{success, message, local}`, optionally extended with extra fields.
- **PROVIDER_ENCRYPTION_KEY**: the environment variable holding the Fernet key used to encrypt secret credential fields.
- **PUBLIC_BASE_URL**: the environment variable holding the public origin used to build Webhook URLs and to verify Twilio signatures.

## Requirements

### Requirement 1: Provider data model

**User Story:** As an Institution_Admin, I want my institution's providers stored separately from other institutions, so that credentials and traffic stay isolated.

#### Acceptance Criteria

1. THE System SHALL store each Provider with id, institution_id, type, name, credentials, created_by and created_at.
2. THE System SHALL add a nullable `institutions.preferred_provider_id` foreign key to `providers.id` with `ON DELETE SET NULL`, created together with the `providers` table by the Alembic migration `b8e5f1a3c9d2_create_providers.py`.
3. THE System SHALL enforce Provider name uniqueness per institution, ignoring letter case.
4. THE System SHALL remove the `SMS_GATEWAY` setting, add `PROVIDER_ENCRYPTION_KEY` and `PUBLIC_BASE_URL` to `.env.example`, and keep `SMS_WEBHOOK_SIGNING_SECRET`.
5. IF the institution_id of a request differs from the institution of the Provider addressed, THEN THE System SHALL treat the Provider as not found.

### Requirement 2: Access control

**User Story:** As an Institution_Admin, I want only administrators to manage providers, so that credentials are not exposed to other roles.

#### Acceptance Criteria

1. THE System SHALL require role `admin` for every route under `/api/v1/providers`.
2. IF a user without role `admin`, or a request without a token, calls a route under `/api/v1/providers`, THEN THE System SHALL answer HTTP 401 with `local: "permission"`, the same response as `/operators`.
3. THE System SHALL restrict every Provider query to the institution of the authenticated user.
4. THE System SHALL return every response of the provider routes in the Envelope, with `local` set to `provider_types` (`GET /providers/types`), `list_providers` (`GET /providers`), `provider_creation` (`POST /providers`), `provider_update` (`PATCH /providers/{id}`), `provider_selection` (`POST /providers/{id}/select`) or `provider_removal` (`DELETE /providers/{id}`).

### Requirement 3: List providers and credential schema

**User Story:** As an Institution_Admin, I want to list my providers and see which fields each type needs, so that I can register one correctly.

#### Acceptance Criteria

1. WHEN `GET /api/v1/providers` is called, THE System SHALL return a page of the institution's Providers ordered by (created_at, id), using `core/pagination.py` and the `page` and `page_size` query parameters.
2. THE System SHALL include the Virtual_Provider in the list as a synthetic entry (id `virtual`, name "Virtual (teste)") on page 1 that is not editable or removable.
3. THE System SHALL mark the Preferred_Provider in each list item.
4. THE System SHALL load the list and the preferred provider reference in one query, without per-item queries.
5. WHEN `GET /api/v1/providers/types` is called, THE System SHALL return, for each Provider_Type, its label, its Credential_Descriptors and its `required_any` groups.
6. THE System SHALL define the credentials as follows. Twilio: `account_sid`, `auth_token` (secret) and one of `from_number` or `messaging_service_sid`. Vonage: `api_key`, `api_secret` (secret), `sender`, and an optional `signature_secret` (secret). Infobip: `api_key` (secret), `base_url` and `sender`. Telnyx: `api_key` (secret), one of `from_number` or `messaging_profile_id`, and `public_key`.
7. THE System SHALL include in each real Provider item its credentials with secrets masked and its inbound and status Webhook URLs built from PUBLIC_BASE_URL, with `?token=` appended for Infobip and Vonage, and no Webhook URLs for the Virtual_Provider or when PUBLIC_BASE_URL is unset.

### Requirement 4: Create and update providers

**User Story:** As an Institution_Admin, I want to add and edit providers with validated credentials, so that sending works at first use.

#### Acceptance Criteria

1. WHEN `POST /api/v1/providers` is called with valid data, THE System SHALL create the Provider for the institution of the caller and return it in the Envelope.
2. WHEN `PATCH /api/v1/providers/{id}` is called with valid data, THE System SHALL update the Provider name and credentials and SHALL NOT change its type or institution.
3. WHEN a secret field is blank or equal to the mask in an update, THE System SHALL keep the stored value of that field.
4. IF a required credential field or `required_any` group is missing, or the Provider name is empty, longer than 100 characters, or duplicates another name of the institution ignoring letter case, THEN THE System SHALL return `success: false` with a message naming the problem and change nothing.
5. IF the Provider_Type is not one of `twilio`, `vonage`, `infobip` or `telnyx`, THEN THE System SHALL return `success: false` with the message "Unsupported provider type.".
6. WHEN the Provider_Type is `infobip`, THE System SHALL accept only an `https` Base URL without userinfo, port, path or query whose hostname matches `<id>.api.infobip.com` or `api[-<region>].infobip.com`, and SHALL otherwise return "Base URL must be an https Infobip API host.", to prevent server-side request forgery.
7. IF the Virtual_Provider is addressed by an update, THEN THE System SHALL return `success: false` with the message "The Virtual provider cannot be changed.".
8. THE System SHALL strip credential values, reject unknown credential keys, and reject values longer than 255 characters or containing control characters.

### Requirement 5: Credential protection

**User Story:** As an Institution_Admin, I want my provider secrets protected, so that a database leak or a log file does not expose them.

#### Acceptance Criteria

1. THE System SHALL encrypt each secret credential field of a Provider individually with Fernet using PROVIDER_ENCRYPTION_KEY before storing it, and SHALL store non-secret fields (such as the Account SID, senders, Infobip Base URL and Telnyx public key) in plaintext.
2. THE System SHALL return secret credential fields as a constant mask, or as an empty value when absent, in every response, and SHALL never return their plaintext or any part of it.
3. THE System SHALL decrypt credentials only in the Worker and during Webhook verification; listing, masking, creating, updating, selecting and removing Providers SHALL NOT decrypt anything, which is why secret fields are encrypted individually.
4. THE System SHALL exclude credential values from logs, error messages and the `error` stored on failed messages.
5. IF PROVIDER_ENCRYPTION_KEY is missing or invalid, THEN THE System SHALL refuse to create or update Providers and return `success: false` with the message "PROVIDER_ENCRYPTION_KEY is not configured.".
6. THE System SHALL return the Webhook_Token only inside the Webhook URLs shown to Institution_Admins, and SHALL derive it from the provider id without storing it.
7. IF an unexpected error occurs in a provider route, THEN THE System SHALL return only the exception class name in the message, never the exception text.

### Requirement 6: Select and delete providers

**User Story:** As an Institution_Admin, I want to choose the preferred provider and remove unused ones, so that I control the route of my messages.

#### Acceptance Criteria

1. WHEN `POST /api/v1/providers/{id}/select` is called, THE System SHALL set `institutions.preferred_provider_id` to that Provider, replacing the previous value, and return `success: true`.
2. WHEN the Virtual_Provider is selected, THE System SHALL set `institutions.preferred_provider_id` to NULL.
3. WHEN `DELETE /api/v1/providers/{id}` is called for a Provider that is not preferred, THE System SHALL hard delete the Provider.
4. IF the Provider is the Preferred_Provider, THEN THE System SHALL return `success: false` with the message "The preferred provider cannot be removed. Select another first." and keep the Provider.
5. IF the id is not a valid UUID or matches no Provider of the institution, THEN THE System SHALL return `success: false` with the message "Provider not found!".
6. THE System SHALL lock the institution row while changing the preferred provider and roll back on failure.
7. IF the Virtual_Provider is addressed by a delete, THEN THE System SHALL return `success: false` with the message "The Virtual provider cannot be removed.".
8. WHEN a Provider is deleted, THE System SHALL answer HTTP 403 to later inbound and status Webhooks that address it, so replies and delivery reports that arrive through it are not recorded or applied.

### Requirement 7: Adapters

**User Story:** As a developer, I want one adapter per provider behind a common contract, so that provider differences stay out of the messaging logic.

#### Acceptance Criteria

1. THE System SHALL provide Adapters for Virtual, Twilio, Vonage, Infobip and Telnyx in `backend/app/integrations/multi_providers/` (`base.py`, `registry.py`, `http.py`, `signature.py`, `virtual.py`, `twilio.py`, `vonage.py`, `infobip.py`, `telnyx.py`), with a shared base contract and a registry that resolves an Adapter from a Provider_Type.
2. THE Adapter SHALL convert between the Neutral_Payload and the provider payload for outbound messages, inbound messages and delivery reports.
3. THE Adapter SHALL verify Webhook authenticity using the credentials of the Provider addressed: Twilio with `X-Twilio-Signature` (HMAC-SHA1) over the URL built from PUBLIC_BASE_URL, Vonage with the `sig` signature when a signature secret is stored and with the Webhook_Token otherwise, Telnyx with Ed25519 using the account public key, and Infobip with the Webhook_Token in the Webhook URL, because Infobip signs neither webhook.
4. THE System SHALL remove `backend/app/integrations/sms/` and `SMS_GATEWAY`, and update `workers/sms_tasks.py`, the messaging service, `kit_service`, `kit_router` and the Test Kit to use the registry.
5. THE System SHALL include tests for Twilio against live-compatible fixtures, and contract tests for Vonage, Infobip and Telnyx using fixtures from documented payloads.
6. THE Virtual Adapter SHALL verify Webhooks with the HMAC-SHA256 of the raw body, sent in the `X-Kiola-Signature` header, and SHALL reject the request when the secret or the header is blank.

### Requirement 8: Sending through the preferred provider

**User Story:** As an Institution_Admin, I want broadcasts and replies sent through my preferred provider, so that messages leave from my own number.

#### Acceptance Criteria

1. WHEN a broadcast or a conversation reply is created, THE System SHALL save the messages as PENDING and dispatch the Worker task after the transaction commits.
2. WHEN the Worker sends a message, THE Worker SHALL resolve the Preferred_Provider of the institution at send time, so that a change of preferred provider between commit and send routes the message through the new provider.
3. THE Worker SHALL decrypt the credentials, call the Adapter and mark each message as sent, delivered or failed.
4. THE Worker SHALL process pending messages in chunks of 10 using `SKIP LOCKED` and load providers and institutions without per-message queries.
5. IF the credentials are missing or invalid, or the provider rejects the message, THEN THE Worker SHALL mark the message FAILED with a sanitised error that contains no credential values and at most 255 characters.
6. THE Worker SHALL send the group sender address only through the Virtual Adapter, and a real provider SHALL use the sender configured in its own credentials.
7. THE Worker SHALL pass each real provider the absolute status Webhook URL, or none when PUBLIC_BASE_URL is unset.
8. IF PROVIDER_ENCRYPTION_KEY is missing or invalid, THEN THE Worker SHALL fail only the messages of real providers and SHALL continue to send Virtual messages.

### Requirement 9: Webhook routes

**User Story:** As an Institution_Admin, I want a dedicated webhook URL per provider configuration, so that replies from citizens reach only my institution.

#### Acceptance Criteria

1. THE System SHALL expose `POST /webhooks/sms/{provider_type}/{provider_id}/inbound` and `POST /webhooks/sms/{provider_type}/{provider_id}/status` outside `/api/v1`, without JWT, with `local` set to `sms_inbound` and `sms_status`.
2. THE System SHALL expose `POST /webhooks/sms/virtual/{institution_id}/inbound`, verified with HMAC-SHA256 using `SMS_WEBHOOK_SIGNING_SECRET`, and SHALL match it before the generic routes.
3. THE System SHALL remove the generic `/webhooks/sms/inbound` route, which then answers HTTP 404.
4. IF Webhook authenticity verification fails, or the provider id is malformed, unknown or no longer exists because the Provider was removed, or the type differs from the type of the Provider, THEN THE System SHALL return HTTP 403 with "Forbidden." and read nothing else, so the routes do not reveal which ids exist.
5. WHEN a Webhook is accepted, THE System SHALL answer HTTP 200 in the format the provider expects: an empty TwiML document for Twilio, whatever the outcome, and the Envelope for Vonage, Infobip and Telnyx.
6. WHEN a Webhook delivers a provider message id that was already processed, THE System SHALL return success without creating a second message.
7. IF an expected resolution error occurs, THEN THE System SHALL answer HTTP 200 with `success: false` (an empty TwiML document for Twilio).
8. IF an unexpected error occurs, THEN THE System SHALL answer HTTP 500 with only the exception class name.
9. WHEN a status Webhook is accepted, THE System SHALL update the delivery state through `apply_delivery_report`, which moves a message only forward.
10. THE System SHALL scope each Webhook to the institution of the Provider in the URL, so that data of another institution is never read or changed, including by `apply_delivery_report`.
11. WHEN a Webhook carries an event the route does not handle, THE System SHALL acknowledge it with HTTP 200 and store nothing.
12. THE System SHALL accept an inbound Webhook from any Provider registered by the institution identified in the URL, whether or not it is the Preferred_Provider, provided that the authenticity check passes, so that changing the Preferred_Provider never causes a reply to be lost.

### Requirement 10: Reply resolution

**User Story:** As a citizen, I want my reply to reach the right campaign conversation, so that I get a relevant answer.

#### Acceptance Criteria

1. THE `record_inbound_message` function SHALL receive an `institution_id` and confine resolution to that institution.
2. WHEN an inbound message arrives through the Virtual_Provider route (`/webhooks/sms/virtual/{institution_id}/inbound`), THE System SHALL resolve it by the sender phone and the destination address, matching the destination address to a group of the institution by `Group.sender_address`, which is globally unique and used by Virtual only, and SHALL create the conversation for an active member when it does not exist.
3. WHEN an inbound message arrives through a real provider (Twilio, Vonage, Infobip or Telnyx), THE System SHALL resolve the conversation as the most recent outbound message to the sender's phone within the institution, ordered by (created_at, id), whatever its status and whichever provider sent it.
4. IF no outbound message to the sender's phone exists within the institution, or the destination address of a Virtual reply matches no group, THEN THE System SHALL return an expected resolution error.
5. THE System SHALL route a real-provider reply by the sender's phone only, so one real number cannot distinguish two groups of the same institution; this limitation is accepted and documented in the design.
6. THE resolution mode of Criteria 2 and 3 SHALL depend on the provider type that received the message, not on the Preferred_Provider, and THE System SHALL NOT compare the provider that received an inbound message with the Preferred_Provider.
7. THE System SHALL record an inbound message that arrives through a registered provider that is not the Preferred_Provider, including a reply to a message sent before the preference changed, in the same way as one that arrives through the Preferred_Provider.

### Requirement 11: Providers page

**User Story:** As an Institution_Admin, I want a Providers page in the dashboard, so that I can register, review and choose providers.

#### Acceptance Criteria

1. THE System SHALL show the menu item "Providers" only for role `admin`, with sub-links "Adicionar" (`/dashboard/providers/list?action=add`) and "Listar" (`/dashboard/providers/list`).
2. THE page SHALL list Providers with `components/common/ListItems.tsx`, including the Virtual_Provider shown as "Virtual (teste)" and marked as preferred by default.
3. THE page SHALL show the buttons Remover, Selecionar and Editar for a Provider that is not preferred, only Editar for the Preferred_Provider, and no buttons for the Virtual_Provider.
4. WHEN the user opens the add or edit dialog `ProviderDetails`, THE page SHALL build the form from the types endpoint, mask secret fields, and, once the Provider exists, show the inbound and status Webhook URLs returned by the backend, each with a copy button.
5. WHEN an action succeeds or fails, THE page SHALL show the backend message in a `Snackbar`.
6. THE page SHALL use the components in `frontend/src/components/common`, the font tokens in `globals.css` and Portuguese interface text.
7. THE System SHALL reach the backend through its own Next.js route handler `frontend/src/app/api/providers/[[...path]]/route.ts`, not through the messaging proxy, because the messaging proxy forwards every path under `/messaging/` and adding `providers` to its `ALLOWED_ROOTS` would call a route that does not exist. THE route handler SHALL allow only the first segments `types`, `virtual` or a UUID, the second segment `select`, the methods `GET`, `POST`, `PATCH` and `DELETE`, and the query keys `page` and `page_size`, and SHALL NOT expose the Webhooks.

### Requirement 12: Test Kit and data consistency

**User Story:** As a demo presenter, I want the Test Kit to keep working end to end through the Virtual provider, so that the product can be demonstrated without a real SMS account.

#### Acceptance Criteria

1. WHEN the Test Kit device sends a reply, THE System SHALL call the Virtual inbound Webhook in-process for the institution of the user. The Test Kit endpoints (`/api/v1/messaging/test-kit/ensure`, `devices/{id}` and `devices/{id}/reply`) and the "Testar" menu link SHALL stay available to the role `admin` only.
2. WHILE the Preferred_Provider is the Virtual_Provider, THE System SHALL deliver outbound messages to the Test Kit device through the Virtual Adapter.
3. THE System SHALL perform each flow in this specification without N+1 queries.
4. THE System SHALL replace the old logic entirely, without a compatibility layer for `SMS_GATEWAY` or the generic inbound route.
5. THE System SHALL record a Test Kit device reply through the Virtual inbound Webhook whichever provider is preferred, because the Virtual_Provider is always registered.
