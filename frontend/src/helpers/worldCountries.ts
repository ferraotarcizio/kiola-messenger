import worldCountries from "world-countries";

/** Flattened country option used by the country selector / autofill. */
export interface WorldCountryOption {
  name: string;
  code: string;
  currencyCode: string;
  currencyName: string;
}

/**
 * All world countries (ISO 3166-1), mapped to the flat shape consumed by
 * the "Selecionar país" dropdown. Countries without a listed currency are
 * excluded, since the add-country form requires currency fields.
 * Sorted alphabetically by common name.
 */
export const WORLD_COUNTRY_OPTIONS: WorldCountryOption[] = worldCountries
  .filter((country) => Object.keys(country.currencies ?? {}).length > 0)
  .map((country) => {
    const [currencyCode, currency] = Object.entries(country.currencies)[0];
    return {
      name: country.name.common,
      code: country.cca2,
      currencyCode,
      currencyName: currency.name,
    };
  })
  .sort((a, b) => a.name.localeCompare(b.name));

/** Looks up a world country option by its ISO 3166-1 alpha-2 code. */
export function findWorldCountryByCode(
  code: string,
): WorldCountryOption | undefined {
  return WORLD_COUNTRY_OPTIONS.find((option) => option.code === code);
}
