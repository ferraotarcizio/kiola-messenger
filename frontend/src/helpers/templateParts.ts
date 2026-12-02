/**
 * Splits a dictionary text that holds `{name}` placeholders into segments, so that a component can
 * put an element (a link) where a placeholder stands. Plain text is a string, a placeholder is an
 * object with its name. `"I accept the {terms} and the {privacy}"` gives
 * `["I accept the ", { name: "terms" }, " and the ", { name: "privacy" }]`.
 */
export type TemplatePart = string | { name: string };

export function splitTemplate(template: string): TemplatePart[] {
  // With one capture group, `split` puts the placeholder names at the odd positions.
  return template
    .split(/\{(\w+)\}/)
    .map((part, index): TemplatePart => (index % 2 === 1 ? { name: part } : part))
    .filter((part) => part !== "");
}
