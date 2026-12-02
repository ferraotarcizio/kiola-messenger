"use client";

import { InputHTMLAttributes, ReactNode } from "react";

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "className"> {
  label: ReactNode;
  error?: string;
}

/** Shared checkbox with a trailing label. */
export function Checkbox({ label, error, ...rest }: CheckboxProps) {
  return (
    <div className="flex flex-col gap-1">
      <label className="flex items-center gap-2 text-caption text-secondary">
        <input
          {...rest}
          type="checkbox"
          className="h-4 w-4 rounded border-neutral-300 text-primary focus:ring-primary-light"
        />
        {label}
      </label>
      {error && <span className="text-caption text-error">{error}</span>}
    </div>
  );
}
