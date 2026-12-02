"use client";

import { useState, type HTMLAttributes } from "react";
import { AlertCircle, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { useDictionary } from "@/lib/i18n/I18nProvider";

export interface ProfileField {
  key: string;
  label: string;
  value: string;
  /** Only editable fields can be changed; the others are shown disabled. */
  editable: boolean;
  multiline?: boolean;
  inputMode?: HTMLAttributes<HTMLInputElement>["inputMode"];
}

type SubmitOutcome = Promise<{ success: boolean; message: string }>;

interface UpdateProfileProps {
  fields: ProfileField[];
  onClose: () => void;
  /** Receives only the editable fields that changed. Returns the outcome; on success the dialog closes. */
  onSubmit: (changes: Record<string, string>) => SubmitOutcome;
}

/**
 * "Edit profile" dialog: shows every profile field, but only the ones with
 * `editable = true` can be changed. The caller performs the update.
 */
export function UpdateProfile({ fields, onClose, onSubmit }: UpdateProfileProps) {
  const dictionary = useDictionary();
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((field) => [field.key, field.value])),
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const changes = Object.fromEntries(
    fields
      .filter((field) => field.editable && values[field.key] !== field.value)
      .map((field) => [field.key, values[field.key]]),
  );
  const hasChanges = Object.keys(changes).length > 0;

  async function handleSubmit() {
    if (!hasChanges) return;

    setLoading(true);
    setError(null);

    try {
      const result = await onSubmit(changes);
      if (result.success) {
        onClose();
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative max-h-[90vh] w-full max-w-md overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={dictionary.common.close}
          onClick={onClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        <h1 className="mb-6 text-center text-title text-blue-900">{dictionary.common.editProfile}</h1>

        <form
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            handleSubmit();
          }}
        >
          {fields.map((field) =>
            field.multiline ? (
              <TextField
                key={field.key}
                multiline
                label={field.label}
                disabled={!field.editable}
                value={values[field.key]}
                onChange={(e) => setValues((prev) => ({ ...prev, [field.key]: e.target.value }))}
              />
            ) : (
              <TextField
                key={field.key}
                label={field.label}
                inputMode={field.inputMode}
                disabled={!field.editable}
                value={values[field.key]}
                onChange={(e) => setValues((prev) => ({ ...prev, [field.key]: e.target.value }))}
              />
            ),
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-caption text-error">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <Button type="submit" variant="primary" disabled={!hasChanges} loading={loading}>
            {dictionary.common.update}
          </Button>
        </form>
      </div>
    </div>
  );
}
