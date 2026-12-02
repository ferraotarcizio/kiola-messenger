# Implementation Plan: Deployment

## Overview

First the personal data leaves the repository and the demo accounts exist, because the guide and the smoke test depend on them. Then the production Compose file, the Edge and the environment template are written together, since each one needs the names used by the others. The guide and the smoke test come after, and the stack is started on the development machine to prove the files before the VM is used. The last task is run by the owner on the VM, following the guide.

## Tasks

- [x] 1. Take the personal credentials out of the repository
  - `seed_super_admin.py` reads name, email and password from the environment and stops with a message when one is missing; its test is written
  - _Requirements: 6.5, 7.1_

- [x] 2. Create the demo accounts and data
  - `scripts/seed_demo.py` (a platform administrator and three approved institutions, each with an administrator, two operators, a group, a few contacts and its test kit; idempotent; no password printed) and `tests/test_seed_demo.py`
  - _Requirements: 7.1, 7.2, 7.3_

- [x] 3. Use the demo accounts in the development panel
  - `frontend/src/helpers/testUsers.ts` lists the demo accounts of the three institutions, and a test checks that it has no other email; the panel stays hidden in production
  - _Requirements: 6.5, 7.4_

- [x] 4. Write the production stack
  - `docker-compose.prod.yml` (services, health checks, `migrate`, limits, log rotation, volumes, no published port except the Edge's), `deploy/Caddyfile`, `backend/.env.production.example`, the `.gitignore` exception, and `tests/test_deployment_compose.py`
  - _Requirements: 1.2 to 1.4, 2.1 to 2.4, 3.1 to 3.3, 4.1 to 4.5, 5.1, 5.2, 6.1 to 6.4, 9.1_

- [x] 5. Write the smoke test
  - `deploy/smoke_test.sh`: health, HTTP to HTTPS redirect, CORS for the Vercel origin and for another origin, closed internal ports, a sign-in with a demo account; one line for each check and a failing exit code
  - _Requirements: 8.4_

- [x] 6. Write the guide
  - `docs/deployment.md` with the commands from the empty VM to the running application, the update, log, backup, restore and rollback commands, and the table of expected failures
  - _Requirements: 3.4, 8.1 to 8.3_

- [x] 7. Prove the files on the development machine
  - `docker compose -f docker-compose.prod.yml config`, build the image, start the stack with the Edge on a local name over HTTP, run the migration and the demo script, run the smoke test, try the `arm64` build with `docker buildx` and QEMU, then run `pytest` of the backend and the checks of the frontend
  - _Requirements: 2.2, 9.1 to 9.4_

- [ ] 8. Deploy by the guide
  - The owner follows `docs/deployment.md` on the AWS instance and on Vercel, runs the smoke test, and reports any step that did not work, so that the guide is corrected
  - _Requirements: 1.1 to 1.4, 2.4, 8.1_

## Notes

- Tasks are numbered 1 to 8 with no sub-tasks. Each one is a single unit of work and lists the requirements it covers.
- Tasks 1 to 3 touch the credentials and the demo data, and nothing else depends on the Compose file, so they can be done while the VM is being created.
- Tasks 4 to 6 name the same things (services, variables, the API host), so they are written one after another.
- Task 8 is the owner's work on machines that this environment cannot reach. The result of task 7 says what was proven locally (the `amd64` stack and the `arm64` build); memory on the 8 GB instance is only proven there.
- Nothing in the API, the workers or the frontend changes behaviour.
- UI labels are in Portuguese and English, code, comments and the guide in English.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2"] },
    { "id": 2, "tasks": ["3", "4"] },
    { "id": 3, "tasks": ["5"] },
    { "id": 4, "tasks": ["6"] },
    { "id": 5, "tasks": ["7"] },
    { "id": 6, "tasks": ["8"] }
  ]
}
```
