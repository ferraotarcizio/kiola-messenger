"use client";

import { useState } from "react";
import { AlertCircle, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { searchUsers } from "@/lib/api/operators";
import type { SearchedUser } from "@/types/institutions";
import type { Pagination } from "@/types/pagination";

interface SearchUserDialogProps {
  onClose: () => void;
  /** Called with the searched name and the first page of matching operators; the caller then closes the dialog. */
  onResults: (name: string, users: SearchedUser[], pagination: Pagination | null) => void;
}

/**
 * "Pesquisar operador" dialog: captures a name and calls the search endpoint.
 * Only captures and searches; the results are listed by the caller.
 */
export function SearchUserDialog({ onClose, onResults }: SearchUserDialogProps) {
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const trimmedName = name.trim();

  async function handleSubmit() {
    if (!trimmedName) return;

    setLoading(true);
    setError(null);

    try {
      const result = await searchUsers(trimmedName, 1);
      if (result.success) {
        onResults(trimmedName, result.data ?? [], result.pagination);
        onClose();
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative w-full max-w-md rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label="Fechar"
          onClick={onClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        <h1 className="mb-6 text-center text-base font-bold text-blue-900">Pesquisar operador</h1>

        <form
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            handleSubmit();
          }}
        >
          <TextField
            hint="Insira o nome"
            autoComplete="off"
            autoFocus
            maxLength={150}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />

          {error && (
            <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-sm text-error">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <Button type="submit" variant="primary" disabled={!trimmedName} loading={loading}>
            Pesquisar
          </Button>
        </form>
      </div>
    </div>
  );
}
