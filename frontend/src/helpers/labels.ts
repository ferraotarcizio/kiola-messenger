/**
 * The translated name of an API value (a status, a type), looked up by the value itself.
 * An unknown value is shown as received, so a new backend value never leaves a blank.
 */
export function labelFor(labels: Readonly<Record<string, string>>, value: string): string {
  return Object.hasOwn(labels, value) ? labels[value] : value;
}
