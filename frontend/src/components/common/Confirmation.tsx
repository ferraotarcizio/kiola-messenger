"use client";

import { Button } from "@/components/common/Button";
import { useDictionary } from "@/lib/i18n/I18nProvider";

interface ConfirmationProps {
  open: boolean;
  text: string;
  onConfirm: () => void;
  onCancel: () => void;
  loading?: boolean;
}

/**
 * Reusable confirmation modal. Not a route — rendered conditionally by the
 * caller (controlled via `open`). Use before executing destructive or
 * important actions (e.g. activate/deactivate a resource).
 */
export function Confirmation({ open, text, onConfirm, onCancel, loading = false }: ConfirmationProps) {
  const dictionary = useDictionary();

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
      onClick={onCancel}
    >
      <div
        className="w-full max-w-sm rounded-lg bg-white p-6 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <p className="text-caption text-secondary">{text}</p>

        <div className="mt-6 flex justify-end gap-2">
          <Button type="button" variant="text" onClick={onCancel} disabled={loading}>
            {dictionary.common.cancel}
          </Button>
          <Button type="button" variant="action" onClick={onConfirm} loading={loading}>
            {dictionary.common.confirm}
          </Button>
        </div>
      </div>
    </div>
  );
}
