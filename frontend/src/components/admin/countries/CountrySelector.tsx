"use client";

import { useState } from "react";
import { Dropdown } from "@/components/common/Dropdown";
import {
  findWorldCountryByCode,
  WORLD_COUNTRY_OPTIONS,
  type WorldCountryOption,
} from "@/helpers/worldCountries";

interface CountrySelectorProps {
  onSelect: (country: WorldCountryOption) => void;
}

/**
 * "Selecionar país" dropdown listing every world country (ISO 3166-1).
 * On selection, calls `onSelect` with the country's name, ISO alpha-2
 * code, and primary currency code/name, so the caller can autofill the
 * add-country form. Controlled component: keeps its own selected code in
 * state so the <select> always reflects the last choice.
 */
export function CountrySelector({ onSelect }: CountrySelectorProps) {
  const [selectedCode, setSelectedCode] = useState("");

  const options = WORLD_COUNTRY_OPTIONS.map((country) => ({
    value: country.code,
    label: country.name,
  }));

  return (
    <Dropdown
      label="Selecionar país"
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
