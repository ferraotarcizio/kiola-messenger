"use client";

import { ChangeEvent, FormEvent, useEffect, useId, useRef, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Dropdown } from "@/components/common/Dropdown";
import { TextField } from "@/components/common/TextField";
import { createProvider, listProviderTypes, updateProvider } from "@/lib/api/providers";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import { interpolate } from "@/lib/i18n/format";
import type { CredentialField, Provider, ProviderTypeInfo } from "@/types/providers";

/** Constant the backend returns for a stored secret. It is never sent back. */
const SECRET_MASK = "********";
/** Time the "Copied" label stays on a copy button. */
const COPIED_LABEL_MS = 2000;

type WebhookKind = "inbound" | "status";

interface ProviderDetailsProps {
  /** Provider to edit. Without it the dialog adds a new provider. */
  provider?: Provider;
  /** Closes the dialog (X button, Escape or click outside the box). */
  onClose: () => void;
  /** Called with the saved provider and the backend message, so the list can refresh. */
  onSaved?: (provider: Provider, message: string) => void;
}

/**
 * Dialog to add or edit an SMS provider. The form is built from the credential descriptors of
 * the chosen type (`GET /providers/types`). Secret fields are never prefilled: a blank value
 * keeps the stored secret. After a create the dialog switches to edit mode and shows the
 * webhook URLs the admin has to paste into the provider console.
 */
export function ProviderDetails({ provider, onClose, onSaved }: ProviderDetailsProps) {
  const { providers, common } = useDictionary();
  const texts = providers.form;
  const webhookTexts = providers.webhooks;
  const localeTag = useLocaleTag();
  const unexpectedError = common.errors.unexpected;
  const uid = useId();
  const titleId = `${uid}-title`;
  const dialogRef = useRef<HTMLDivElement>(null);

  /** Message that asks for one field of a `required_any` group ("A or B"). */
  function groupMessage(labels: string[]): string {
    const fields = new Intl.ListFormat(localeTag, { type: "disjunction" }).format(labels);
    return interpolate(texts.groupRequired, { fields });
  }

  /** Saved provider shown by the dialog; set after a create or update. */
  const [current, setCurrent] = useState<Provider | undefined>(provider);
  const isEdit = current !== undefined;

  const [types, setTypes] = useState<ProviderTypeInfo[]>([]);
  const [typesLoading, setTypesLoading] = useState(true);
  const [typesError, setTypesError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [selectedType, setSelectedType] = useState("");
  const [name, setName] = useState(provider?.name ?? "");
  /** Values typed by the user. Fields not touched fall back to the saved provider (see `valueOf`). */
  const [typed, setTyped] = useState<Record<string, string>>({});

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  /** Inline errors keyed by field name, `name`, `type` or `group:<index>`. */
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const [copied, setCopied] = useState<WebhookKind | null>(null);
  const [copyError, setCopyError] = useState<string | null>(null);
  const copyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Loads the credential descriptors of every type, once per (re)try.
  useEffect(() => {
    let cancelled = false;

    listProviderTypes()
      .then((result) => {
        if (cancelled) return;
        if (!result.success || !result.data) {
          setTypesError(result.message);
        } else {
          setTypes(result.data);
        }
      })
      .catch((err) => {
        if (!cancelled) setTypesError(err instanceof Error ? err.message : unexpectedError);
      })
      .finally(() => {
        if (!cancelled) setTypesLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey, unexpectedError]);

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

  // Clears the "Copied" timer when the dialog unmounts.
  useEffect(
    () => () => {
      if (copyTimer.current) clearTimeout(copyTimer.current);
    },
    [],
  );

  const typeInfo = types.find((item) => item.type === (current?.type ?? selectedType));

  /** Stored value of a field: the mask for a stored secret, plaintext for the other fields. */
  function storedOf(field: CredentialField): string {
    return current?.credentials[field.name] ?? "";
  }

  /** Value shown in a field. Secrets start blank (the stored mask is shown as a placeholder). */
  function valueOf(field: CredentialField): string {
    if (field.name in typed) return typed[field.name];
    return field.secret ? "" : storedOf(field);
  }

  /** True when the field holds a value now, or keeps a stored secret. */
  function isFilled(field: CredentialField): boolean {
    if (valueOf(field).trim() !== "") return true;
    return field.secret && storedOf(field) !== "";
  }

  function clearFeedback() {
    setError(null);
    setSuccess(null);
    setFieldErrors({});
  }

  function handleTypeChange(event: ChangeEvent<HTMLSelectElement>) {
    setSelectedType(event.target.value);
    setTyped({});
    clearFeedback();
  }

  function handleFieldChange(fieldName: string, value: string) {
    setTyped((prev) => ({ ...prev, [fieldName]: value }));
    setFieldErrors((prev) => {
      if (!prev[fieldName]) return prev;
      const next = { ...prev };
      delete next[fieldName];
      return next;
    });
  }

  /** Checks the form before the request. Returns inline errors, empty when valid. */
  function validate(info: ProviderTypeInfo): Record<string, string> {
    const errors: Record<string, string> = {};
    if (!name.trim()) errors.name = texts.nameRequired;

    const grouped = new Set(info.required_any.flat());
    for (const field of info.fields) {
      if (field.required && !grouped.has(field.name) && !isFilled(field)) {
        errors[field.name] = interpolate(texts.fieldRequired, { label: field.label });
      }
    }

    info.required_any.forEach((group, index) => {
      const fields = info.fields.filter((field) => group.includes(field.name));
      if (!fields.some(isFilled)) {
        errors[`group:${index}`] = groupMessage(fields.map((field) => field.label));
      }
    });
    return errors;
  }

  /**
   * Shows a backend message next to the field it names (the backend quotes the field label),
   * or in the banner when it names none.
   */
  function showBackendError(message: string, info: ProviderTypeInfo) {
    const named = [...info.fields]
      .sort((a, b) => b.label.length - a.label.length)
      .find((field) => message.includes(field.label));
    if (named) {
      setFieldErrors({ [named.name]: message });
    } else if (/\bname\b/i.test(message)) {
      setFieldErrors({ name: message });
    } else {
      setError(message);
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    clearFeedback();

    if (!typeInfo) {
      setFieldErrors({ type: texts.typeRequired });
      return;
    }
    const errors = validate(typeInfo);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    // A blank or masked secret means "keep": it is sent as "" and never as the mask.
    const credentials: Record<string, string> = {};
    for (const field of typeInfo.fields) {
      let value = valueOf(field).trim();
      if (field.secret && value === SECRET_MASK) value = "";
      if (isEdit || value !== "") credentials[field.name] = value;
    }

    setLoading(true);
    try {
      const result = current
        ? await updateProvider(current.id, { name: name.trim(), credentials })
        : await createProvider({
            type: typeInfo.type,
            name: name.trim(),
            credentials,
          });

      if (!result.success || !result.data) {
        showBackendError(result.message, typeInfo);
        return;
      }

      // Switch to edit mode on the saved provider: its masked values and URLs are shown.
      setCurrent(result.data);
      setName(result.data.name);
      setTyped({});
      setSuccess(result.message);
      onSaved?.(result.data, result.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : unexpectedError);
    } finally {
      setLoading(false);
    }
  }

  async function handleCopy(kind: WebhookKind, url: string) {
    setCopyError(null);
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      setCopyError(webhookTexts.copyFailed);
      return;
    }
    setCopied(kind);
    if (copyTimer.current) clearTimeout(copyTimer.current);
    copyTimer.current = setTimeout(() => setCopied(null), COPIED_LABEL_MS);
  }

  function handleClose() {
    if (!loading) onClose();
  }

  const webhookUrls = current?.webhook_urls ?? null;
  /** Types with a token (Vonage, Infobip) carry a secret in the URL query. */
  const urlsHaveToken = webhookUrls
    ? [webhookUrls.inbound, webhookUrls.status].some((url) => url.includes("token="))
    : false;

  const webhookSection = current && (
    <section className="flex flex-col gap-3 border-t border-neutral-100 pt-4" aria-label={webhookTexts.title}>
      <h2 className="text-title text-secondary">{webhookTexts.title}</h2>

      {webhookUrls ? (
        <>
          <p className="text-body text-neutral-700">{webhookTexts.intro}</p>

          {(
            [
              ["inbound", webhookTexts.inbound, webhookUrls.inbound],
              ["status", webhookTexts.status, webhookUrls.status],
            ] as const
          ).map(([kind, label, url]) => (
            <div key={kind} className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <TextField label={label} aria-label={label} value={url} readOnly />
              </div>
              <Button
                type="button"
                variant="action"
                aria-label={interpolate(webhookTexts.copyLabel, { label })}
                onClick={() => handleCopy(kind, url)}
                className="mb-1.5 shrink-0"
              >
                {copied === kind ? webhookTexts.copied : webhookTexts.copy}
              </Button>
            </div>
          ))}

          {copyError && (
            <p role="alert" className="text-body text-error">
              {copyError}
            </p>
          )}

          {urlsHaveToken && (
            <div
              role="note"
              className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-body text-amber-700"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{webhookTexts.tokenWarning}</span>
            </div>
          )}
        </>
      ) : (
        <div
          role="note"
          className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-body text-amber-700"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{webhookTexts.unavailable}</span>
        </div>
      )}
    </section>
  );

  const fields = typeInfo && (
    <>
      {typeInfo.required_any.length > 0 && (
        <div className="flex flex-col gap-1" aria-label={texts.alternativeFields}>
          {typeInfo.required_any.map((group, index) => {
            const labels = typeInfo.fields
              .filter((field) => group.includes(field.name))
              .map((field) => field.label);
            const groupError = fieldErrors[`group:${index}`];
            return (
              <p
                key={group.join("|")}
                role={groupError ? "alert" : undefined}
                className={`text-body ${groupError ? "text-error" : "text-neutral-500"}`}
              >
                {groupError ?? groupMessage(labels)}
              </p>
            );
          })}
        </div>
      )}

      {typeInfo.fields.map((field) => {
        const stored = storedOf(field);
        const fieldId = `${uid}-${field.name}`;
        const required = field.required && !typeInfo.required_any.flat().includes(field.name);
        const hint =
          field.secret && stored
            ? interpolate(texts.keepSecretHint, { value: stored })
            : undefined;
        return (
          <div key={field.name} className="flex flex-col gap-1">
            <TextField
              id={fieldId}
              type={field.secret ? "password" : "text"}
              label={required ? `${field.label} *` : field.label}
              aria-label={field.label}
              aria-describedby={field.help ? `${fieldId}-help` : undefined}
              aria-required={required}
              hint={hint}
              value={valueOf(field)}
              maxLength={255}
              autoComplete="off"
              error={fieldErrors[field.name]}
              disabled={loading}
              onChange={(event) => handleFieldChange(field.name, event.target.value)}
            />
            {field.help && (
              <p id={`${fieldId}-help`} className="text-body text-neutral-500">
                {field.help}
              </p>
            )}
          </div>
        );
      })}
    </>
  );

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

          {success && (
            <div
              role="status"
              className="flex items-start gap-2 rounded-lg bg-success/10 px-3 py-2 text-body text-success"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          {(error || typesError) && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error ?? typesError}</span>
            </div>
          )}

          {typesError && (
            <Button
              type="button"
              variant="action"
              onClick={() => {
                setTypesError(null);
                setTypesLoading(true);
                setReloadKey((key) => key + 1);
              }}
            >
              {common.retry}
            </Button>
          )}

          {typesLoading && (
            <p role="status" className="text-center text-body text-neutral-500">
              {texts.loadingTypes}
            </p>
          )}

          {!typesLoading && !typesError && (
            <>
              {isEdit ? (
                <TextField
                  label={common.type}
                  aria-label={texts.typeLabel}
                  value={typeInfo?.label ?? current?.type ?? ""}
                  readOnly
                  disabled
                />
              ) : (
                <Dropdown
                  label={texts.typeLabel}
                  aria-label={texts.typeLabel}
                  value={selectedType}
                  disabled={loading}
                  error={fieldErrors.type}
                  options={types.map((item) => ({ value: item.type, label: item.label }))}
                  onChange={handleTypeChange}
                />
              )}

              {typeInfo && (
                <>
                  <TextField
                    label={`${common.name} *`}
                    aria-label={texts.nameLabel}
                    aria-required
                    hint={texts.nameHint}
                    value={name}
                    maxLength={100}
                    error={fieldErrors.name}
                    disabled={loading}
                    onChange={(event) => {
                      setName(event.target.value);
                      setFieldErrors((prev) => ({ ...prev, name: "" }));
                    }}
                  />
                  {fields}
                </>
              )}

              {typeInfo && (
                <Button type="submit" variant="primary" loading={loading}>
                  {isEdit ? common.update : common.add}
                </Button>
              )}

              {webhookSection}
            </>
          )}
        </form>
      </div>
    </div>
  );
}
