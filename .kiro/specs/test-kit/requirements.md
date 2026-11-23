# Requirements Document

## Introduction

Kiola sends and receives SMS through a provider-neutral gateway shell. This feature adds a Virtual Gateway and a Test Kit of virtual phones, so that the full two-way SMS flow (broadcast, reply, operator answer) can be demonstrated without any real provider. Outbound messages are sent by a Celery task. Inbound messages arrive through a signed, gateway-neutral webhook. Replies are matched to a group by the pair (sender number, recipient number), because real gateways cannot echo a group identifier on inbound SMS.

## Glossary

- **Gateway**: the `SmsGateway` interface in `backend/app/integrations/sms/base.py`, with `send(to, from_, body, group_id)` returning a `SendResult` (`message_id`, `delivered`).
- **Virtual_Gateway**: the Gateway implementation in `backend/app/integrations/sms/virtual.py` that accepts every message and delivers it immediately.
- **Sender address**: the E.164 number stored in `groups.sender_address`, used as `from_` on outbound SMS and as `to` on inbound SMS. It is globally unique and taken from the fictitious `+9991` range.
- **Inbound webhook**: `POST /webhooks/sms/inbound`, with JSON body `{from, to, body, message_id}`.
- **Signature**: the hex HMAC-SHA256 of the raw request body, computed with `SMS_WEBHOOK_SIGNING_SECRET` and sent in the `X-Kiola-Signature` header.
- **Test Kit**: the per-institution set of fictitious data: group "Group Test 1" with contacts "Test 1", "Test 2" and "Test 3", and group "Group Test 2" with contact "Test 1" only.
- **Device**: a virtual phone identified by `001`, `002` or `003`, bound to the contact "Test 1", "Test 2" or "Test 3" respectively.
- **Thread**: the messages of one conversation (contact and group) as seen on a Device, labelled by group name and sender address.
- **Envelope**: the response shape `{success, message, local}`, extended with `data` where a payload is returned.
- **Messages view**: the operator component `frontend/src/components/groups/Messages.tsx`.
- **Phones component**: `frontend/src/components/TestKit/Phones.tsx`.

## Requirements

### Requirement 1: Gateway shell and Virtual Gateway

**User Story:** As a developer, I want a provider-neutral gateway interface with a virtual implementation, so that the product works end to end without a real SMS provider.

#### Acceptance Criteria

1. THE Gateway SHALL expose `send(to, from_, body, group_id)` returning a `SendResult` with the gateway message id and a `delivered` flag, and SHALL raise `GatewayError` on failure. The `group_id` SHALL be internal metadata only and SHALL NOT be sent on the wire.
2. WHEN the Virtual_Gateway sends a message THEN the Virtual_Gateway SHALL accept it, return `delivered` true and return a message id made of `VG` followed by 32 lowercase hexadecimal characters.
3. THE gateway factory SHALL select the implementation from the `SMS_GATEWAY` setting (an unset setting meaning `virtual`), and SHALL support only the value `virtual`.
4. IF `SMS_GATEWAY` holds an unsupported value THEN the factory SHALL raise `GatewayConfigurationError` naming the value.
5. THE `backend/.env.example` file SHALL define `SMS_GATEWAY=virtual` and `SMS_WEBHOOK_SIGNING_SECRET=dev-signing-secret`, and SHALL contain no variable of a specific SMS provider.
6. THE backend code comments and docstrings SHALL refer to the "gateway" and SHALL contain no provider-specific wording.

### Requirement 2: Outbound sending

**User Story:** As an operator, I want queued messages to be sent by a background task, so that broadcasts and replies reach recipients without blocking the request.

#### Acceptance Criteria

1. WHEN `create_broadcast` or `reply_to_conversation` has committed THEN the system SHALL dispatch the Celery task in `backend/app/workers/sms_tasks.py` for the new messages, and IF the dispatch fails THEN the system SHALL log the failure, leave the messages `PENDING` and still return success.
2. THE task SHALL process pending outbound messages in chunks of 10, selecting them with `FOR UPDATE SKIP LOCKED`.
3. THE task SHALL load each message with its conversation, contact and group in one joined query, and SHALL update the counters of each chunk in batch, reusing `_COUNTER_CONTRIBUTION`.
4. WHEN the Gateway accepts a message THEN the task SHALL store the gateway message id and SHALL mark the message `DELIVERED` when `SendResult.delivered` is true, and `SENT` otherwise. Messages sent by the Virtual_Gateway SHALL therefore end `DELIVERED`.
5. IF the contact is inactive or opted out THEN the task SHALL NOT call the Gateway and SHALL mark the message `FAILED` with the error "Contact is inactive or has opted out.".
6. IF the Gateway raises `GatewayError` THEN the task SHALL mark the message `FAILED` with the error text (at most 255 characters) and continue with the remaining messages.
7. THE task SHALL use the sender address of the message's group as `from_`, or `None` when the group has none.
8. IF the gateway configuration is invalid THEN the task SHALL log the error and leave the messages `PENDING`.

### Requirement 3: Group sender address

**User Story:** As a platform owner, I want each group to have its own sender number, so that a reply identifies its group even when a contact belongs to several groups.

#### Acceptance Criteria

1. THE `groups` table SHALL have a nullable `sender_address` column of type `String(16)`, unique across all institutions (`uq_groups_sender_address`), so that several groups without a sender address can coexist.
2. THE system SHALL add the column, its constraints and the sequence `group_sender_address_seq` through a new Alembic migration that follows `f6c3d8b2a115_drop_contacts_language`, and its downgrade SHALL remove them all.
3. THE `groups` table SHALL reject a sender address that is not a valid E.164 number (`ck_groups_sender_address_e164`), and `validate_sender_address` SHALL raise `InvalidInputError` for it.
4. THE system SHALL allocate a sender address from `group_sender_address_seq`, formatted as `+9991` followed by the sequence number in 7 digits, so that two allocations never return the same address and never overlap the Test Kit contact phones (`+9990` range).

### Requirement 4: Inbound webhook

**User Story:** As a gateway operator, I want a signed webhook that records citizen replies, so that any gateway can deliver inbound SMS to Kiola.

#### Acceptance Criteria

1. THE Inbound webhook SHALL be served outside `/api/v1` and SHALL require no JWT.
2. IF the `X-Kiola-Signature` header is missing, blank or does not match the raw body, or `SMS_WEBHOOK_SIGNING_SECRET` is blank, THEN the Inbound webhook SHALL answer 403 and store nothing.
3. WHEN a message with an already recorded `message_id` arrives THEN the Inbound webhook SHALL answer 200 with `success: true` and "Message already recorded.", SHALL NOT create a second message, and SHALL NOT change `last_message_at` or the opt-out state.
4. IF the body is malformed, a field is missing or blank, or the request cannot be resolved to a group, contact or conversation THEN the Inbound webhook SHALL answer 200 with `success: false` in the Envelope and store nothing, so that the gateway does not retry.
5. IF an unexpected error occurs THEN the Inbound webhook SHALL answer 500 with the Envelope message "Something went wrong: <ExceptionClassName>", and SHALL log the full error.
6. THE Inbound webhook responses SHALL NOT contain data of any institution other than the resolved one.
7. WHEN a recorded body, ignoring case, surrounding whitespace and trailing punctuation, is `stop`, `stopall` or `unsubscribe` THEN the system SHALL opt the contact out, and any other body SHALL leave the opt-out state unchanged.

### Requirement 5: Reply resolution

**User Story:** As an operator, I want a reply to land in the right conversation, so that contacts in two groups are never mixed up.

#### Acceptance Criteria

1. WHEN `to` matches the sender address of a group THEN `record_inbound_message` SHALL find the contact of that group's institution whose phone equals `from`, and the conversation of that contact and group, and SHALL create the conversation only when the contact is an active member of the group.
2. IF `to` matches no sender address THEN `record_inbound_message` SHALL fall back to the conversation of the outbound message with the greatest `(created_at, id)` sent to a contact whose phone equals `from`.
3. THE fallback SHALL be documented as ambiguous when the same phone belongs to contacts of several institutions or groups, because the latest outbound message wins, whereas the sender address rule names exactly one group.
4. THE inbound `group_id` SHALL be absent from the webhook body and from every inbound code path.
5. THE resolution SHALL run in a constant number of queries, independent of the number of groups and contacts.
6. THE system SHALL NOT resolve a reply through group membership alone, and SHALL NOT create a conversation for a contact who is not an active member of the group.
7. IF neither rule resolves the request THEN `record_inbound_message` SHALL raise `NoConversationForPhoneError` and store nothing.

### Requirement 6: Test Kit seed

**User Story:** As an institution member, I want a ready-made set of test groups and contacts, so that I can demonstrate the flow in minutes.

#### Acceptance Criteria

1. THE `ensure_test_kit(db, institution_id, user_id)` function SHALL create the Test Kit for one institution and SHALL be idempotent.
2. THE Test Kit SHALL contain "Group Test 1" with contacts "Test 1", "Test 2" and "Test 3" using fictitious phones `+99900000001` to `+99900000003`, and "Group Test 2" with contact "Test 1" only.
3. THE Test Kit SHALL give each group its own sender address, allocated only when the group has none and never changed afterwards, and IF an adopted group stores an address that is not E.164 THEN `ensure_test_kit` SHALL raise `InvalidInputError`.
4. WHEN a group or contact with the same name (case-insensitive) already exists in the institution THEN `ensure_test_kit` SHALL adopt it and SHALL NOT create a duplicate. An adopted group SHALL be set `ACTIVE`. An adopted contact SHALL be set active, SHALL have its opt-out cleared and a blank name filled, and a contact with the kit phone SHALL be preferred over one with the kit name only.
5. THE Test Kit SHALL belong to one institution, and identical fictitious phones in different institutions SHALL NOT collide.
6. WHEN `backend/scripts/create_test_kit.py` runs with an institution id THEN the script SHALL create the Test Kit for that institution, using its oldest active member as `created_by`.
7. WHEN the script runs without an argument THEN the script SHALL create the Test Kit in every institution, using the oldest active member of each as `created_by`, SHALL skip institutions without an active member, SHALL continue after a failure, and SHALL exit with code 1 if any institution failed.
8. THE script SHALL follow the conventions of `backend/scripts/seed_super_admin.py`.
9. THE Test Kit SHALL hold the four memberships as active members and SHALL NOT change other members of the groups.
10. WHEN concurrent calls prepare the same institution THEN `ensure_test_kit` SHALL serialise them, SHALL retry once after a uniqueness conflict, and IF the retry fails THEN SHALL raise `TestKitError`.

### Requirement 7: Virtual phone endpoints

**User Story:** As an institution administrator, I want API endpoints for the virtual phones, so that the frontend can show and use them.

#### Acceptance Criteria

1. WHEN `POST /api/v1/messaging/test-kit/ensure` is called by an administrator THEN the system SHALL ensure the Test Kit and SHALL return the "Group Test 1" id, the "Group Test 2" id and the Devices in the Envelope with `local: test_kit_ensure`.
2. WHEN `GET /api/v1/messaging/test-kit/devices/{device_id}` is called by an administrator THEN the system SHALL return the Threads of that Device with the group name, sender address and the latest 50 messages, using a single joined query and `local: test_kit_device`. A Thread SHALL contain inbound messages and outbound messages in `DELIVERED` only, and groups without a sender address SHALL be skipped.
3. WHEN `POST /api/v1/messaging/test-kit/devices/{device_id}/reply` is called with `{sender_address, body}` THEN the system SHALL build an inbound webhook request from the Device phone to the sender address with a message id of `VG` and 32 hexadecimal characters, sign it, call the Inbound webhook in-process with `httpx.AsyncClient` and `ASGITransport(app)`, verify that the message landed in the conversation of the Device contact and that group, and return the recorded message with `local: test_kit_reply`.
4. IF `device_id` is not `001`, `002` or `003` THEN the system SHALL return `success: false` in the Envelope before running any query.
5. THE endpoints SHALL be restricted to the institution role `admin` with `Security.permission("admin")` on the Test Kit router, SHALL authenticate the caller with `get_member_identity` and SHALL return only data of the caller's institution.
6. IF the reply body is blank, the sender address is unknown or belongs to another institution (with the same "Unknown sender address." message), `SMS_WEBHOOK_SIGNING_SECRET` is blank, or the webhook does not record the message, THEN the system SHALL return `success: false` in the Envelope and create nothing.
7. IF a user without the role `admin` (such as an operator), or a request without a token, calls a Test Kit endpoint THEN the system SHALL answer HTTP 401 with `local: "permission"` and run no Test Kit query. The seed script (`create_test_kit.py`) is not affected.

### Requirement 8: Messages menu and Test page

**User Story:** As an institution administrator, I want a Test page with the operator view and virtual phones side by side, so that I can see a message travel in both directions.

#### Acceptance Criteria

1. THE `Mensagens` menu item in `frontend/src/helpers/menuItems.ts` SHALL be a group with the sub-links, in this order, "Ver mensagens" (`/dashboard/messages`), "Listar grupos" (`/dashboard/groups/list`), "Criar grupo" (`/dashboard/groups/create`) and "Testar" (`/dashboard/messages/test`), and the menu SHALL have no separate top-level `Grupos` item.
2. WHEN the Test page opens THEN the page SHALL call the ensure endpoint, SHALL show the Messages view for "Group Test 1" on the left once it succeeds, and IF it fails THEN the page SHALL show the error message with a "Tentar novamente" button.
3. WHERE the viewport is at least the `xl` breakpoint, THE page SHALL show the operator view and the phones side by side, and below `xl` SHALL place the phones grid under the operator view.
4. THE page SHALL offer a selector to switch the operator view between "Group Test 1" and "Group Test 2".
5. THE Next.js proxy `ALLOWED_ROOTS` SHALL include `test-kit`, and the Inbound webhook SHALL NOT be exposed through the proxy.
6. THE Messages view snackbar text SHALL be "Mensagem enviada ao grupo.", replacing "Mensagem registada. O envio por SMS será feito em breve.".
7. THE menu SHALL show the "Testar" sub-link only to the role `admin`, and the other sub-links of `Mensagens` SHALL stay available to the role `operator`.

### Requirement 9: Virtual phones component

**User Story:** As a presenter, I want up to three realistic phones, so that I can show replies from different citizens.

#### Acceptance Criteria

1. THE Phones component SHALL render each phone with a phone frame, one Thread per sender address, and a composer that replies on the selected Thread.
2. WHILE a phone is open, THE component SHALL poll the device endpoint every 3 seconds for new messages, SHALL skip a poll while the previous call is pending or the browser tab is hidden, and SHALL keep the selected Thread across polls.
3. WHEN a phone has no messages THEN the component SHALL show an empty message screen ("Sem mensagens").
4. THE first phone SHALL have an "Abrir outro" button that opens phone 2 while it is closed, phone 2 SHALL have one that opens phone 3 while it is closed, and phone 3 SHALL have no such button.
5. WHEN a reply is sent THEN the reply SHALL appear in `Mensagens > Ver mensagens` under the contact names "Test 1", "Test 2" or "Test 3".
6. THE Messages view, the chat list and the conversation view SHALL poll for new data every 3 seconds without a loading indicator, without losing the text being typed and without moving the scroll position.
7. THE components SHALL use `frontend/src/components/common` and the font tokens of `frontend/src/app/globals.css`.
8. THE Phones component SHALL arrange the phones in a grid of one column below the `md` breakpoint, with the phones stacked vertically, and of two columns from `md`, with phones 1 and 2 on the first row and phone 3 on the second row.

### Requirement 10: Constraints

**User Story:** As a maintainer, I want the feature to be safe and efficient, so that it can ship in a multi-tenant product.

#### Acceptance Criteria

1. THE backend endpoints returning an outcome SHALL use the Envelope.
2. THE implementation SHALL use joins, eager loading or batching so that no query runs per row.
3. THE implementation SHALL replace the previous inbound logic (phone-only lookup and membership fallback) without backward compatibility.
4. THE specification and code comments SHALL be written in English with UK spelling.
