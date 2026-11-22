# Requirements Document

## Introduction

This feature adds the dashboard screens that let an operator or admin manage groups, contacts, broadcasts and conversations on top of the existing messaging API (`/api/v1/messaging`). It also adds two small backend changes: a bulk contact creation route and a `group_id` filter on the broadcast list. Sending through Africa's Talking, the LLM and the documents module are out of scope. In this feature, "Enviar" only stores a message as `pending`.

Contacts are always created first (menu "Contactos"), and are added to a group afterwards by choosing existing contacts with a search.

## Glossary

- **Dashboard**: the Next.js frontend under `/dashboard`. UI labels are in Portuguese.
- **Member**: a logged-in user with the role `operator` or `admin`.
- **Messaging_API**: the existing FastAPI routes under `/api/v1/messaging`.
- **Group**, **Contact**, **Broadcast**, **Conversation**, **Message**, **Delivery status**: as defined in the `messaging` spec.
- **Unsolved / Solved**: the Conversation status values `unsolved` and `solved`.
- **Dialogo**: a new common modal component that shows a text and an "Ok" button.
- **Confirmation**: the existing common confirmation modal.
- **ListItems**: the existing common paginated list component, 20 items per page.
- **ContactPicker**: a modal that lists the institution's Contacts with a search and a "+" / "-" button per Contact.
- **Row result**: the outcome of one row of a bulk contact request: `created`, `duplicate` or `invalid`.

## Requirements

### Requirement 1: Menu

**User Story:** As a Member, I want clear menu entries for groups, contacts and messages, so that I can reach each screen quickly.

#### Acceptance Criteria

1. THE Dashboard SHALL show a "Contactos" menu item to operators and admins, next to "Grupos", with the sub-links "Adicionar", "Pesquisar" and "Listar".
2. THE Dashboard SHALL show "Mensagens" as a single link to `/dashboard/messages` to operators and admins.
3. THE Dashboard SHALL NOT show "Mensagens" to the role `admin_major`.

### Requirement 2: Group form

**User Story:** As a Member, I want to create and edit a group, so that I can organise my audiences.

#### Acceptance Criteria

1. WHEN a Member submits the group form without a group to edit, THE Dashboard SHALL create the Group with the entered name and description.
2. WHEN a Member opens the group form for an existing Group, THE Dashboard SHALL show the current name and description and label the submit button "Actualizar".
3. WHEN a Member submits the form for an existing Group, THE Dashboard SHALL update the name and description of that Group.
4. IF the Messaging_API rejects the submission, THEN THE Dashboard SHALL show the returned message next to the form.

### Requirement 3: Group list

**User Story:** As a Member, I want to list my groups and act on each, so that I can manage them in one place.

#### Acceptance Criteria

1. THE Dashboard SHALL list Groups with ListItems, 20 per page, with the buttons "Mensagens", "Contactos" and "Editar" on each item.
2. WHILE a Group is `active`, THE Dashboard SHALL show the button "Desativar" on that item.
3. WHILE a Group is `inactive`, THE Dashboard SHALL show the button "Ativar" on that item.
4. WHEN a Member selects "Desativar", THE Dashboard SHALL ask for confirmation with Confirmation and then deactivate the Group.
5. WHEN a Member selects "Ativar", THE Dashboard SHALL reactivate the Group.

### Requirement 4: Group messages

**User Story:** As a Member, I want to see what was sent to a group and send a new message, so that I can follow each broadcast.

#### Acceptance Criteria

1. THE Dashboard SHALL show the group name at the top of the group messages screen.
2. WHEN a Member selects the group name, THE Dashboard SHALL open Dialogo with the group description.
3. THE Dialogo SHALL close when the Member selects "Ok" or the backdrop.
4. THE Dashboard SHALL list the Broadcasts of the Group, newest first, each with the counts "Entregues" (`delivered_count`), "Pendentes" (`recipient_count` minus `delivered_count` minus `failed_count`) and "Falhadas" (`failed_count`).
5. WHEN a Member selects a Broadcast, THE Dashboard SHALL show the delivery status of each recipient.
6. WHEN a Member enters text and selects "Enviar", THE Dashboard SHALL create a Broadcast for the Group and show it in the list as pending.
7. IF the Group is `inactive` or has no eligible recipient, THEN THE Dashboard SHALL show the message returned by the Messaging_API.

### Requirement 5: Group contacts

**User Story:** As a Member, I want to manage the contacts of a group, so that broadcasts reach the right people.

#### Acceptance Criteria

1. THE Dashboard SHALL list the members of a Group with ListItems, 20 per page.
2. WHEN a Member selects "Adicionar", THE Dashboard SHALL open ContactPicker with the current active members already selected, and SHALL NOT offer to create contacts there.
3. WHEN a Member confirms ContactPicker with "Concluído", THE Dashboard SHALL add the newly selected Contacts to the Group and remove the unselected ones, and WHEN the Member closes it with "X", THE Dashboard SHALL discard the changes.
4. WHEN a Member selects "Remover" on a member, THE Dashboard SHALL deactivate the membership and keep the Conversation.
5. WHEN a contact is added or removed, THE Dashboard SHALL refresh the member list.

### Requirement 6: Add contacts

**User Story:** As a Member, I want to add several contacts at once, so that I can register a whole audience quickly.

#### Acceptance Criteria

1. THE AddContact dialog SHALL hold one or more rows, each with phone (required), name and notes, and SHALL let the Member add and remove rows, offering a new row only when the last row has a phone.
2. WHEN a Member submits the dialog, THE Dashboard SHALL send all rows in one request, without adding the Contacts to any Group.
3. THE Dashboard SHALL show the Row result of each row next to that row, so that valid rows are not blocked by invalid or duplicate rows.
4. IF the phone of a row is not in E.164 format, THEN THE Dashboard SHALL mark that row as invalid.
5. THE AddContact dialog SHALL have an "X" button that clears the form and closes it, going to `/dashboard`.
6. WHEN every filled row is `created`, THE Dashboard SHALL clear the form and close the dialog by itself, going to `/dashboard`.
7. IF a contact already exists, THEN THE Dashboard SHALL keep the dialog open and show the message "Contact already exists." on that row, where the Member can correct or remove it.

### Requirement 7: Contact search and list

**User Story:** As a Member, I want to find and browse contacts, so that I can check who is registered.

#### Acceptance Criteria

1. WHEN a Member enters a name or phone in SearchContacts, THE Dashboard SHALL show the matching Contacts in ListItems.
2. THE Dashboard SHALL list all Contacts with ListItems, 20 per page, ordered by name.
3. WHEN the Messaging_API returns no Contact, THE Dashboard SHALL show an empty-state message.

### Requirement 8: Conversation list

**User Story:** As an operator, I want to see which conversations need an answer, so that I can reply to the citizens who wait.

#### Acceptance Criteria

1. THE Dashboard SHALL list Conversations, newest first, with the contact name and phone as title and the group name plus the last-message preview as second line.
2. THE Dashboard SHALL offer the filter "Todas" and "Por resolver", where "Por resolver" requests `status=unsolved`.
3. THE Dashboard SHALL outline an Unsolved Conversation in red and a Solved Conversation in green, each with a text label.
4. WHEN a Member selects a Conversation, THE Dashboard SHALL open the chat for that Conversation.

### Requirement 9: Chat

**User Story:** As an operator, I want to read a conversation and reply, so that I can answer the citizen and close the case.

#### Acceptance Criteria

1. THE Dashboard SHALL show the Messages in time order, with the Group broadcast first, then contact replies titled with name and phone, then replies from an operator (with the operator name) or from the AI (with the name "Kiola").
2. WHEN a Member enters text and sends it, THE Dashboard SHALL create an outbound Message in the Conversation.
3. THE Dashboard SHALL show one grey tick for a `pending` or `sent` Message, two green ticks for a `delivered` Message and a red icon for a `failed` Message.
4. WHILE a Conversation is Unsolved, THE Dashboard SHALL show the button "Marcar como resolvida", and WHILE it is Solved, THE Dashboard SHALL show the button "Reabrir".
5. WHEN a Member selects the status button, THE Dashboard SHALL update the Conversation status.
6. IF the Contact has opted out or is not active, THEN THE Dashboard SHALL show the message returned by the Messaging_API.

### Requirement 10: Bulk contact creation

**User Story:** As a Member, I want one request to create many contacts, so that the operation is fast and consistent.

#### Acceptance Criteria

1. WHEN `POST /messaging/contacts/bulk` is called with rows and an optional `group_id`, THE Messaging_API SHALL create the valid Contacts in one batch and return a Row result for each row, in request order.
2. WHEN `group_id` is given, THE Messaging_API SHALL add every created Contact and every existing duplicate Contact to that Group in the same transaction.
3. IF `group_id` belongs to an `inactive` or unknown Group, THEN THE Messaging_API SHALL return `success: false` and create nothing.
4. IF a row has an invalid phone or repeats a phone already in the request or in the institution, THEN THE Messaging_API SHALL mark that row `invalid` or `duplicate` and continue with the other rows.
5. THE Messaging_API SHALL filter by the `institution_id` of the caller and SHALL return the Envelope with `local` `contact_bulk_create`.

### Requirement 11: Broadcast filter

**User Story:** As a Member, I want to list the broadcasts of one group, so that the group screen shows only its history.

#### Acceptance Criteria

1. WHEN `GET /messaging/broadcasts` is called with `group_id`, THE Messaging_API SHALL return only the Broadcasts of that Group, newest first.
2. IF `group_id` is not a valid UUID or belongs to another institution, THEN THE Messaging_API SHALL return the "Group not found!" message with `success: false`.

### Requirement 12: Contacts in the group form

**User Story:** As a Member, I want to choose the contacts of a group while I create or edit it, so that the group is ready to receive messages.

#### Acceptance Criteria

1. WHEN a group form submission succeeds without errors, THE Dashboard SHALL close the form, and the "Criar grupo" page SHALL go to `/dashboard`, like its "X" button.
2. THE group form SHALL offer the button "Adicionar contactos", which opens ContactPicker (20 per page, name or phone search).
3. THE ContactPicker SHALL show the button "+" on a Contact that is not selected and the button "-" on a selected one, and each click SHALL only change the selection, without calling the Messaging_API.
4. WHEN the Member submits the form, THE Dashboard SHALL save the group and then add the selected Contacts, and WHEN editing, SHALL also remove the Contacts that were unselected.
5. WHEN a group is edited, THE selection SHALL start with the current active members of the Group.
6. IF the group was saved but its contacts could not be updated, THEN THE Dashboard SHALL keep the form open, show the returned message and let the Member retry without creating the group again.

## Assumptions

- A duplicate phone in a bulk request is not an error; the bulk route still returns it as `duplicate` with its contact id, and adds it to the group when a `group_id` is sent (the Dashboard no longer sends one).
- The "Mensagens" list of a group shows the Broadcast counts only. The Dashboard does not show "lido", because SMS has no read receipts.
- "Pendentes" counts `pending` and `sent` recipients together.
- Operator names in the chat come from the existing `sender_name` field of the message response.
- Bulk requests are limited to 200 rows. Larger requests are rejected with `success: false`.
- Contacts have no language field.
