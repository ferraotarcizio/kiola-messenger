"use client";

import { useState } from "react";
import { Dropdown } from "@/components/common/Dropdown";
import { useDictionary, useLocale } from "@/lib/i18n/I18nProvider";
import {
  findWorldCountryByCode,
  getWorldCountryOptions,
  type WorldCountryOption,
} from "@/helpers/worldCountries";

interface CountrySelectorProps {
  onSelect: (country: WorldCountryOption) => void;
}

/**
 * "Select country" dropdown listing every world country (ISO 3166-1).
 * On selection, calls `onSelect` with the country's English name (the one that is saved), ISO alpha-2
 * code, and primary currency code/name, so the caller can autofill the
 * add-country form. Controlled component: keeps its own selected code in
 * state so the <select> always reflects the last choice.
 */
export function CountrySelector({ onSelect }: CountrySelectorProps) {
  const { countries: texts } = useDictionary();
  const locale = useLocale();
  const [selectedCode, setSelectedCode] = useState("");

  const options = getWorldCountryOptions(locale).map((country) => ({
    value: country.code,
    label: country.names[locale],
  }));

  return (
    <Dropdown
      label={texts.selector}
      options={options}
      value={selectedCode}
      onChange={(event) => {
        const code = event.target.value;
        setSelectedCode(code);

        const country = findWorldCountryByCode(code);
        if (country) {
          onSelect(country);
        }
      }}
    />
  );
}
