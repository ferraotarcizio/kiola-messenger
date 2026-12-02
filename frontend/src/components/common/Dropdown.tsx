"use client";

import { SelectHTMLAttributes } from "react";
import { useDictionary } from "@/lib/i18n/I18nProvider";

interface DropdownOption {
  value: string;
  label: string;
}

interface DropdownProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "className"> {
  label?: string;
  error?: string;
  options: DropdownOption[];
  /** Compact size: same height and font as `Button`, with reduced padding (e.g. list filters). */
  compact?: boolean;
}

/** Shared dropdown, wraps a native <select> (accessible by default). */
export function Dropdown({ label, error, options, compact = false, ...rest }: DropdownProps) {
  const dictionary = useDictionary();

  return (
    <div className="flex flex-col gap-1">
      {label && <label className="text-caption font-bold text-secondary">{label}</label>}

      <select
        {...rest}
        className={`w-full border text-secondary focus:outline-none focus:ring-2 focus:ring-primary-light border-neutral-300 ${
          compact ? "h-10 rounded-lg px-2 text-button font-normal" : "rounded-md px-3 py-2"
        } ${error ? "border-error" : ""}`}
      >
        <option value="" disabled>
          {dictionary.common.select}
        </option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>

      {error && <span className="text-caption text-error">{error}</span>}
    </div>
  );
}
