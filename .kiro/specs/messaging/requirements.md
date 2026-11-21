# Requirements Document

## Introduction

The messaging module (`backend/app/modules/messaging/`) lets an institution organise citizens into groups, send broadcasts to a group and keep every citizen reply in a conversation thread. A Conversation holds many Messages and exists once per contact and group. Its status (`solved` or `unsolved`) tells operators which conversations need attention. The data model already carries the fields that the later AI/LLM and Africa's Talking integrations need. Those integrations, the documents module and the frontend pages are out of scope.

## Glossary

- **Member**: a user with an `active` `InstitutionMembership` whose role is `admin` or `operator`. Both roles have the same rights in this module.
- **Group**: a named set of contacts owned by one institution. Status is `active` or `inactive`.
- **Contact**: a citizen identified by a phone number in E.164 format. Unique per institution.
- **GroupMember**: the association between a Group and a Contact. Status is `active` or `inactive`.
- **Conversation**: the thread between one Contact and one Group. Unique on `(contact_id, group_id)`.
- **Conversation status**: `solved` or `unsolved`. A new Conversation starts as `solved`.
- **Message**: one inbound or outbound SMS inside a Conversation.
- **Direction**: `inbound` (from the contact) or `outbound` (to the contact).
- **Sender type**: `contact`, `person` (an operator or admin) or `ai`.
- **Broadcast**: one send of a message body to a Group. Each recipient gets one outbound Message linked to the Broadcast.
- **Delivery status**: `pending`, `sent`, `delivered` or `failed`, updated from Africa's Talking delivery reports.
- **Opt-out**: a contact's STOP request. It applies to the whole institution.
- **Envelope**: the response shape `{success, message, local}`, extended with `data`.

## Requirements

### Requirement 1: Tenant isolation and access

**User Story:** As an institution, I want my messaging data to be invisible to other institutions, so that citizen data stays private.

#### Acceptance Criteria

1. THE system SHALL filter every messaging query by the `institution_id` of the caller's membership.
2. THE messaging routes SHALL require a Member of the institution.
3. WHEN an id does not exist or belongs to another institution THEN the system SHALL return "<Entity> not found!" with `success: false`, where `<Entity>` is Group, Contact, Conversation or Broadcast.
4. WHEN an id is not a valid UUID THEN the system SHALL return the same "not found" message.
5. THE system SHALL return business outcomes in the Envelope, using `local` values such as `group_create`, `contact_create`, `broadcast_create` and `conversation_status`.
6. THE list routes SHALL be paginated as described in the `pagination` spec, using `app/core/pagination.py`.

### Requirement 2: Groups

**User Story:** As a Member, I want to create and manage several groups, so that I can reach different audiences.

#### Acceptance Criteria

1. WHEN `POST /messaging/groups` is called with a name THEN the system SHALL create an `active` Group with `institution_id` and `created_by` taken from the caller and return it in `data`.
2. THE system SHALL allow a Member to create any number of Groups.
3. IF a Group with the same name (case-insensitive) already exists in the institution THEN the system SHALL return `success: false` and create nothing.
4. WHEN `GET /messaging/groups` is called THEN the system SHALL return a page of Groups ordered by name, each with an active member count, loaded without a query per group.
5. WHEN the query parameter `status` is given THEN the system SHALL return only Groups with that status.
6. WHEN `PATCH /messaging/groups/{id}` is called THEN the system SHALL update the name and description.
7. WHEN `PATCH /messaging/groups/{id}/deactivate` is called on an `active` Group THEN the system SHALL set the status to `inactive`.
8. WHEN `PATCH /messaging/groups/{id}/reactivate` is called on an `inactive` Group THEN the system SHALL set the status to `active`.
9. IF the status transition is not allowed THEN the system SHALL return `success: false` and change nothing.
10. THE system SHALL provide no route that deletes a Group.

### Requirement 3: Contacts

**User Story:** As a Member, I want to register citizens as contacts, so that I can message them.

#### Acceptance Criteria

1. WHEN `POST /messaging/contacts` is called with a phone number THEN the system SHALL create an `active` Contact with `institution_id` and `created_by` taken from the caller.
2. THE system SHALL store the phone number in E.164 format (a leading `+`, then 8 to 15 digits).
3. IF the phone number is not valid E.164 THEN the system SHALL return `success: false` and create nothing.
4. IF a Contact with the same phone already exists in the institution THEN the system SHALL return `success: false` and create nothing.
5. THE Contact SHALL hold `phone`, `full_name`, `notes`, `is_active`, `opted_out_at` and `created_by`.
6. WHEN `GET /messaging/contacts` is called THEN the system SHALL return a page of Contacts ordered by name, filtered by the optional `group_id`, `is_active` and `search` (name or phone) parameters.
7. WHEN `PATCH /messaging/contacts/{id}` is called THEN the system SHALL update `full_name`, `notes`, `is_active` and, to clear an opt-out, `opted_out_at` set to null.
8. WHEN a contact opts out THEN the system SHALL set `opted_out_at` on the Contact, which applies to every Group of the institution.

### Requirement 4: Group members

**User Story:** As a Member, I want to add and remove contacts in a group, so that broadcasts reach the right people.

#### Acceptance Criteria

1. WHEN `POST /messaging/groups/{id}/members` is called with contact ids THEN the system SHALL create an `active` GroupMember for each Contact of the same institution in one batch.
2. IF a Contact already belongs to the Group THEN the system SHALL keep the existing GroupMember and, when it is `inactive`, set it back to `active`.
3. IF a contact id belongs to another institution or does not exist THEN the system SHALL return `success: false` and add no member.
4. IF the Group is `inactive` THEN the system SHALL reject adding members with `success: false`.
5. THE GroupMember SHALL hold `group_id`, `contact_id`, `is_active` and `joined_at`, and SHALL be unique on `(group_id, contact_id)`.
6. WHEN `DELETE /messaging/groups/{id}/members/{contact_id}` is called THEN the system SHALL set the GroupMember to `inactive` and keep its Conversation.
7. WHEN `GET /messaging/groups/{id}/members` is called THEN the system SHALL return a page of the Group's Contacts with their membership status, loaded in one query.

### Requirement 5: Conversation model

**User Story:** As a developer of the AI integration, I want each conversation to carry its institution and group, so that retrieval is restricted to the right documents.

#### Acceptance Criteria

1. THE Conversation SHALL hold `contact_id`, `group_id`, `institution_id`, `status`, `assigned_user_id` (optional), `last_message_at` and timestamps.
2. THE Conversation SHALL be unique on `(contact_id, group_id)`.
3. WHEN the first Message for a Contact and Group is recorded THEN the system SHALL create the Conversation, or reuse the existing one when it already exists.
4. WHEN a Message is added THEN the system SHALL set `last_message_at` of the Conversation to the `created_at` of that Message.
5. THE system SHALL reject a Conversation whose Contact, Group and `institution_id` do not belong to the same institution.

### Requirement 6: Messages

**User Story:** As an operator, I want every sent and received SMS stored with its sender, so that I can read the whole history.

#### Acceptance Criteria

1. THE Message SHALL hold `conversation_id`, `direction`, `sender_type`, `sender_user_id`, `body`, `broadcast_id`, `provider_message_id`, `delivery_status`, `error` and `created_at`.
2. THE system SHALL store `sender_user_id` as null when `sender_type` is `contact` or `ai`.
3. THE system SHALL require `sender_user_id` when `sender_type` is `person`.
4. THE system SHALL set `sender_type` to `contact` for every `inbound` Message.
5. THE message response schema SHALL derive `sender_name` as the sender user's `full_name` for `person`, "Kiola" for `ai`, and the Contact's `full_name` (or phone when no name exists) for `contact`.
6. THE system SHALL NOT store `sender_name` in the database.

### Requirement 7: Broadcasts

**User Story:** As a Member, I want to send one message to a whole group, so that I can announce information to every member.

#### Acceptance Criteria

1. WHEN `POST /messaging/broadcasts` is called with `group_id` and `body` THEN the system SHALL create a Broadcast with `institution_id`, `sent_by` and timestamps.
2. THE system SHALL create, in one batch, one outbound Message with `sender_type` `person`, the `broadcast_id` and `delivery_status` `pending` for each `active` GroupMember whose Contact is `active` and not opted out.
3. THE system SHALL create any missing Conversation for those Contacts in the same batch.
4. THE Broadcast SHALL hold `recipient_count`, `sent_count`, `delivered_count` and `failed_count`, with `recipient_count` set to the number of Messages created.
5. IF the Group is `inactive` THEN the system SHALL return `success: false` and create nothing.
6. IF the Group has no eligible recipient THEN the system SHALL return `success: false` and create nothing.
7. THE system SHALL create the Broadcast and its Messages in one transaction and roll back on failure.
8. WHEN a delivery report with a `provider_message_id` is applied THEN the system SHALL update `delivery_status` and `error` of the matching Message and the counters of its Broadcast.
9. WHEN `GET /messaging/broadcasts` is called THEN the system SHALL return a page of Broadcasts ordered by `created_at` descending, each with the Group name and sender name, loaded in one query.
10. WHEN `GET /messaging/broadcasts/{id}` is called THEN the system SHALL return the Broadcast with a page of its recipient Messages and their delivery fields.

### Requirement 8: Inbound messages

**User Story:** As a citizen, I want my reply to reach the right institution and group, so that the answer fits my question.

#### Acceptance Criteria

1. WHEN an inbound SMS from a phone number is recorded THEN the system SHALL link it to the Conversation of the Group of the most recent outbound Message sent to that number.
2. IF no outbound Message exists for that number THEN the system SHALL use the Group of the most recent `active` GroupMember of that number.
3. IF neither exists THEN the system SHALL return `success: false` and store nothing.
4. THE system SHALL store the inbound SMS as a Message with `direction` `inbound` and `sender_type` `contact`, and SHALL leave the Conversation status unchanged.
5. WHEN the inbound body is a STOP request THEN the system SHALL apply the opt-out of Requirement 3.
6. THE system SHALL resolve the Conversation with a fixed number of queries, whatever the number of Messages of the phone number.

### Requirement 9: Conversation status and listing

**User Story:** As an operator, I want to see the unsolved conversations and read each in full, so that I can answer the citizens who need a person.

#### Acceptance Criteria

1. WHEN `GET /messaging/conversations` is called THEN the system SHALL return a page of Conversations ordered by `last_message_at` descending, each with the Contact, Group name and last Message preview, loaded in one query.
2. WHEN the query parameter `status` is given THEN the system SHALL return only Conversations with that status.
3. WHEN the query parameters `group_id` or `assigned_user_id` are given THEN the system SHALL filter by them.
4. WHEN `GET /messaging/conversations/{id}` is called THEN the system SHALL return the Conversation with all its Messages ordered by `created_at`, each with its sender user, loaded in one query.
5. WHEN `PATCH /messaging/conversations/{id}/status` is called by a Member THEN the system SHALL set the status to the given value.
6. WHEN the AI escalates a question to an operator THEN the system SHALL set the Conversation status to `unsolved`.
7. WHEN the AI answers that the question was already forwarded THEN the system SHALL leave the Conversation status unchanged.
8. WHEN the AI resolves the question THEN the system SHALL set the Conversation status to `solved`.
9. WHEN `PATCH /messaging/conversations/{id}/assign` is called with the id of a Member of the same institution THEN the system SHALL set `assigned_user_id`, and with null THEN the system SHALL clear it.
10. THE status routes SHALL lock the row while changing it and SHALL roll back on failure.

### Requirement 10: Messages listing and operator reply

**User Story:** As an operator, I want to see received and sent messages and reply to a citizen, so that I can follow the dialogue.

#### Acceptance Criteria

1. WHEN `GET /messaging/messages` is called THEN the system SHALL return a page of Messages ordered by `created_at` descending, each with `sender_name`, loaded in one query.
2. WHEN the query parameter `direction` is `inbound` THEN the system SHALL return the received Messages, and WHEN it is `outbound` THEN the system SHALL return the sent Messages.
3. WHEN the query parameters `conversation_id` or `group_id` are given THEN the system SHALL filter by them.
4. WHEN `POST /messaging/conversations/{id}/messages` is called with a body THEN the system SHALL store an outbound Message with `sender_type` `person`, `sender_user_id` of the caller and `delivery_status` `pending`, and update `last_message_at`.
5. IF the Contact has opted out or is not `active` THEN the system SHALL reject the reply with `success: false`.

### Requirement 11: Persistence

**User Story:** As a developer, I want a migration with the right constraints and indexes, so that the queries stay fast.

#### Acceptance Criteria

1. THE module SHALL provide `enums.py`, `models.py`, `schemas.py`, `service.py` and `router.py`, and the router SHALL be registered in `app/api_router.py`.
2. THE migration SHALL create the tables `groups`, `contacts`, `group_members`, `conversations`, `messages` and `broadcasts`, with UUID primary keys and `institution_id` foreign keys where applicable.
3. THE migration SHALL store enums as VARCHAR, as the other modules do.
4. THE migration SHALL create a unique constraint on `contacts (institution_id, phone)` and on `group_members (group_id, contact_id)`.
5. THE migration SHALL create a unique constraint on `conversations (contact_id, group_id)` and an index on `conversations (institution_id, status, last_message_at)`.
6. THE migration SHALL create an index on `messages (conversation_id, created_at)` and an index on `messages (provider_message_id)`.
7. THE migration SHALL provide a working downgrade.

## Assumptions

- A new Conversation starts as `solved`; only the AI escalation or an operator makes it `unsolved`.
- Admins and operators have the same rights in this module.
- Opt-out is reversed only by a Member setting `opted_out_at` back to null through the contact update route. If the Member should not be able to do this, tell me and I will remove it.
- Sending SMS through Africa's Talking is out of scope: Broadcast and reply Messages stay `pending` until the integration updates them through the delivery-report operation of Requirement 7.8.
