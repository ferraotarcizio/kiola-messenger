"use client";

import { FormEvent, useEffect, useId, useRef, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { createAiModel, updateAiModel } from "@/lib/api/ai-infra";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { AiModel } from "@/types/ai-infra";

/** Constant the backend returns for a stored API key. It is never sent back. */
const KEY_MASK = "********";
const OPENAI_URL = "https://api.openai.com/v1";

type FieldName = "displayName" | "modelName" | "apiKey" | "baseUrl";

interface AddAiProviderProps {
  /** Model to edit. Without it the dialog adds a new model. */
  model?: AiModel;
  /** Closes the dialog (Cancel, X button, Escape or click outside the box). */
  onClose: () => void;
  /** Called with the saved model and the backend message, so the list can refresh. */
  onSaved?: (model: AiModel, message: string) => void;
}

/** Puts a backend message next to the field it names, or in the banner when it names none. */
function fieldOfMessage(message: string): FieldName | null {
  if (/display name|already exists/i.test(message)) return "displayName";
  if (/model name/i.test(message)) return "modelName";
  if (/api key/i.test(message)) return "apiKey";
  if (/\burl\b/i.test(message)) return "baseUrl";
  return null;
}

/**
 * Dialog to add or edit an AI model (Display name, Model name, API key and an optional URL).
 * When editing, the API key shows the mask. Focusing it clears it so a new key can be typed, and
 * leaving it blank or unchanged keeps the stored key. The eye of the password field only shows
 * what the user typed: the stored key never reaches the browser.
 */
export function AddAiProvider({ model, onClose, onSaved }: AddAiProviderProps) {
  const { aiModels, common } = useDictionary();
  const texts = aiModels.form;
  const uid = useId();
  const titleId = `${uid}-title`;
  const dialogRef = useRef<HTMLDivElement>(null);
  const isEdit = model !== undefined;

  const [displayName, setDisplayName] = useState(model?.display_name ?? "");
  const [modelName, setModelName] = useState(model?.model_name ?? "");
  const [apiKey, setApiKey] = useState(isEdit ? KEY_MASK : "");
  const [baseUrl, setBaseUrl] = useState(model?.base_url ?? "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<FieldName, string>>>({});

  // Focus moves into the dialog on open, so keyboard and screen reader users start inside it.
  useEffect(() => {
    dialogRef.current?.focus();
  }, []);

  // Escape closes the dialog, except while a request is running.
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !loading) onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [loading, onClose]);

  function clearError(field: FieldName) {
    setFieldErrors((prev) => (prev[field] ? { ...prev, [field]: undefined } : prev));
  }

  function validate(): Partial<Record<FieldName, string>> {
    const errors: Partial<Record<FieldName, string>> = {};
    if (!displayName.trim()) errors.displayName = texts.displayNameRequired;
    if (!modelName.trim()) errors.modelName = texts.modelNameRequired;
    if (!isEdit && !apiKey.trim()) errors.apiKey = texts.apiKeyRequired;
    return errors;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setFieldErrors({});
    const errors = validate();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }
    // A blank or masked key means "keep": it is sent as "" and never as the mask.
    const key = apiKey.trim() === KEY_MASK ? "" : apiKey.trim();
    setLoading(true);
    try {
      const result = model
        ? await updateAiModel(model.id, {
            display_name: displayName.trim(),
            model_name: modelName.trim(),
            api_key: key,
            base_url: baseUrl.trim(),
          })
        : await createAiModel({
            display_name: displayName.trim(),
            model_name: modelName.trim(),
            api_key: key,
            base_url: baseUrl.trim(),
          });
      if (!result.success || !result.data) {
        const field = fieldOfMessage(result.message);
        if (field) setFieldErrors({ [field]: result.message });
        else setError(result.message);
        return;
      }
      onSaved?.(result.data, result.message);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  function handleClose() {
    if (!loading) onClose();
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) handleClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20 focus:outline-none"
      >
        <button
          type="button"
          aria-label={common.close}
          onClick={handleClose}
          disabled={loading}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600 disabled:cursor-not-allowed"
        >
          <X className="h-5 w-5" />
        </button>
        <form className="flex flex-col gap-4" onSubmit={handleSubmit} noValidate>
          <h1 id={titleId} className="text-center text-title text-secondary">
            {isEdit ? texts.editTitle : texts.addTitle}
          </h1>
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          <TextField
            label={`${texts.displayName} *`}
            aria-label={texts.displayName}
            aria-required
            hint={texts.displayNameHint}
            value={displayName}
            maxLength={100}
            error={fieldErrors.displayName}
            disabled={loading}
            onChange={(event) => {
              setDisplayName(event.target.value);
              clearError("displayName");
            }}
          />
          <TextField
            label={`${texts.modelName} *`}
            aria-label={texts.modelName}
            aria-required
            hint={texts.modelNameHint}
            value={modelName}
            maxLength={100}
            error={fieldErrors.modelName}
            disabled={loading}
            onChange={(event) => {
              setModelName(event.target.value);
              clearError("modelName");
            }}
          />
          <div className="flex flex-col gap-1">
            <TextField
              type="password"
              label={isEdit ? texts.apiKey : `${texts.apiKey} *`}
              aria-label={texts.apiKey}
              aria-required={!isEdit}
              aria-describedby={isEdit ? `${uid}-key-help` : undefined}
              hint={isEdit ? undefined : "sk-..."}
              value={apiKey}
              maxLength={512}
              autoComplete="new-password"
              error={fieldErrors.apiKey}
              disabled={loading}
              onFocus={() => {
                // The mask stands for a key the browser never has: clear it to type a new one.
                if (isEdit && apiKey === KEY_MASK) setApiKey("");
              }}
              onBlur={() => {
                if (isEdit && apiKey.trim() === "") setApiKey(KEY_MASK);
              }}
              onChange={(event) => {
                setApiKey(event.target.value);
                clearError("apiKey");
              }}
            />
            {isEdit && (
              <p id={`${uid}-key-help`} className="text-body text-neutral-500">
                {texts.apiKeyKeep}
              </p>
            )}
          </div>
          <TextField
            label={texts.url}
            aria-label={texts.urlLabel}
            hint={OPENAI_URL}
            value={baseUrl}
            maxLength={500}
            autoComplete="off"
            error={fieldErrors.baseUrl}
            disabled={loading}
            onChange={(event) => {
              setBaseUrl(event.target.value);
              clearError("baseUrl");
            }}
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="text" onClick={handleClose} disabled={loading}>
              {common.cancel}
            </Button>
            <Button type="submit" variant="primary" loading={loading}>
              {isEdit ? common.save : common.add}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
