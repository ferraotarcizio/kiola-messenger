/**
 * Text and number helpers for the dictionaries.
 * Every formatter takes the locale tag of the page (`pt-PT` or `en-GB`): no call has a fixed locale.
 */

export type TextValues = Record<string, string | number>;

/** A text that depends on a quantity. `other` is required, the other forms are optional. */
export type PluralEntry = { other: string } & Partial<
  Record<Exclude<Intl.LDMLPluralRule, "other">, string>
>;

/** Replaces `{name}` placeholders. A placeholder with no value is left as written. */
export function interpolate(template: string, values?: TextValues): string {
  if (!values) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}

/**
 * Picks the form of a text for a quantity with `Intl.PluralRules`, then fills the placeholders.
 * `{count}` is always available, formatted for the locale.
 */
export function pluralise(
  tag: string,
  entry: PluralEntry,
  count: number,
  values?: TextValues,
): string {
  const category = new Intl.PluralRules(tag).select(count);
  const template = entry[category] ?? entry.other;
  return interpolate(template, { count: formatNumber(tag, count), ...values });
}

export function formatNumber(tag: string, value: number): string {
  return new Intl.NumberFormat(tag).format(value);
}

type DateInput = Date | string | number;

export function formatDate(
  tag: string,
  value: DateInput,
  options?: Intl.DateTimeFormatOptions,
): string {
  return new Intl.DateTimeFormat(tag, options).format(new Date(value));
}

export function formatTime(
  tag: string,
  value: DateInput,
  options: Intl.DateTimeFormatOptions = { hour: "2-digit", minute: "2-digit" },
): string {
  return new Intl.DateTimeFormat(tag, options).format(new Date(value));
}

export function formatDateTime(
  tag: string,
  value: DateInput,
  options: Intl.DateTimeFormatOptions = { dateStyle: "short", timeStyle: "short" },
): string {
  return new Intl.DateTimeFormat(tag, options).format(new Date(value));
}
