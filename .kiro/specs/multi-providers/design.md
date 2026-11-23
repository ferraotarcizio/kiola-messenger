# Design Document

## Overview

Each institution registers its own SMS providers and chooses one as preferred. Every outbound message of that institution goes through the preferred provider, while an inbound reply is accepted through any provider registered by the institution, so switching the preference never loses replies. Today the whole platform uses one global gateway chosen by `SMS_GATEWAY`. This feature replaces it with a `providers` table, one adapter per provider type (Virtual, Twilio, Vonage, Infobip, Telnyx) behind a registry, one webhook route per provider configuration, and an admin-only Providers page.

The Virtual provider is implicit: it has no row, it is preferred while `institutions.preferred_provider_id` is NULL, and it keeps the Test Kit working. Only Twilio (Trial) can be tested live before 4 December 2026. Vonage, Infobip and Telnyx are contract-tested against fixtures built from documented payloads.

The old gateway code (`integrations/sms/*`), `SMS_GATEWAY`, `messaging/webhooks.py` and the route `/webhooks/sms/inbound` are removed with no compatibility layer.

**User-mandated deviations from the project structure rules:** the adapter package is `integrations/multi_providers/` (underscore, because a hyphen is not importable in Python), the dialog lives in `components/providers/` (not `components/common`), and the backend module is `modules/providers/`.

Two design choices are recorded in "Design Decisions" and are stated in the requirements: credentials are encrypted per secret field (Requirements 5.1 and 5.3), and the frontend uses its own proxy route because the messaging proxy hard-codes `/messaging/` (Requirement 11.7).

## Architecture

```mermaid
flowchart LR
    Admin[Admin: Providers page] --> API[FastAPI /api/v1/providers]
    API --> DB[(providers, institutions.preferred_provider_id)]
    Op[Operator: Enviar / Responder] --> Msg[messaging service]
    Msg -->|commit, then send_task| Redis[(Redis)]
    Redis --> Task[sms_tasks.py]
    Task --> Msg
    Msg -->|per chunk: preferred provider| Reg{registry}
    Reg --> V[Virtual] & T[Twilio] & Vo[Vonage] & I[Infobip] & Te[Telnyx]
    T & Vo & I & Te -->|httpx| Ext[(Provider APIs)]
    Ext -->|inbound + status webhooks| WH[/webhooks/sms/.../]
    Phone[Test Kit phone] -->|signed, in-process| WH
    WH --> Reg
    WH --> Msg
```

## Components and Interfaces

Paths are relative to `backend/app/` unless stated.

| File                                                    | Change | Content                                                                                                  |
| ------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------- |
| `integrations/multi_providers/base.py`                  | new    | `ProviderAdapter`, neutral dataclasses, `CredentialField`, errors, `sanitise_error`, `to_e164`           |
| `integrations/multi_providers/registry.py`              | new    | `get_adapter`, `REAL_TYPES`, `all_adapters`                                                              |
| `integrations/multi_providers/virtual.py`               | new    | `VirtualAdapter`, `new_message_id()`                                                                     |
| `integrations/multi_providers/signature.py`             | moved  | HMAC-SHA256 `sign_body`, `verify_signature`, `SIGNATURE_HEADER` (from `integrations/sms/signature.py`)   |
| `integrations/multi_providers/{twilio,vonage,infobip,telnyx}.py` | new | One adapter each, plain `httpx` and `cryptography`, no provider SDK                              |
| `integrations/multi_providers/http.py`                  | new    | `make_client()`: `httpx.Client`, 10 s timeout, no redirects                                              |
| `core/crypto.py`                                        | new    | Fernet field encryption, `MASK`, `webhook_token`                                                         |
| `modules/providers/{enums,models,schemas,service,router}.py` | new | Table, management API                                                                               |
| `modules/providers/urls.py`                             | new    | `webhook_urls()`, `public_request_url()`                                                                 |
| `modules/providers/runtime.py`                          | new    | `ProviderRuntime`: resolves and decrypts a provider once per task run                                    |
| `modules/providers/webhooks.py`                         | new    | The four webhook routes, mounted in `main.py` outside `/api/v1`                                          |
| `modules/institutions/models.py`                        | change | `Institution.preferred_provider_id`                                                                      |
| `modules/messaging/service.py`                          | change | `send_pending_messages`, `record_inbound_message`, `apply_delivery_report`; gateway imports removed      |
| `modules/messaging/{kit_service,kit_router}.py`         | change | New imports, per-institution Virtual webhook URL                                                         |
| `modules/messaging/webhooks.py`                         | delete | Replaced by `modules/providers/webhooks.py`                                                              |
| `integrations/sms/*`                                    | delete | Whole package                                                                                            |
| `workers/sms_tasks.py`                                  | change | No gateway; calls `send_pending_messages`                                                                |
| `api_router.py`, `main.py`, `db/registry.py`            | change | Include providers router and webhooks router; import the providers models                                |
| `alembic/versions/b8e5f1a3c9d2_create_providers.py`     | new    | Migration after `a7d2e9c4b318`; `alembic/env.py` imports the new model                                   |
| `.env.example`, `requirements.txt`, `requirements-dev.txt` | change | See Settings                                                                                          |

`messaging.service` imports `providers.models` and `providers.runtime`. `providers.webhooks` imports `messaging.service`. `providers.service` imports no messaging code, so there is no import cycle. `providers.schemas` reuses `DataResponse`, `ListResponse` and `Envelope` from `messaging.schemas` (no new envelope classes, YAGNI).

### Settings

```text
# Fernet key that encrypts provider secrets. Generate with:
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
PROVIDER_ENCRYPTION_KEY=
# Public origin of the API, used to build webhook URLs and to verify Twilio signatures.
PUBLIC_BASE_URL=http://localhost:8000
SMS_WEBHOOK_SIGNING_SECRET=dev-signing-secret
```

`SMS_GATEWAY` is removed. `cryptography` is added to `requirements.txt` (PyJWT does not install it). `requirements-dev.txt` adds `twilio`, used only as a test oracle for the Twilio signature. The API and the Celery worker must both receive `PROVIDER_ENCRYPTION_KEY` and `PUBLIC_BASE_URL`.

## Adapter Contract

```python
@dataclass(frozen=True)
class CredentialField:
    name: str; label: str; secret: bool = False; required: bool = True; help: str = ""

@dataclass(frozen=True)
class OutboundMessage:
    to: str                    # E.164 with "+"
    body: str
    from_: str | None          # Virtual: group.sender_address. Real providers: None
    status_url: str | None     # absolute status webhook URL, None when PUBLIC_BASE_URL is unset

@dataclass(frozen=True)
class SendResult:  message_id: str; delivered: bool   # delivered=True only for Virtual
@dataclass(frozen=True)
class InboundMessage:  from_phone: str; to_address: str; body: str; provider_message_id: str
@dataclass(frozen=True)
class StatusUpdate:  provider_message_id: str; status: DeliveryStatus; error: str | None
@dataclass(frozen=True)
class WebhookRequest:  url: str; headers: Mapping[str, str]; query: Mapping[str, str]; body: bytes
@dataclass(frozen=True)
class WebhookReply:  status_code: int; body: str; media_type: str

class ProviderAdapter(ABC):
    type_name: ClassVar[str]
    label: ClassVar[str]
    credential_fields: ClassVar[tuple[CredentialField, ...]]
    required_any: ClassVar[tuple[tuple[str, ...], ...]] = ()   # at least one field of each group
    webhook_token_required: ClassVar[bool] = False             # URLs carry ?token=

    def validate_credentials(self, credentials: Mapping[str, str]) -> dict[str, str]: ...
    def convert_payload(self, message: OutboundMessage, credentials: Mapping[str, str]) -> ProviderRequest: ...
    def send(self, message, credentials, client: httpx.Client) -> SendResult: ...
    def parse_send_response(self, response: httpx.Response, credentials) -> SendResult: ...
    def verify_webhook(self, request: WebhookRequest, credentials, *, expected_token: str) -> bool: ...
    def convert_webhook(self, request: WebhookRequest) -> list[InboundMessage]: ...
    def convert_status(self, request: WebhookRequest) -> list[StatusUpdate]: ...
    def reply(self, success: bool, message: str) -> WebhookReply: ...
```

- `validate_credentials` strips values, rejects unknown keys, enforces `required`, every `required_any` group, a length of at most 255 and no control characters, and returns the normalised dict. It raises `InvalidCredentialsError(message)` naming the field. Adapters add their own rules (Infobip base URL).
- `send` is concrete in the base class: it builds the `ProviderRequest` (method, URL, headers, form or JSON body, basic auth), calls `client.request`, maps `httpx.TimeoutException` to `ProviderSendError("The provider did not respond in time.")` and any other `httpx.HTTPError` to "The provider could not be reached.", then calls `parse_send_response`. Every `ProviderSendError` message passes through `sanitise_error`. The Virtual adapter overrides `send`.
- `sanitise_error(text, credentials)` replaces every credential value of four or more characters with `***`, collapses whitespace and cuts the text to 255 characters (the size of `messages.error`). Adapters build error texts only from the provider's own error fields (`message`, `error-text`, `title`, `detail`), never from request data.
- `convert_webhook` and `convert_status` return lists because Infobip posts `results[]`. An event the endpoint does not handle (for example a Telnyx `message.sent` posted to the inbound URL) returns `[]` and the route acknowledges it. A malformed payload raises `InvalidWebhookPayloadError`.
- `to_e164(raw)` strips spaces and adds a leading `+` to digit-only values (Vonage and Infobip send numbers without it). It is idempotent. Outbound, Vonage and Infobip receive the number without `+`.
- `reply` defaults to the JSON envelope with HTTP 200. Twilio overrides it and always returns an empty TwiML document with `application/xml`.
- `ProviderError` is the base class. `ProviderSendError`, `InvalidCredentialsError` and `InvalidWebhookPayloadError` extend it. `ProviderConfigurationError(RuntimeError)` is raised when `SMS_WEBHOOK_SIGNING_SECRET` is blank.

### Registry

```python
REAL_TYPES = ("twilio", "vonage", "infobip", "telnyx")
_ADAPTERS = {a.type_name: a for a in (VirtualAdapter(), TwilioAdapter(), VonageAdapter(), InfobipAdapter(), TelnyxAdapter())}
def get_adapter(type_name: str) -> ProviderAdapter   # raises UnsupportedProviderTypeError
```

Adapters are stateless singletons. `ProviderType` (`modules/providers/enums.py`) has the four real values only, stored by member name (`TWILIO`), as elsewhere in the project. `virtual` never reaches the database.

### Virtual adapter

`VirtualAdapter.send` never fails and returns `SendResult(new_message_id(), delivered=True)`, where `new_message_id()` is `"VG" + uuid4().hex` (moved from `integrations/sms/virtual.py`). The service passes `from_ = group.sender_address`, so the Test Kit keeps its per-group sender address (unique across all groups, used by Virtual only). `verify_webhook` is `verify_signature(body, headers["x-kiola-signature"])` (HMAC-SHA256 over the raw body with `SMS_WEBHOOK_SIGNING_SECRET`, constant time, false when the secret or header is blank). `convert_webhook` reads the JSON `{from, to, body, message_id}`. `convert_status` returns `[]`.

### Real adapters

| Type    | Credentials (secret in bold)                                                              | Outbound `from`                                  | Webhook authentication                                                    |
| ------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------------------------- |
| twilio  | `account_sid`, **`auth_token`**, `from_number`, `messaging_service_sid` (one of the two)  | `MessagingServiceSid` if set, else `From`        | `X-Twilio-Signature` over `url + sorted(name+value)`, HMAC-SHA1, base64   |
| vonage  | `api_key`, **`api_secret`**, `sender`, optional **`signature_secret`**                    | `sender`                                         | `sig` when `signature_secret` is stored, otherwise the URL token          |
| infobip | **`api_key`**, `base_url`, `sender`                                                       | `sender`                                         | URL token (Infobip has no signature for these webhooks)                   |
| telnyx  | **`api_key`**, `from_number` or `messaging_profile_id`, `public_key`                      | `from` if set, else `messaging_profile_id`       | Ed25519 over `timestamp|raw_body` with the account public key             |

The payload shapes are in "Provider payload reference". Rules shared by all four:

- Twilio compares the signature with `hmac.compare_digest`, over the URL rebuilt from `PUBLIC_BASE_URL` plus the request path and query (behind a proxy the visible URL differs from the one Twilio signed). With `PUBLIC_BASE_URL` unset verification fails.
- Vonage verification tries the five documented algorithms (MD5 hash, then HMAC with MD5, SHA-1, SHA-256, SHA-512) and accepts if any matches, because the algorithm is a dashboard setting that is not part of the credentials in Requirement 3.6. The secret stays unknown to an attacker under each of them. When `timestamp` is present it must be within 5 minutes.
- Telnyx accepts a raw 32-byte public key in base64 (and a DER `SubjectPublicKeyInfo` as a fallback), rejects a timestamp more than 300 seconds from now, and verifies with `Ed25519PublicKey.verify`. Any exception means rejection.
- Infobip and Vonage (without a signature secret) compare `request.query["token"]` with `expected_token` using `hmac.compare_digest`. The token is `webhook_token(provider_id)` (see Credential Storage). This settles Requirement 7.3 for Infobip: the webhook URL carries a per-provider secret token.
- Infobip `base_url` must be `https`, have no userinfo, port, path or query, and a hostname matching `^[a-z0-9]+(\.[a-z0-9-]+)*\.api\.infobip\.com$` or `^api(-[a-z0-9]+)?\.infobip\.com$` (the exact regional hosts are unverified). It is normalised to `https://<host>` and checked again at send time. Redirects are never followed, so a stored URL cannot be used for server-side request forgery.
- The Twilio `account_sid` must be alphanumeric (it becomes a URL path segment and is also percent-quoted).
- A Vonage message split into several parts returns several `message-id` values. Only the first is stored, so delivery reports of the other parts find no message and are acknowledged as unknown.

## Data Models

### `providers`

| Column                | Type                         | Notes                                                                          |
| --------------------- | ---------------------------- | ------------------------------------------------------------------------------ |
| `id`                  | UUID, PK                     | `UUIDPrimaryKeyMixin`                                                          |
| `institution_id`      | UUID, FK `institutions.id`   | not null                                                                       |
| `type`                | `Enum(ProviderType, native_enum=False, length=20)` | stored by member name                                        |
| `name`                | `String(100)`                | not null                                                                       |
| `credentials`         | `JSONB`                      | not null. Secret fields hold Fernet tokens, other fields plaintext. Check `jsonb_typeof(credentials) = 'object'` |
| `created_by`          | UUID, FK `users.id`          | not null                                                                       |
| `created_at`          | timestamptz                  | `CreatedAtMixin`                                                               |

Indexes: `uq_providers_institution_lower_name` (unique on `institution_id, lower(name)`, the same pattern as `groups`) and `ix_providers_institution_created` on `(institution_id, created_at, id)` for the list order. The model is exported from `db/registry.py` and imported in `alembic/env.py`.

### `institutions.preferred_provider_id`

`UUID NULL`, foreign key `fk_institutions_preferred_provider` to `providers.id` `ON DELETE SET NULL`, with `ix_institutions_preferred_provider_id` (so the cascade does not scan the table). The two tables reference each other, so the model declares the foreign key with `use_alter=True`. Institutions live in `modules/institutions/models.py`. No ORM relationship is added: queries join explicitly.

A composite foreign key `(id, preferred_provider_id) -> (institution_id, id)` would make a cross-institution preference impossible in the database, but `ON DELETE SET NULL` on a composite key would also null the institution id. The invariant is kept by the service instead, under the institution row lock.

### Migration `b8e5f1a3c9d2` (`down_revision = "a7d2e9c4b318"`)

Upgrade: create `providers` and its indexes, then add the institution column, index and foreign key. Downgrade: drop the foreign key, index and column, then the table. No data migration is needed: existing institutions have a NULL preference, which means Virtual.

### Credential storage (`core/crypto.py`)

```python
MASK = "********"
class CryptoConfigurationError(RuntimeError): ...
def require_key() -> None                                   # raises when PROVIDER_ENCRYPTION_KEY is missing or not a Fernet key
def encrypt_secrets(values: Mapping[str, str], secret_names: set[str]) -> dict[str, str]
def decrypt_secrets(stored: Mapping[str, str], secret_names: set[str]) -> dict[str, str]
def webhook_token(provider_id: uuid.UUID) -> str
```

- Secret fields are encrypted one by one with Fernet. Other fields (Twilio Account SID, senders, Infobip base URL, Telnyx public key, Vonage API key) stay plaintext. Which fields are secret comes from the adapter descriptors, not from the stored JSON.
- `decrypt_secrets` is called only by `ProviderRuntime` (Worker) and by the webhook handler (Requirement 5.3). List, create, update, select and delete never decrypt. A failed decryption raises `CryptoDecryptionError("Stored credentials cannot be decrypted.")`.
- Responses show a secret as `MASK` when stored and `""` when absent. The mask is a constant, so no part of a secret is ever returned.
- `webhook_token(provider_id)` is `base64url(HMAC-SHA256(key=SHA-256("kiola-webhook-token:" + key), msg=provider_id.bytes))` without padding. It is deterministic, needs no storage, differs per provider, and changes if the key rotates. It is shown only to the institution's admins, inside the webhook URL.

## Provider Service

`modules/providers/service.py` follows the `messaging.service` conventions: `ProviderServiceError` (base, `message` is returned in the envelope), `_write(db)` commits or rolls back, ids are parsed in the service.

| Error                          | Message                                                              |
| ------------------------------ | -------------------------------------------------------------------- |
| `ProviderNotFoundError`        | `Provider not found!`                                                |
| `DuplicateProviderNameError`   | `A provider with this name already exists.`                          |
| `InvalidProviderInputError`    | names the field, for example `Auth Token is required.`               |
| `UnsupportedProviderTypeError` | `Unsupported provider type.`                                         |
| `VirtualProviderReadOnlyError` | `The Virtual provider cannot be changed.`                            |
| `PreferredProviderError`       | `The preferred provider cannot be removed. Select another first.`    |
| `EncryptionNotConfiguredError` | `PROVIDER_ENCRYPTION_KEY is not configured.`                         |

**`list_providers(db, institution_id, params)`** returns `(items, PageInfo)` in one query. The Virtual entry is the first element of the sequence `[virtual, provider_0, provider_1, ...]` ordered by `(created_at, id)`. Let `offset = (page - 1) * page_size`. The query reads providers from `max(offset - 1, 0)` and limits to `page_size + 1`, minus one row on page 1 (where the Virtual entry takes a slot):

```python
stmt = (select(Provider, Institution.preferred_provider_id)
        .join(Institution, Institution.id == Provider.institution_id)
        .where(Provider.institution_id == institution_id)
        .order_by(Provider.created_at, Provider.id)
        .limit(page_size + 1 - (1 if page == 1 else 0))
        .offset(max(offset - 1, 0)))
rows = [virtual_item] * (page == 1) + [item(p, pref) for p, pref in db.execute(stmt)]
return build_page(rows, params)
```

`build_page` trims the look-ahead row and sets `has_next`. The Virtual item is `id="virtual"`, `name="Virtual (teste)"`, `is_virtual=True`, `is_preferred = preferred is None`. Page 1 with no provider row has no preference to read, and an absent row means Virtual is preferred. Providers are masked from the stored JSON without any decryption. Statement count: 1, for any number of providers (Requirement 3.4).

**`create_provider(db, institution_id, user_id, type, name, credentials)`**: parse the type (`virtual` and unknown values raise `UnsupportedProviderTypeError`), `require_key()`, clean the name (1 to 100 characters), `adapter.validate_credentials`, encrypt secrets, then in `_write` check `lower(name)` for the institution and insert. An `IntegrityError` on the unique index also maps to `DuplicateProviderNameError` (race). The response is built from the in-memory values.

**`update_provider(db, institution_id, provider_id, changes)`**: `provider_id == "virtual"` raises `VirtualProviderReadOnlyError`. In `_write`: load the provider by `(id, institution_id)` with `FOR UPDATE` (otherwise not found), apply only the keys in `changes` (`model_fields_set`). For each credential field: a secret that is blank or equal to `MASK` keeps the stored token, a non-blank secret is encrypted and replaces it, a non-secret field is replaced (blank clears it). The merged values are validated by the adapter (secrets are checked by presence, not decrypted). The type never changes. A duplicate name raises `DuplicateProviderNameError`.

**`select_provider(db, institution_id, provider_id)`**: in `_write`, `SELECT ... FROM institutions WHERE id = :id FOR UPDATE`. For `"virtual"` set `preferred_provider_id = NULL`. Otherwise load the provider by `(id, institution_id)` (not found otherwise) and set it. Selecting the current preference is a no-op that succeeds.

**`delete_provider(db, institution_id, provider_id)`**: `"virtual"` raises `VirtualProviderReadOnlyError("The Virtual provider cannot be removed.")`. In `_write`: lock the institution row, load the provider, raise `PreferredProviderError` if it is the preference, otherwise `DELETE`. Select and delete take the institution lock first and the provider second, so they cannot deadlock (Requirement 6.6). Messages already sent keep their `provider_message_id`, but late replies and delivery reports that arrive through a deleted provider answer 403 and are not recorded or applied.

`_get_provider(db, institution_id, value)` parses the id (any invalid UUID raises `ProviderNotFoundError`) and filters by the institution, so a provider of another institution is "not found" (Requirement 1.5).

## API Routes

`router = APIRouter(prefix="/providers", tags=["providers"], dependencies=[Security.permission("admin")])`, included in `api_router`. The institution and user ids come from `get_caller_identity` (JWT only). Role `operator`, `admin_major` and missing tokens get the same 401 with `local: "permission"` as `/operators`. Every route returns the envelope with HTTP 200 for business failures. An unexpected exception answers `Something went wrong: <ExceptionClassName>`, never `str(exc)`, because SQLAlchemy messages can carry row values (Requirement 5.4).

| Route                              | `local`              | Body or query              | `data`                          |
| ---------------------------------- | -------------------- | -------------------------- | ------------------------------- |
| `GET /providers/types`             | `provider_types`     |                            | `list[ProviderTypeResponse]`    |
| `GET /providers`                   | `list_providers`     | `page`, `page_size`        | `list[ProviderResponse]` + `pagination` |
| `POST /providers`                  | `provider_creation`  | `ProviderCreateRequest`    | `ProviderResponse`              |
| `PATCH /providers/{id}`            | `provider_update`    | `ProviderUpdateRequest`    | `ProviderResponse`              |
| `POST /providers/{id}/select`      | `provider_selection` |                            | none                            |
| `DELETE /providers/{id}`           | `provider_removal`   |                            | none                            |

```python
class CredentialFieldResponse(BaseModel): name: str; label: str; secret: bool; required: bool; help: str
class ProviderTypeResponse(BaseModel):    type: str; label: str; fields: list[CredentialFieldResponse]; required_any: list[list[str]]
class WebhookUrls(BaseModel):             inbound: str; status: str
class ProviderResponse(BaseModel):
    id: str                       # UUID, or "virtual"
    type: str                     # "virtual", "twilio", ...
    name: str
    is_virtual: bool
    is_preferred: bool
    credentials: dict[str, str]   # secrets masked
    webhook_urls: WebhookUrls | None   # None for Virtual or when PUBLIC_BASE_URL is unset
    created_at: datetime | None
class ProviderCreateRequest(BaseModel):   type: str; name: str; credentials: dict[str, str] = {}
class ProviderUpdateRequest(BaseModel):   name: str | None = None; credentials: dict[str, str] | None = None
```

The request models carry no Pydantic constraints so that bad input comes back as `success: false` in the envelope, not as a bare 422 (the pattern of `DeviceReplyRequest`). The route `/types` is declared before the `/{id}` routes. Webhook URLs are built by the backend (`urls.webhook_urls`) from `PUBLIC_BASE_URL`: `{base}/webhooks/sms/{type}/{id}/inbound` and `.../status`, plus `?token=` for adapters with `webhook_token_required`. The frontend only displays them.

## Webhooks

`modules/providers/webhooks.py`, `APIRouter(prefix="/webhooks/sms", tags=["webhooks"])`, mounted in `main.py` outside `/api/v1`, no JWT. The frontend proxy has no route to it.

| Route                                                  | Authentication                          | `local`      |
| ------------------------------------------------------ | --------------------------------------- | ------------ |
| `POST /webhooks/sms/virtual/{institution_id}/inbound`  | HMAC-SHA256, `SMS_WEBHOOK_SIGNING_SECRET` | `sms_inbound` |
| `POST /webhooks/sms/{provider_type}/{provider_id}/inbound` | per adapter                         | `sms_inbound` |
| `POST /webhooks/sms/{provider_type}/{provider_id}/status`  | per adapter                         | `sms_status`  |

The Virtual route is declared first, so Starlette matches it before the generic pattern. The generic routes reject `provider_type` outside `REAL_TYPES`. The old `/webhooks/sms/inbound` no longer exists and answers 404.

**Handler flow** (an `async def` that reads the raw body, then runs database work with `run_in_threadpool`, like the current webhook):

1. `raw = await request.body()`. Build `WebhookRequest(url=public_request_url(request), headers (lower-cased), query, body=raw)`. The signed URL is `PUBLIC_BASE_URL` plus the path and query, never the internal host.
2. Load the provider with one query: `select(Provider).where(Provider.id == pid, Provider.type == type)`. A malformed id, an unknown id, a provider that was removed or a type mismatch are treated exactly like a failed verification: HTTP 403 `Forbidden.`, so the route does not reveal which ids exist. The provider is not compared with `institutions.preferred_provider_id`: any registered provider of the institution passes this step.
3. Decrypt the secrets (Requirement 5.3), then `adapter.verify_webhook(...)`. A failure or a `CryptoDecryptionError` answers 403 and reads nothing else.
4. `convert_webhook` or `convert_status`. `InvalidWebhookPayloadError` answers 200 `success: false` `Invalid payload.`.
5. Inbound: for each `InboundMessage`, `messaging.service.record_inbound_message(db, institution_id=provider.institution_id, provider_id=provider.id, ...)`. Status: for each `StatusUpdate`, `apply_delivery_report(db, provider.institution_id, ...)`. Each item commits on its own. All items are processed; the first expected error decides the message, and an unexpected error answers 500.
6. Answer through `adapter.reply(success, message)`.

The Virtual route skips steps 2 and 3, verifies the HMAC first, parses `institution_id` (invalid: 200 `success: false`), and calls the same service with `provider_id=None`. The Virtual provider is always registered, so this route does not depend on the preference either.

| Situation                                                   | Status | Body                                                                           |
| ----------------------------------------------------------- | ------ | ------------------------------------------------------------------------------ |
| Unknown or removed provider, type mismatch, failed verification | 403 | `{success: false, message: "Forbidden.", local}` (JSON for every provider)     |
| Recorded or applied, or a repeat of an earlier delivery     | 200    | Twilio: empty TwiML. Others: envelope (`Message recorded.`, `Message already recorded.`, `Report applied.`) |
| Event not handled by this route (`[]`)                      | 200    | Twilio: empty TwiML. Others: `success: true`, `Event ignored.`                 |
| Invalid payload, no conversation, unknown message id | 200 | Twilio: empty TwiML. Others: `success: false` with the expected message |
| Unexpected error                                            | 500    | `{success: false, message: "Something went wrong: <ExceptionClassName>", local}`, logged in full |

Twilio always receives TwiML on a 200 so that it logs no error 12300 for a request that can never succeed. Vonage, Infobip and Telnyx accept any 2xx and receive the JSON envelope. A 500 makes the provider retry, which is safe because recording and applying are idempotent.

**Idempotency (Requirement 9.6).** `record_inbound_message` dedupes by `provider_message_id` and direction inside the conversation lock, now confined to the institution (see below). `apply_delivery_report` only applies forward transitions, so a repeated report changes nothing. A message with the same provider id in another institution is never touched.

**Known race.** The worker commits `provider_message_id` after a whole chunk of up to 10 sends. A very fast delivery report can arrive before that commit and finds no message, so it is acknowledged as "Message not found!" and lost, leaving the message `SENT`. Infobip, Telnyx and Vonage retry only on non-2xx answers, so they do not repeat it. The window is a few seconds and `SENT` is a valid final display state; it is accepted and listed under Known Limitations.

## Messaging Service Changes

### Sending

`send_pending_messages(db, *, broadcast_id=None, message_id=None, client=None) -> int` loses its `gateway` argument. The chunk query gains two joins and four columns, in the same single `SELECT ... FOR UPDATE SKIP LOCKED OF messages`:

```python
select(Message.id, Message.body, Message.broadcast_id, Conversation.group_id, Group.sender_address,
       Contact.phone, Contact.is_active, Contact.opted_out_at,
       Conversation.institution_id, Provider.id.label("provider_id"), Provider.type.label("provider_type"),
       Provider.credentials)
  .join(Conversation, ...).join(Contact, ...).join(Group, ...)
  .join(Institution, Institution.id == Conversation.institution_id)
  .outerjoin(Provider, Provider.id == Institution.preferred_provider_id)
  ...  # unchanged filters, order, limit 10, with_for_update(skip_locked=True, of=Message)
```

The provider is resolved from the institution's current preference on every chunk, so a change of preference between commit and send takes effect (Requirement 8.2). A `ProviderRuntime` created once per task run caches the decrypted credentials by key `(provider_id, json.dumps(credentials, sort_keys=True))`; a changed credential gives a different key, so the cache never serves stale secrets. Per message:

```python
if not eligible:                                  # inactive or opted out, as today
    FAILED "Contact is inactive or has opted out."
else:
    resolved = runtime.resolve(row.provider_id, row.provider_type, row.credentials)   # Virtual when provider_id is None
    from_ = row.sender_address if resolved.adapter.type_name == "virtual" else None
    try:
        result = resolved.adapter.send(OutboundMessage(row.phone, row.body, from_, status_url), resolved.credentials, client)
        status = DELIVERED if result.delivered else SENT
    except (ProviderError, CryptoConfigurationError, CryptoDecryptionError) as exc:
        FAILED with sanitise_error(...)   # no secret value, at most 255 characters
```

`from_` semantics: Virtual keeps the group's sender address. A real provider uses the sender of its own credentials (the group address is a fictitious +9991 number and is never sent). `status_url` comes from `urls.webhook_urls`. `_apply_send_outcomes` and the counters are unchanged. A missing or invalid encryption key fails only the real-provider messages (Requirement 8.5); Virtual messages are unaffected. A timeout after the provider accepted the request marks the message `FAILED`, so an operator resend can duplicate it (documented, no automatic retry).

`workers/sms_tasks.py` keeps the task name `send_pending_sms_task`. It opens a session, calls `service.send_pending_messages(db, broadcast_id=..., message_id=...)` inside `with make_client()`, and closes the session. The gateway factory and its configuration error branch are removed.

### Inbound

`record_inbound_message(db, institution_id, provider_id, from_phone, to_address, body, provider_message_id)` keeps its return value `(conversation, message, duplicate)`. It does not read `institutions.preferred_provider_id`: the webhook has already checked that the provider exists and belongs to the institution, so the service accepts a message from any registered provider. The resolution mode depends on the provider type that received the message (`provider_id is None` means the Virtual route), never on the preference:

1. **Virtual (`provider_id is None`)**: the address rule of the Test Kit, resolved by `(from_phone, to_address)` and restricted to the institution: `Group.sender_address == to_address AND Group.institution_id == institution_id`, with the same joins to contact, conversation and membership, and the same creation of a missing conversation for an active member. The previous fallback for an unknown `to` is removed: no match raises `NoConversationForPhoneError`.
2. **Real provider (`provider_id` set)**: the conversation of the most recent outbound message sent to a contact of the institution whose phone equals `from_phone`, ordered by `(created_at DESC, id DESC)`, whichever provider sent that message:
   ```python
   select(Message.conversation_id).join(Conversation).join(Contact)
     .where(Conversation.institution_id == institution_id, Contact.phone == from_phone,
            Message.direction == OUTBOUND).order_by(Message.created_at.desc(), Message.id.desc()).limit(1)
   ```
   No row raises `NoConversationForPhoneError` (Requirement 10.4). `to_address` is not used.
3. Lock the conversation, then dedupe: the duplicate query now joins `Conversation` and requires `Conversation.institution_id == institution_id`. Insert, `last_message_at` and STOP handling are unchanged.

**Documented limit (Requirement 10.5).** A real number cannot tell two groups of the same institution apart: the reply goes to the conversation of the latest outbound message to that phone, whatever its group. The sender address rule works only for Virtual, where each group owns a distinct address. `groups.sender_address` and its global uniqueness stay unchanged, and are used by Virtual only.

**Replies after a change of preference (Requirements 9.12 and 10.7).** Because the preference is not consulted, a reply that arrives at the number of a provider that is no longer preferred is recorded like any other. See Known Limitations for the attachment rule.

The statement count stays constant (resolution 1 to 2, creation 1 to 2, lock 1, duplicate check 1, insert and updates 2).

### Delivery reports

`apply_delivery_report(db, institution_id, provider_message_id, status, error=None)` gains `institution_id` and finds the message with `Message.provider_message_id == :id AND Message.direction == OUTBOUND AND Conversation.institution_id == :institution_id` (joined, `FOR UPDATE OF messages`). Without it, a webhook of one institution could change the status of another institution's message that has the same provider id. Transitions and counters are unchanged.

## Test Kit Adjustments

- `kit_service.py` imports `sign_body`, `SIGNATURE_HEADER` from `integrations/multi_providers/signature.py` and `new_message_id` from `integrations/multi_providers/virtual.py`.
- `INBOUND_WEBHOOK_PATH` becomes `virtual_inbound_path(institution_id) = f"/webhooks/sms/virtual/{institution_id}/inbound"`. `post_inbound(app, institution_id, raw, signature)` and `_post_inbound` take the institution id. The caller's id comes from the JWT, as before.
- `kit_router.py` replaces `GatewayConfigurationError` with `ProviderConfigurationError` and passes `identity.institution_id` to `post_inbound`. Its routes (`/test-kit/ensure`, `/test-kit/devices/{id}`, `/test-kit/devices/{id}/reply`) stay admin only through `Security.permission("admin")` on the router, so an operator gets the 401 `permission` envelope.
- The request body, signature and the landing check are unchanged. The Virtual webhook does not consult the preference, so a device reply is recorded whichever provider is preferred (Requirement 12.5). Outbound Test Kit messages are delivered through the Virtual Adapter only while Virtual is preferred.
- `ensure_test_kit`, the sequence and the device view are unchanged.

## Frontend

- `helpers/menuItems.ts`: new `PROVIDERS` grouped item (icon `Radio` from `lucide-react`, label "Providers") with sub-links "Adicionar" `/dashboard/providers/list?action=add` and "Listar" `/dashboard/providers/list`. It is added to the `admin` list only, before `LOGOUT`.
- `app/dashboard/providers/list/page.tsx` (`"use client"`, `Suspense` around `useSearchParams`, the same structure as the Operators page). It loads `listProviderTypes()` once and `listProviders(page)` per page. `ListItems` columns: "Nome", "Tipo", "Estado" ("Preferido" or empty). `getItemBorder` highlights the preferred row. `getActions(provider)`: Virtual returns `[]`, the preferred provider `[Editar]`, others `[Remover, Selecionar, Editar]` in that order. "Remover" asks for `Confirmation`. "Selecionar" and "Remover" refresh the list and show the backend message in the `Snackbar`. `?action=add` opens `ProviderDetails` in add mode, and closing it does `router.replace(LIST_PATH)`.
- `components/providers/ProviderDetails.tsx`: a modal with the same overlay and box classes as `Confirmation` (`fixed inset-0 z-50`, `role="dialog"`, `aria-modal`, closes on Escape and on backdrop click), `max-w-lg max-h-[90vh] overflow-y-auto`. Props: `types`, `provider` (null to add), `onClose`, `onResult`. Add mode shows a `Dropdown` of types, edit mode shows the type as text. Below it the name `TextField` and one `TextField` per descriptor of the selected type (`type="password"` for secrets, hint "Deixe em branco para manter" when the stored value is `MASK`). Required fields use the descriptor's label, and `required_any` groups show the hint "Preencha pelo menos um". "Guardar" is a primary `Button` with `loading`. After a successful create the dialog switches to edit mode with the returned provider, which shows the **webhook URL section**: two read-only `TextField`s (inbound, status) with a "Copiar" `Button` each (`navigator.clipboard.writeText`, the label becomes "Copiado" for two seconds), and a hint that Vonage and Infobip URLs contain a secret. Without `PUBLIC_BASE_URL` the section says the URLs are unavailable.
- Only `Button`, `TextField`, `Dropdown`, `Confirmation`, `Snackbar` and `ListItems` from `components/common` are used, with the font tokens `text-title`, `text-body`, `text-button`. No common component is added. Interface text is Portuguese.
- `app/api/providers/[[...path]]/route.ts`: a dedicated proxy, because the messaging proxy always forwards to `${API_BASE_URL}/messaging/<path>` (adding `providers` to its `ALLOWED_ROOTS` would call `/messaging/providers`, which does not exist). It has `ALLOWED_ROOTS = new Set(["types"])` plus an id segment check: the first segment is `types`, `virtual` or a UUID, the optional second segment is only `select`, and anything else answers 404. Methods `GET`, `POST`, `PATCH`, `DELETE`; query keys `page` and `page_size`; the token is read from the session cookie (`getSessionToken`) and attached server-side. It follows the messaging proxy's error shapes (401 and 502 envelopes with `local: "providers_proxy"`). Per Next.js 16, `params` is a `Promise`, as in the existing handler. The webhooks are not reachable through it.
- `lib/api/providers.ts`: `listProviderTypes()`, `listProviders(page)`, `createProvider(payload)`, `updateProvider(id, payload)`, `selectProvider(id)`, `deleteProvider(id)` through one `request<T>` with the same normalisation as `lib/api/messaging.ts` (a response without `success` becomes `success: false` with a message).
- `types/providers.ts`: `ProviderType`, `CredentialField`, `ProviderTypeInfo`, `Provider`, `WebhookUrls`; the envelopes come from `types/messaging.ts`.

## Provider Payload Reference

Marker: **V** = verified in this session against the official documentation (Twilio through the `twilio-docs` MCP, Vonage through the `vonage-docs` MCP, Infobip and Telnyx through their documentation pages). **U** = unverified, or a design choice that the documentation does not state. U items must be confirmed (Twilio live, others at first real use) and are covered by fixtures only.

| Provider | Item                                                                                                                             | Marker |
| -------- | -------------------------------------------------------------------------------------------------------------------------------- | ------ |
| Twilio   | Send: `POST /2010-04-01/Accounts/{AccountSid}/Messages.json` with form fields `To`, `From`, `MessagingServiceSid`, `Body`, `StatusCallback` | V      |
| Twilio   | Send response fields `sid`, `status`, `error_code`, `error_message`; `status` values (queued, accepted, sending, sent, delivered, undelivered, failed, canceled, read, partially_delivered, ...) | V |
| Twilio   | HTTP Basic auth `AccountSid:AuthToken`; HTTP 201 on create; error JSON `{code, message, more_info, status}`                       | U      |
| Twilio   | Inbound: form-encoded `MessageSid`, `From`, `To`, `Body` (plus `SmsSid`, `AccountSid`, `NumMedia`, ...)                            | V      |
| Twilio   | Signature: URL (with query) plus POST parameters sorted by name, name and value appended, HMAC-SHA1 with the Auth Token, base64, header `X-Twilio-Signature` | V |
| Twilio   | Status callback: form-encoded `MessageSid`, `MessageStatus`, `ErrorCode`; hostname must not contain underscores                   | V      |
| Twilio   | Empty TwiML answers an inbound message without a reply; the exact serialisation `<?xml version="1.0" encoding="UTF-8"?><Response></Response>` | U (content V, bytes U) |
| Twilio   | Signature when a non-default port is part of the URL (the SDK also tries the URL with and without the port)                       | U      |
| Twilio   | Mapping `canceled` to FAILED and `read` or `partially_delivered` to DELIVERED                                                    | U (design choice) |
| Vonage   | Send: `POST https://rest.nexmo.com/sms/json`, form `from`, `to`, `text`; header `Authorization: Basic base64(key:secret)` preferred over query credentials | V |
| Vonage   | Always HTTP 200; success when `messages[0].status == "0"`; `message-id`; failure text in `error-text`; status codes (4 credentials, 15 sender, 29 whitelist) | V |
| Vonage   | `type=unicode` for non-GSM text; per-message `callback` parameter                                                                | U      |
| Vonage   | Inbound JSON `msisdn`, `to`, `messageId`, `text`, `type`, `keyword`, `message-timestamp`, `timestamp`, `nonce`; answer 200 or 204 | V      |
| Vonage   | Inbound as form or query (webhook method GET or POST form)                                                                       | U (not supported) |
| Vonage   | Signed webhooks: parameter `sig`, signature secret and algorithm chosen in the dashboard (MD5 hash, MD5, SHA-1, SHA-256, SHA-512 HMAC), enabled on request to support | V |
| Vonage   | Manual signing: drop `sig`, sort by key, replace `&` and `=` in values with `_`, string `&k=v&k=v`; MD5 hash appends the secret, HMAC uses it as key, hex output | V |
| Vonage   | Applying the same recipe to a JSON body (all values as strings)                                                                  | U      |
| Vonage   | Delivery receipt fields `messageId`, `status`, `err-code`, `msisdn`, `to`; statuses accepted, delivered, buffered, expired, failed, rejected, unknown | V |
| Vonage   | Delivery receipts go to the account-level DLR URL configured in the dashboard                                                    | U      |
| Infobip  | Send: `POST {baseUrl}/sms/3/messages`, `Authorization: App {key}`, body `messages[].sender`, `destinations[].to`, `content.text`, `webhooks.delivery.url` | V (path U) |
| Infobip  | `to` without leading `+` or `00`                                                                                                 | V      |
| Infobip  | Send response `bulkId`, `messages[].messageId`, `messages[].status` object (`groupId`, `groupName`, `id`, `name`), `destination`; `PENDING_ACCEPTED` means queued | V |
| Infobip  | Inbound (number forwarding, renderer `MO_JSON_2`): `results[]` with `from`, `to`, `text`, `cleanText`, `keyword`, `receivedAt`, `messageId`, `smsCount` | V |
| Infobip  | Delivery report: `results[]` with `messageId`, `to`, `status{groupId, groupName, id, name}`, `error{name, permanent, ...}`, `sentAt`, `doneAt`; final `DELIVERED_TO_HANDSET` (id 5), `DELIVERED_TO_OPERATOR` (id 2) is intermediate | V |
| Infobip  | Status groups: 1 pending, 2 undeliverable, 3 delivered, 4 expired, 5 rejected                                                    | V      |
| Infobip  | Per-request and number-forwarding webhooks have no signature ("standard HTTPS"). Subscriptions offer Basic, HMAC and OAuth; an IP safelist exists. The design uses a secret token in the URL | V |
| Infobip  | Base host patterns `<id>.api.infobip.com` and regional `api-<xx>`                                                                | U      |
| Telnyx   | Send: `POST https://api.telnyx.com/v2/messages`, `Authorization: Bearer`, JSON `from`, `to`, `text`; response `data.id`, `data.to[].status` (`queued`) | V |
| Telnyx   | Per-message `webhook_url` in the send body; messaging profile URL as fallback                                                    | V      |
| Telnyx   | `messaging_profile_id` accepted in the send body when `from` is omitted                                                          | U      |
| Telnyx   | Error body `errors[].code`, `title`, `detail`                                                                                    | V      |
| Telnyx   | Inbound: `data.event_type == "message.received"`, `data.payload.id`, `payload.from.phone_number`, `payload.to[0].phone_number`, `payload.text` | V |
| Telnyx   | Delivery: `message.sent` (to status `sent`) and `message.finalized` (`payload.to[0].status`: `delivered`, `sending_failed`, `delivery_failed`, `delivery_unconfirmed`); `payload.id` equals the id of the send response | V (id equality U) |
| Telnyx   | Signature headers `telnyx-signature-ed25519` (base64) and `telnyx-timestamp`, signed string `{timestamp}|{raw_body}`, account public key (raw 32 bytes, base64); verify against the exact body bytes | V |
| Telnyx   | 300 second timestamp tolerance; DER public key fallback                                                                          | U (design choice) |
| Telnyx   | One profile webhook URL receives all event types; answer 2xx within 2 seconds                                                    | V      |

### Delivery status mapping

| Provider | Report                                                                                       | `DeliveryStatus` |
| -------- | -------------------------------------------------------------------------------------------- | ---------------- |
| Twilio   | `delivered`, `read`, `partially_delivered`                                                   | DELIVERED        |
| Twilio   | `undelivered`, `failed`, `canceled` (error text `Twilio error <ErrorCode>`)                  | FAILED           |
| Twilio   | `sent`                                                                                       | SENT             |
| Twilio   | `queued`, `accepted`, `scheduled`, `sending`, anything else                                  | ignored          |
| Vonage   | `delivered`                                                                                  | DELIVERED        |
| Vonage   | `failed`, `rejected`, `expired` (error text `Vonage error <err-code>`)                       | FAILED           |
| Vonage   | `accepted`, `buffered`, `unknown`                                                            | ignored          |
| Infobip  | status name `DELIVERED_TO_HANDSET`                                                           | DELIVERED        |
| Infobip  | status name `DELIVERED_TO_OPERATOR`                                                          | SENT             |
| Infobip  | group `UNDELIVERABLE`, `EXPIRED`, `REJECTED` (error text from `error.name`)                  | FAILED           |
| Infobip  | group `PENDING`                                                                              | ignored          |
| Telnyx   | `message.finalized` with `to[0].status == "delivered"`                                       | DELIVERED        |
| Telnyx   | `message.finalized` with `sending_failed` or `delivery_failed` (error text from `errors[0].title`) | FAILED     |
| Telnyx   | `message.sent`                                                                               | SENT             |
| Telnyx   | `delivery_unconfirmed`, other events                                                         | ignored          |

Sending marks a real-provider message `SENT` when the provider accepts it. A report can then move it to DELIVERED or FAILED (the existing transition table).

## Design Decisions

- **Per-field encryption.** Secret fields are Fernet tokens inside a JSONB object, other fields stay plaintext. A whole-blob token would need decryption to list, mask or merge credentials in the API, which contradicts Requirement 5.3. With per-field tokens only the Worker and the webhook decrypt. The cost is that Account SID, sender numbers, base URL and public key are readable in the database.
- **Secret token in the URL for Infobip (and Vonage without a signature secret).** Infobip's per-request webhooks carry no signature. An HMAC token derived from the provider id needs no stored value and no extra credential field. It leaks into access logs that record query strings, so the reverse proxy must not log them. It is rotated by recreating the provider.
- **Inbound accepted from any registered provider (Requirements 9.12, 10.6 and 10.7).** The webhook is not restricted to the preferred provider. It accepts a message from any provider of the institution identified by the URL when the authenticity check passes, so switching the preference never loses replies. The resolution mode follows the provider type that received the message: the Virtual route resolves by `(from, to)` through `Group.sender_address`, and real providers use the most recent outbound message to that phone within the institution. Status reports follow the same rule.
- **403 for unknown ids.** Unknown, malformed, removed and mismatched ids look the same as a failed signature, so the public routes are not an oracle for provider ids.
- **Institution scope in `apply_delivery_report` and the dedupe query.** Provider message ids are only unique per provider, so a global lookup would let one tenant touch another's messages.
- **Registry, not dependency injection.** Adapters are stateless; the HTTP client is injected into `send` for tests.
- **The Test Kit keeps the Virtual path.** The same signed webhook and the same `record_inbound_message`, now per institution.
- **No `provider_id` on `messages`.** Requirement 1 lists the columns of `providers` only. Reports are confined by institution and provider message id.
- **A dedicated frontend proxy.** See Frontend. Requirement 11.7 specifies this route, because the messaging proxy prefixes `/messaging/`.

## Error Handling

| Situation                                                             | Behaviour                                                                                              |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Non-admin or missing JWT on `/providers`                              | 401, `local: "permission"`                                                                             |
| Invalid, unknown or other-institution provider id                     | `success: false`, `Provider not found!`                                                                |
| Duplicate name (ignoring case)                                        | `success: false`, `A provider with this name already exists.`, nothing changes                         |
| Missing required credential or `required_any` group                   | `success: false`, names the field, nothing changes                                                     |
| Type outside the four real types, or `virtual` on create              | `success: false`, `Unsupported provider type.`                                                         |
| Infobip base URL not on the allow list                                | `success: false`, `Base URL must be an https Infobip API host.`                                        |
| PATCH or DELETE on `virtual`                                          | `success: false`, `The Virtual provider cannot be changed.` / `... removed.`                           |
| DELETE of the preferred provider                                      | `success: false`, provider kept                                                                        |
| `PROVIDER_ENCRYPTION_KEY` missing or invalid on create or update      | `success: false`, `PROVIDER_ENCRYPTION_KEY is not configured.`                                         |
| Unexpected error in a provider route                                  | `success: false`, `Something went wrong: <ExceptionClassName>`                                         |
| Worker: contact inactive or opted out                                 | No provider call, `FAILED`, `Contact is inactive or has opted out.`                                    |
| Worker: credentials undecryptable or key missing                      | That message `FAILED`, `Provider credentials are not available.`; Virtual messages continue            |
| Worker: provider rejects, times out or is unreachable                 | That message `FAILED` with the sanitised provider text (at most 255 characters); the chunk continues   |
| Worker: broker unavailable at dispatch                                | Logged, messages stay `PENDING`, request succeeds (unchanged)                                          |
| Webhook: unknown or removed provider, id or type mismatch, failed verification, bad signature | 403 `Forbidden.`, nothing read or stored                                              |
| Webhook: inbound through a registered provider that is not preferred  | Accepted and recorded like any other inbound message                                                   |
| Webhook: malformed payload, no conversation                           | 200, `success: false` (Twilio: empty TwiML)                                                            |
| Webhook: repeat of a recorded id or an already applied report         | 200, `success: true`, no second message                                                                |
| Webhook: report for an unknown message id                             | 200, `success: false`, `Message not found!`                                                            |
| Webhook: unexpected error                                             | 500, `Something went wrong: <ExceptionClassName>`, logged in full                                      |
| Test Kit reply while a real provider is preferred                     | Recorded through the Virtual webhook, like any other Virtual inbound message                           |

## Correctness Properties

*A property is a characteristic or behaviour that should hold true across all valid executions of a system. Properties are the bridge between the requirements and machine-verifiable guarantees.*

### Property 1: Secrets are encrypted at rest and round trip

For any provider type and any valid credentials, the stored JSON contains no plaintext value of a secret field, `decrypt_secrets(encrypt_secrets(x))` equals `x` for the secret fields, and non-secret fields are stored unchanged.

**Validates: Requirements 5.1**

### Property 2: Secrets never leak

For any provider type and credentials, no value of a secret field appears in any provider route response (list, create, update, select, delete, error paths), in any captured log record, in any webhook response, or in the `error` stored on a failed message. Secret fields are returned only as `MASK` or `""`.

**Validates: Requirements 5.2, 5.4, 8.5**

### Property 3: Updates keep blank secrets

For any stored credentials and any update payload, a secret that is blank or equal to `MASK` keeps its stored token byte for byte, a non-blank secret replaces it, and a non-secret field takes the new value. The type and the institution never change.

**Validates: Requirements 4.2, 4.3**

### Property 4: Invalid credentials change nothing

For any type string and any credentials, a type outside the four real types, a missing required field, a missing `required_any` group, or a value over the length limit returns `success: false` with a message that names the problem, and the providers table and the institution row are unchanged. Credentials that satisfy the descriptors are accepted.

**Validates: Requirements 3.6, 4.4, 4.5**

### Property 5: Infobip base URL allow list

For any string, the Infobip base URL validation accepts it if and only if it is an `https` URL without userinfo, port, path or query whose host matches `<id>.api.infobip.com` or the regional `api` host pattern. Scheme changes, userinfo, ports, paths and look-alike host suffixes are rejected.

**Validates: Requirements 4.6**

### Property 6: Names are unique per institution ignoring case

For any set of names and any letter-case or whitespace variants, creating or renaming a provider to a name that equals an existing name of the same institution ignoring case fails and changes nothing, while the same name in another institution succeeds.

**Validates: Requirements 1.3, 4.4**

### Property 7: Provider management is tenant isolated

For any two institutions and any provider of the second, an update, select or delete issued by the first returns `Provider not found!` and changes no row, and the first institution's list contains none of the second's providers. Any string that is not the id of one of its own providers behaves the same.

**Validates: Requirements 1.5, 2.3, 6.5**

### Property 8: Preferred provider invariant

For any sequence of create, update, select (including `virtual`) and delete operations, `institutions.preferred_provider_id` is NULL or the id of an existing provider of the same institution. Selecting sets it (NULL for Virtual), deleting the preferred provider fails and keeps it, deleting any other provider removes the row, and the list marks exactly one entry as preferred. Concurrent select and delete calls keep the invariant.

**Validates: Requirements 3.3, 6.1, 6.2, 6.3, 6.4, 6.6**

### Property 9: Pagination with the synthetic Virtual entry

For any number of providers and any page size, concatenating pages 1 to the last page yields `[virtual] + providers` ordered by `(created_at, id)` with no duplicate and no omission, each page has at most `page_size` items, `has_next` is true exactly when a later page has items, and the Virtual entry appears only on page 1.

**Validates: Requirements 3.1, 3.2**

### Property 10: Constant statement count

For any number of providers, messages, contacts, groups and conversations, the list route, one chunk of `send_pending_messages`, `record_inbound_message` and `apply_delivery_report` execute the same number of SQL statements.

**Validates: Requirements 3.4, 8.4, 12.3**

### Property 11: Outbound conversion

For any message and valid credentials of each real type, `convert_payload` produces a request whose destination, body, sender, authentication and status callback match the documented shape: Twilio uses `MessagingServiceSid` when set and `From` otherwise, Vonage and Infobip send the number without `+`, Telnyx uses `from` or the messaging profile, the status URL is present exactly when one is given, and the group sender address is never sent to a real provider.

**Validates: Requirements 7.2**

### Property 12: Send response parsing

For any documented success or error response of a provider, `parse_send_response` returns a `SendResult` with the provider's message id and `delivered=False`, or raises `ProviderSendError` for a rejection. The error text never contains a credential value and is at most 255 characters.

**Validates: Requirements 7.2, 8.3, 8.5**

### Property 13: Inbound conversion round trip

For any `InboundMessage` with a valid E.164 phone, rendering it with the fixture builder of a provider and converting it with `convert_webhook` yields the same neutral message, whatever the provider's number format (with or without `+`). `to_e164` is idempotent.

**Validates: Requirements 7.2**

### Property 14: Delivery status mapping

For any provider report, `convert_status` returns the `DeliveryStatus` of the mapping table, or no update for an ignored status, and never raises for an unknown status. For any sequence of reports, the stored status after `apply_delivery_report` is never moved backwards.

**Validates: Requirements 7.2, 9.9**

### Property 15: Webhook authenticity

For any body, URL, parameters, timestamp and secret, a request signed as the provider documents is accepted (Twilio against the SDK validator as oracle, Vonage with each algorithm, Telnyx with a generated Ed25519 key, the Virtual HMAC, the Infobip and Vonage URL token). Any change to the body, a parameter, the URL, the signature, the timestamp, the secret or the token makes the route answer 403 and store nothing.

**Validates: Requirements 7.3, 9.2, 9.4**

### Property 16: Webhook idempotency

For any provider and any inbound or status payload delivered n ≥ 1 times, every delivery answers successfully, exactly one inbound message with that provider message id exists, and the message statuses and broadcast counters equal the values after the first delivery.

**Validates: Requirements 9.6, 9.9**

### Property 17: Webhooks are confined to the institution of the provider

For any two institutions with overlapping phone numbers and provider message ids, an inbound or status webhook of a provider of the first never creates, reads or changes a conversation, message, contact or counter of the second, and a webhook whose provider id belongs to another institution, or whose type does not match the provider, answers 403 and stores nothing.

**Validates: Requirements 9.4, 9.10, 10.1**

### Property 18: Reply resolution

For any message history, a Virtual inbound lands in the conversation of the group whose sender address equals `to` within the institution, and is stored only for an active member (creating the conversation if needed). A real-provider inbound lands in the conversation of the outbound message with the greatest `(created_at, id)` sent to the phone within the institution, including equal timestamps and whichever provider sent it, and raises the expected error when there is none. The mode depends on the provider type that received the message, never on the preferred provider.

**Validates: Requirements 10.2, 10.3, 10.4, 10.6**

### Property 19: Send-time resolution and outcome mapping

For any set of pending messages in several institutions and any change of preferred provider before the task runs, each message is sent exactly once through the provider preferred at send time, Virtual messages use the group sender address and finish `DELIVERED`, real-provider messages finish `SENT`, an adapter error, an undecryptable credential or a missing key finishes that message only as `FAILED`, and the broadcast counters equal the sum over its messages.

**Validates: Requirements 8.2, 8.3, 8.5, 12.2**

### Property 20: Inbound accepted for any registered provider

For any institution with several registered providers and any choice of preferred provider (including Virtual), a correctly authenticated inbound webhook of every registered provider, preferred or not, is recorded, and the stored message and conversation do not depend on which provider is preferred. After a provider is removed, its inbound and status webhooks answer 403 and store nothing.

**Validates: Requirements 6.8, 9.4, 9.12, 10.6, 10.7**

## Testing Strategy

pytest with Hypothesis (at least 100 examples per property, tagged `Feature: multi-providers, Property N`). Database tests use the existing `db_session`, `api_db_override`, `statement_counter` and `session_scope` fixtures from `tests/conftest.py` (rolled-back transactions, `kiola_test` database). Outbound HTTP is tested with `httpx.Client(transport=httpx.MockTransport(handler))` injected into `send`, so no `respx` is needed. Files are named `tests/test_multi_providers_*.py`.

| Layer                         | Approach                                                                                                                         |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Crypto, masking, validation   | Properties 1 to 5 on pure functions, with a generated Fernet key per example                                                     |
| Service and API               | Properties 6 to 9 on `db_session` (stateful sequence test for Property 8); route examples for roles, envelopes and `local`        |
| Adapters                      | Properties 11 to 15 against fixtures in `tests/fixtures/multi_providers/{twilio,vonage,infobip,telnyx}.py`, each with `build_inbound`, `build_status`, `sign` and documented success and error responses |
| Twilio signature              | Own HMAC-SHA1 implementation compared with `twilio.request_validator.RequestValidator` as test oracle (dev dependency)           |
| Messaging service             | Properties 10, 16 to 20 with a fake registry adapter; two-session `concurrency` tests for `SKIP LOCKED` and the select/delete lock |
| Migration                     | Smoke test: upgrade, `ON DELETE SET NULL` behaviour, unique lower-name index                                                     |
| Test Kit                      | Example: a reply from a device lands in the conversation through the new Virtual URL, also while a real provider is preferred    |
| Cleanup                       | Smoke test that `app.integrations.sms` cannot be imported and `/webhooks/sms/inbound` answers 404                                |
| Twilio live                   | Manual script below (Trial account). Vonage, Infobip and Telnyx are contract-tested only                                         |
| Frontend                      | No test runner is configured. `npm run lint`, `tsc` and the manual script cover it                                               |

Property-based tests are not used for the HTTP wiring, the frontend, the migration or the provider APIs themselves; those use examples and the manual script.

## Manual Verification Script

Prerequisites: a Twilio Trial account with one number, a verified recipient phone (Trial can only message verified numbers and prefixes the text), a public HTTPS tunnel to the API (for example ngrok), and an institution admin account.

1. Set `PROVIDER_ENCRYPTION_KEY` (generated with the command in Settings), `PUBLIC_BASE_URL` (the tunnel origin) and `SMS_WEBHOOK_SIGNING_SECRET` in `backend/.env`. Run `alembic upgrade head`. Start the API, the worker and the frontend.
2. Log in as `admin`. Check that "Providers" appears in the menu, and log in as `operator` to check that it does not.
3. Open Providers > Listar. Expect one row, "Virtual (teste)", preferred, with no buttons.
4. Providers > Adicionar: choose Twilio, enter a name, Account SID, Auth Token and the number. Save. The dialog switches to edit mode with the two webhook URLs. Copy both. Reopen the provider and check that the Auth Token shows empty with the hint to keep it, and that the database `credentials` column holds a `gAAAA...` token for `auth_token` and no plaintext token.
5. In the Twilio console set the number's "A message comes in" webhook to the inbound URL (HTTP POST).
6. Try to create a second provider with the same name in another letter case: expect the duplicate message.
7. Click "Selecionar" on the Twilio provider. The row is marked preferred and shows only "Editar". Try to remove it through the API: expect refusal.
8. Create a group with the verified phone as a contact. From Mensagens, send a broadcast. Expect the phone to receive the SMS, the worker log to show one send, and the message to become `SENT`, then `DELIVERED` after Twilio posts to the status URL.
9. Reply from the phone. Expect the reply in Mensagens > Ver mensagens in the conversation of the last outbound message, and a TwiML 200 in the Twilio webhook log.
10. Send a forged request with `curl` and a wrong `X-Twilio-Signature` to the inbound URL: expect 403 and no new message. Replay a genuine request from the Twilio log: expect no second message.
11. Select "Virtual (teste)". As `admin`, open Mensagens > Testar (the link is hidden from operators), send a broadcast and reply from a virtual phone. Expect the full Test Kit flow.
12. With Virtual selected, reply again from the real phone. Expect the reply to be recorded, because the Twilio webhook accepts any registered provider, preferred or not.
13. Remove the Twilio provider once Virtual is selected. Expect the row to disappear and the inbound and status webhook URLs to answer 403.
14. Vonage, Infobip and Telnyx: create each with dummy credentials and check the dynamic form, masking and webhook URLs (Vonage and Infobip URLs end with `?token=`). Their traffic is covered by fixtures only.

## Known Limitations

These are accepted decisions, not open questions.

- **Fast delivery report race.** See Webhooks. A durable fix (an outbox, or committing the provider id per message) is outside this scope.
- **Resolution ambiguity.** For a real provider the most recent outbound message wins even when it failed or is still pending (Requirement 10.3). One real number cannot distinguish two groups of the same institution (Requirement 10.5).
- **Replies to an old provider after switching.** A reply that arrives at an old provider's number after the preference changed is recorded (Requirements 9.12 and 10.7). Because the fallback rule uses the most recent outbound message to that phone, it may attach the reply to a conversation whose last outbound message went through another provider. This is acceptable.
- **Unverified provider details.** The items marked U in the payload reference are confirmed live for Twilio only. The others are confirmed at first real use.
- **Sender address registration.** Trial and production senders need provider-side registration (10DLC, alphanumeric sender IDs). Kiola does not check it.
- **Vonage multi-part messages and concatenated inbound SMS** are not reassembled.
