"use client";

import { InputHTMLAttributes, TextareaHTMLAttributes, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { useDictionary } from "@/lib/i18n/I18nProvider";

type BaseProps = {
  label?: string;
  hint?: string;
  error?: string;
};

type InputVariant = BaseProps & {
  multiline?: false;
  type?: "text" | "email" | "password" | "number";
} & Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "className">;

type TextareaVariant = BaseProps & {
  multiline: true;
} & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "className">;

type TextFieldProps = InputVariant | TextareaVariant;

const FIELD_CLASSES =
  "w-full rounded-lg border bg-white px-3.5 py-2.5 text-body text-secondary shadow-sm placeholder:text-neutral-400 transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-primary-light/60 focus:border-primary disabled:cursor-not-allowed disabled:bg-neutral-100 disabled:text-neutral-500";

/** Props safe to spread on a <textarea>: `multiline` is only a switch of this component. */
function textareaProps(props: TextareaVariant) {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { multiline, ...rest } = props;
  return rest;
}

/** Shared text input. Covers text/email/password/number via `type`, and textarea via `multiline`. */
export function TextField(props: TextFieldProps) {
  const { label, hint, error } = props;
  const dictionary = useDictionary();
  const [showPassword, setShowPassword] = useState(false);

  const inputType = props.multiline ? undefined : (props as InputVariant).type ?? "text";
  const isPassword = inputType === "password";

  return (
    <div className="flex flex-col gap-1.5">
      {label && (
        <label className="text-caption font-bold text-neutral-700">{label}</label>
      )}

      {props.multiline ? (
        <textarea
          {...textareaProps(props as TextareaVariant)}
          placeholder={hint}
          className={`${FIELD_CLASSES} min-h-24 resize-none ${
            error ? "border-error focus:border-error focus:ring-error/30" : "border-neutral-300"
          }`}
        />
      ) : (
        <div className="relative">
          <input
            {...(props as InputVariant)}
            type={isPassword && showPassword ? "text" : inputType}
            placeholder={hint}
            className={`${FIELD_CLASSES} h-11 ${isPassword ? "pr-10" : ""} ${
              error ? "border-error focus:border-error focus:ring-error/30" : "border-neutral-300"
            }`}
          />

          {isPassword && (
            <button
              type="button"
              aria-label={showPassword ? dictionary.common.hidePassword : dictionary.common.showPassword}
              onClick={() => setShowPassword((prev) => !prev)}
              className="absolute right-3 top-1/2 -translate-y-1/2 cursor-pointer text-neutral-500 hover:text-neutral-700"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          )}
        </div>
      )}

      {error && <span className="text-caption text-error">{error}</span>}
    </div>
  );
}
