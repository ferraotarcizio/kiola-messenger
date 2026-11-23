/** Types for the providers module (mirrors backend `app/modules/providers/schemas.py`). */

/** Provider types that can be registered (the backend stores no row for `virtual`). */
export type ProviderType = "twilio" | "vonage" | "infobip" | "telnyx";

/** Descriptor of one credential field, used to build the dynamic form. */
export interface CredentialField {
  name: string;
  label: string;
  /** Secret values are masked in responses and rendered as password inputs. */
  secret: boolean;
  required: boolean;
  help: string;
}

/** One provider type with the credential fields its form needs. */
export interface ProviderTypeInfo {
  type: ProviderType;
  label: string;
  fields: CredentialField[];
  /** Groups of field names, of which at least one per group must be filled. */
  required_any: string[][];
}

/** Absolute webhook URLs the admin pastes into the provider console. */
export interface WebhookUrls {
  inbound: string;
  status: string;
}

/** A provider as shown to an institution admin (secrets masked). */
export interface Provider {
  /** UUID, or `"virtual"` for the implicit Virtual provider. */
  id: string;
  type: ProviderType | "virtual";
  name: string;
  is_virtual: boolean;
  is_preferred: boolean;
  /** Secret fields hold the backend mask (or "" when absent), never plaintext. */
  credentials: Record<string, string>;
  /** Null for Virtual, or when the backend has no `PUBLIC_BASE_URL`. */
  webhook_urls: WebhookUrls | null;
  /** Null for Virtual. */
  created_at: string | null;
}

/** Payload of `POST /providers`. */
export interface ProviderCreatePayload {
  type: ProviderType;
  name: string;
  credentials: Record<string, string>;
}

/** Payload of `PATCH /providers/{id}`; a blank or masked secret keeps its stored value. */
export interface ProviderUpdatePayload {
  name?: string;
  credentials?: Record<string, string>;
}

/** Envelope without payload (select and delete). */
export interface ProviderActionResponse {
  success: boolean;
  message: string;
  local: string;
}
