import worldCountries from "world-countries";
import { LOCALE_TAGS, type Locale } from "@/lib/i18n/config";

/** Flattened country option used by the country selector / autofill. */
export interface WorldCountryOption {
  /** The English common name. This is the name that is saved, whatever the language of the page. */
  name: string;
  code: string;
  currencyCode: string;
  currencyName: string;
  /** The name to show in each language (Portuguese when the data has it, English otherwise). */
  names: Record<Locale, string>;
}

/**
 * All world countries (ISO 3166-1), mapped to the flat shape consumed by
 * the "Select country" dropdown. Countries without a listed currency are
 * excluded, since the add-country form requires currency fields.
 */
const ALL_OPTIONS: WorldCountryOption[] = worldCountries
  .filter((country) => Object.keys(country.currencies ?? {}).length > 0)
  .map((country) => {
    const [currencyCode, currency] = Object.entries(country.currencies)[0];
    return {
      name: country.name.common,
      code: country.cca2,
      currencyCode,
      currencyName: currency.name,
      names: {
        en: country.name.common,
        pt: country.translations?.por?.common ?? country.name.common,
      },
    };
  });

const sortedByLocale = new Map<Locale, WorldCountryOption[]>();

/** Every option sorted alphabetically by the name shown in `locale`. */
export function getWorldCountryOptions(locale: Locale): WorldCountryOption[] {
  let options = sortedByLocale.get(locale);
  if (!options) {
    options = [...ALL_OPTIONS].sort((a, b) =>
      a.names[locale].localeCompare(b.names[locale], LOCALE_TAGS[locale]),
    );
    sortedByLocale.set(locale, options);
  }
  return options;
}

/** Looks up a world country option by its ISO 3166-1 alpha-2 code. */
export function findWorldCountryByCode(
  code: string,
): WorldCountryOption | undefined {
  return ALL_OPTIONS.find((option) => option.code === code);
}
