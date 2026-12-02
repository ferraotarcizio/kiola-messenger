"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";

import { addCountry } from "@/lib/api/billing";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { WorldCountryOption } from "@/helpers/worldCountries";
import type { Country } from "@/types/billing";
import { CountrySelector } from "./CountrySelector";

const EMPTY_FORM = { name: "", code: "", currency_name: "", currency_code: "" };

interface AddCountryDialogProps {
  onClose: () => void;
  onCreated: (country: Country) => void;
}

/**
 * "Add country" dialog: centered card covering the full viewport
 * (including the dashboard menu/footer), opened from the countries list
 * page. While this dialog is shown, the list page renders only this
 * dialog — no backdrop overlay (per product requirement), and the list
 * content underneath is not rendered at all.
 */
export function AddCountryDialog({ onClose, onCreated }: AddCountryDialogProps) {
  const { countries: texts, common } = useDictionary();
  const [form, setForm] = useState(EMPTY_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  function handleCountrySelect(country: WorldCountryOption) {
    setForm({
      name: country.name,
      code: country.code,
      currency_name: country.currencyName,
      currency_code: country.currencyCode,
    });
  }

  async function handleSubmit() {
    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const result = await addCountry(form);
      if (result.success && result.data) {
        setSuccess(result.message);
        setForm(EMPTY_FORM);
        onCreated(result.data);
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center px-4">
      <div className="relative w-full max-w-lg rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={common.close}
          onClick={onClose}
          className="absolute right-4 top-4 text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        <h1 className="mb-6 text-center text-title text-blue-900">{texts.add}</h1>

        <div className="flex flex-col gap-5">
          <CountrySelector onSelect={handleCountrySelect} />

          <form
            className="flex flex-col gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              handleSubmit();
            }}
          >
            <TextField
              label={texts.fields.name}
              value={form.name}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
            />
            <TextField
              label={texts.fields.code}
              value={form.code}
              onChange={(event) => setForm((prev) => ({ ...prev, code: event.target.value }))}
            />
            <TextField
              label={texts.fields.currencyName}
              value={form.currency_name}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, currency_name: event.target.value }))
              }
            />
            <TextField
              label={texts.fields.currencyCode}
              value={form.currency_code}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, currency_code: event.target.value }))
              }
            />

            {error && (
              <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-caption text-error">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {success && (
              <div className="flex items-start gap-2 rounded-lg bg-primary/10 px-3 py-2 text-caption text-primary">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{success}</span>
              </div>
            )}

            <Button type="submit" variant="primary" loading={loading}>
              {texts.add}
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
