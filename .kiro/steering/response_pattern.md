---
inclusion: always
---

# Kiola Messenger — API Response Pattern

All backend endpoints that return a business-logic success/failure outcome (not a raw
resource payload) MUST follow this envelope:

```json
{
  "success": true | false,
  "message": "Human-readable message (English)",
  "local": "endpoint_identifier"
}
```

- `success`: boolean outcome of the operation.
- `message`: English, concise, describes what happened (not a stack trace).
- `local`: snake_case identifier of the endpoint/flow that produced the response
  (e.g. `email_verification`, `institution_registration`, `login`). Used by the frontend
  to know which form/step to attach the error to.

Endpoints may extend this envelope with extra fields when there is a successful payload
to return (e.g. `access_token` on successful login/registration).

Example:

```json
{"success": false, "message": "Invalid verification code.", "local": "institution_registration"}
{"success": true, "message": "Login successful!", "local": "login", "access_token": "..."}
```

Unexpected/unhandled errors still use this envelope:

```json
{
  "success": false,
  "message": "Something went wrong: <detail>",
  "local": "<endpoint>"
}
```
