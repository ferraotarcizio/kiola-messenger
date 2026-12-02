"use client";

import { Button } from "@/components/common/Button";
import { useDictionary } from "@/lib/i18n/I18nProvider";

interface DialogoProps {
  open: boolean;
  title?: string;
  text: string;
  onClose: () => void;
}

/**
 * Reusable information modal: shows a text and an "OK" button. Closes with "OK" or
 * by clicking outside the box. Controlled by the caller through `open`.
 */
export function Dialogo({ open, title, text, onClose }: DialogoProps) {
  const dictionary = useDictionary();

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="w-full max-w-sm rounded-lg bg-white p-6 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        {title && <h2 className="mb-2 text-title text-secondary">{title}</h2>}
        <p className="whitespace-pre-line break-words text-body text-secondary">{text}</p>

        <div className="mt-6 flex justify-end">
          <Button type="button" variant="action" onClick={onClose}>
            {dictionary.common.ok}
          </Button>
        </div>
      </div>
    </div>
  );
}
