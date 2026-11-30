# Implementation Plan: AI Infrastructure

## Overview

Backend first (`backend/app/modules/ai_infra/`, `backend/app/integrations/llm/` and the messaging hooks), then the frontend (`frontend/src/`). The model services, the query pipeline and the inbound SMS integration build on the data model and the LLM client. The frontend moves the SMS provider components first, then adds the AI models page.

## Tasks

- [x] 1. Add the data model
  - `ai_infra/models.py` (`AIModel`), `conversations.escalation_note`, one Alembic migration (down revision `a1b9c3d7e5f2`), register the module in `db/registry.py`
  - _Requirements: 1.1, 1.4, 4.2, 11.5_

- [x] 2. Add the LLM integration
  - Add `openai` to `requirements.txt`; `integrations/llm/client.py`, `urls.py`, `instructions.py`, `tools_schemas.py`
  - _Requirements: 1.6, 7.1, 7.2, 7.3, 7.4, 7.5, 8.1, 8.2, 8.3_

- [x] 3. Build the model services
  - Schemas, scope predicate, scope advisory lock, list, create, update, select, delete, `get_ai_provider`, errors
  - _Requirements: 1.1 to 1.9, 2.1, 2.2, 3.1 to 3.4, 4.1, 4.3, 4.4, 5.1 to 5.3, 6.1 to 6.3_

- [x] 4. Build the model routes
  - `/ai-infra/models` routes for `admin` and `admin_major`, registered in `api_router.py`
  - _Requirements: 2.3, 5.1_

- [x] 5. Add the history service
  - `messaging.service.get_history` with three statements
  - _Requirements: 9.1 to 9.6_

- [x] 6. Build the query pipeline
  - `ai_infra/query_service.py`: `process_history`, `process_llm_responses`, `run_query`, search tool, reply validation, error mapping
  - _Requirements: 10.1 to 10.9_

- [x] 7. Add the query route
  - `POST /ai-infra/query` for `admin`, institution from the JWT, no writes
  - _Requirements: 10.10, 10.11, 10.12_

- [x] 8. Apply outcomes and answer inbound SMS
  - `messaging.service.apply_ai_outcome`, `message_ids` filter in `send_pending_messages`, clear the note on `SOLVED`, `dispatch_ai_answer` in the webhook, `workers/ai_tasks.py`, queue and task limits in `celery_app.py`, `escalation_note` in the conversation response
  - _Requirements: 11.1 to 11.11_

- [x] 9. Add the worker and the settings
  - `worker-ai` in `docker-compose.yml`, new settings in `.env.example`, remove `LLM_API_KEY`
  - _Requirements: 12.1, 12.2, 12.3_

- [x] 10. Write the backend tests
  - Scope isolation (admin, admin_major, another institution), limit of 20, one preferred per scope, key never returned, URL validation, `get_ai_provider` fallback, `get_history` (initial message, roles, `before_message_id`, tenant), pipeline with a fake LLM client (reply, escalate, silent, invalid reply, rounds, unavailable), skip rules and outcome application of the task
  - _Requirements: 1 to 12_

- [x] 11. Move the SMS provider components
  - `git mv` to `components/providers/messages/`, update the imports of `Providers.tsx` and `app/dashboard/providers/list/page.tsx`
  - _Requirements: 13.2_

- [x] 12. Build the frontend data layer
  - `types/ai-infra.ts`, `lib/api/ai-infra.ts`, route handler `app/api/ai-infra/[[...path]]/route.ts`
  - _Requirements: 15.5_

- [x] 13. Build the add and edit dialog
  - `providers/ai/AddAiProvider.tsx` with the masked key behaviour
  - _Requirements: 14.1 to 14.5_

- [x] 14. Build the list page and the menu
  - `AiProviders.tsx`, `app/dashboard/ai-models/list/page.tsx`, `AI_MODELS` group in `menuItems.ts`, AI note in the conversation header (`Chat.tsx`)
  - _Requirements: 13.1, 13.3, 15.1 to 15.4_

## Notes

- Tasks are numbered 1 to 14 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 4 and 7 both edit the `ai_infra` router, so they sit in separate waves.
- Task 10 covers the whole backend, so it runs after every backend task (1 to 9).
- Task 11 only moves files with `git mv` and updates imports, so it can run at any time before task 14.
- UI labels are in Portuguese, code and comments in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1", "2", "5", "11"] },
    { "id": 1, "tasks": ["3"] },
    { "id": 2, "tasks": ["4", "6"] },
    { "id": 3, "tasks": ["7", "8"] },
    { "id": 4, "tasks": ["9", "12"] },
    { "id": 5, "tasks": ["10", "13"] },
    { "id": 6, "tasks": ["14"] }
  ]
}
```
