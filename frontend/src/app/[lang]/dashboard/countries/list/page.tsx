"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Confirmation } from "@/components/common/Confirmation";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { deactivateCountry, listCountries, reactivateCountry } from "@/lib/api/billing";
import type { Country } from "@/types/billing";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

export default function ListCountriesPage() {
  const localePath = useLocalePath();
  const { countries: texts, common } = useDictionary();
  const unexpectedError = common.errors.unexpected;
  const columns: ListItemColumn<Country>[] = [
    { label: common.country, render: (c) => c.name },
    { label: texts.columns.code, render: (c) => c.code },
    { label: texts.fields.currencyCode, render: (c) => c.currency_code },
    { label: texts.fields.currencyName, render: (c) => c.currency_name },
  ];
  const [countries, setCountries] = useState<Country[]>([]);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pendingCountry, setPendingCountry] = useState<Country | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const result = await listCountries();
        setCountries(result.data ?? []);
      } catch (err) {
        setError(err instanceof Error ? err.message : unexpectedError);
      }
    }
    load();
  }, [unexpectedError]);

  async function handleToggleStatus(country: Country) {
    setLoadingId(country.id);
    setError(null);

    try {
      const result =
        country.status === "active"
          ? await deactivateCountry(country.id)
          : await reactivateCountry(country.id);

      if (result.success && result.data) {
        setCountries((prev) =>
          prev.map((c) => (c.id === country.id ? (result.data as Country) : c)),
        );
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : unexpectedError);
    } finally {
      setLoadingId(null);
    }
  }

  function getActions(country: Country): ListItemAction[] {
    return [
      {
        label: country.status === "active" ? common.deactivate : common.activate,
        onClick: () => setPendingCountry(country),
        loading: loadingId === country.id,
      },
    ];
  }

  async function handleConfirm() {
    if (!pendingCountry) return;
    await handleToggleStatus(pendingCountry);
    setPendingCountry(null);
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between">
        <h1 className="text-title text-secondary">{texts.title}</h1>
        <Link href={localePath("/dashboard/countries/add")}>
          <Button
            type="button"
            variant="text"
            className="border border-primary shadow-none hover:bg-primary/5"
          >
            {texts.add}
          </Button>
        </Link>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-caption text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={countries}
        getKey={(country) => country.id}
        getActions={getActions}
        columns={columns}
      />

      <Confirmation
        open={pendingCountry !== null}
        text={
          pendingCountry?.status === "active"
            ? texts.confirmDeactivate
            : texts.confirmActivate
        }
        onConfirm={handleConfirm}
        onCancel={() => setPendingCountry(null)}
        loading={pendingCountry !== null && loadingId === pendingCountry.id}
      />
    </div>
  );
}
