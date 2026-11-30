/** Types for the ai_infra module (mirrors backend `app/modules/ai_infra/schemas.py`). */

/** An AI model as shown to an admin. The API key is always the backend mask, never plaintext. */
export interface AiModel {
  id: string;
  display_name: string;
  model_name: string;
  /** Null means the OpenAI default endpoint. */
  base_url: string | null;
  api_key: string;
  is_preferred: boolean;
  created_at: string;
}

/** Payload of `POST /ai-infra/models`. */
export interface AiModelCreatePayload {
  display_name: string;
  model_name: string;
  api_key: string;
  /** Blank or absent means the OpenAI default. */
  base_url?: string;
}

/** Payload of `PATCH /ai-infra/models/{id}`; a blank or masked `api_key` keeps the stored key. */
export interface AiModelUpdatePayload {
  display_name?: string;
  model_name?: string;
  api_key?: string;
  base_url?: string;
}

/** Envelope without payload (select and delete). */
export interface AiModelActionResponse {
  success: boolean;
  message: string;
  local: string;
}
