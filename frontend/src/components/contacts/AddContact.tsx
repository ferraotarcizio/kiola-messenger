"use client";

import { useState } from "react";
import { AlertCircle, Plus, Trash2, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { createContactsBulk } from "@/lib/api/messaging";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { ContactBulkResult } from "@/types/messaging";

/** Same limit as the backend bulk route. */
const MAX_ROWS = 200;

interface Row {
  key: number;
  phone: string;
  full_name: string;
  notes: string;
}

type RowResult = Pick<ContactBulkResult, "status" | "message">;

interface AddContactProps {
  /** Closes the dialog (the X button, and automatically when every contact was saved). */
  onClose: () => void;
  /** Called after a request that created contacts (e.g. to refresh a list). */
  onDone?: () => void;
}

/** Row keys only need to be unique inside the page, so a module counter is enough. */
let lastRowKey = 0;

function newRow(): Row {
  lastRowKey += 1;
  return { key: lastRowKey, phone: "", full_name: "", notes: "" };
}

/** A row is saved only when its contact was created; duplicates and invalid rows stay editable. */
function isDone(result: RowResult | undefined): boolean {
  return result?.status === "created";
}

function isEmpty(row: Row): boolean {
  return !row.phone.trim() && !row.full_name.trim() && !row.notes.trim();
}

/**
 * Form to add one or more contacts in a single request (phone required; name and
 * notes optional). Each row shows its own result, so invalid or duplicate rows never block
 * the valid ones. Contacts are only created here: they are added to groups later, from the group.
 */
export function AddContact({ onClose, onDone }: AddContactProps) {
  const dictionary = useDictionary();
  const [rows, setRows] = useState<Row[]>(() => [newRow()]);
  const [results, setResults] = useState<Record<number, RowResult>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pendingRows = rows.filter((row) => !isDone(results[row.key]) && !isEmpty(row));

  function updateRow(key: number, field: keyof Omit<Row, "key">, value: string) {
    setRows((prev) => prev.map((row) => (row.key === key ? { ...row, [field]: value } : row)));
    setResults((prev) => {
      if (!prev[key] || isDone(prev[key])) return prev;
      const next = { ...prev }; // editing a row with a problem clears its message
      delete next[key];
      return next;
    });
  }

  /**
   * Clears the form and closes the dialog. The reset matters because Next.js can keep the
   * state of a page the user navigated away from, so the form would reopen with old data.
   */
  function close() {
    setRows([newRow()]);
    setResults({});
    setError(null);
    onClose();
  }

  function removeRow(key: number) {
    setRows((prev) => (prev.length > 1 ? prev.filter((row) => row.key !== key) : prev));
  }

  async function handleSubmit() {
    if (pendingRows.length === 0) return;
    if (pendingRows.length > MAX_ROWS) {
      setError(interpolate(dictionary.contacts.add.limit, { max: MAX_ROWS }));
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const result = await createContactsBulk(
        pendingRows.map((row) => ({
          phone: row.phone.trim(),
          full_name: row.full_name.trim() || null,
          notes: row.notes.trim() || null,
        })),
      );

      if (!result.success || !result.data) {
        setError(result.message);
        return;
      }

      // Results come in request order: result.index is the position inside `pendingRows`.
      const byKey: Record<number, RowResult> = {};
      for (const item of result.data) {
        const row = pendingRows[item.index];
        if (row) byKey[row.key] = { status: item.status, message: item.message };
      }
      const merged = { ...results, ...byKey };
      setResults(merged);

      if (result.data.some((item) => item.status === "created")) onDone?.();

      // Every filled row was created: the dialog closes by itself. If a contact already exists
      // (or a phone is invalid) it stays open, showing the message on that row.
      if (rows.every((row) => isEmpty(row) || isDone(merged[row.key]))) close();
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  const form = (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        handleSubmit();
      }}
    >
      <h1 className="text-center text-title text-secondary">
        {dictionary.contacts.add.title}
      </h1>
      <p className="text-center text-body text-neutral-500">
        {dictionary.contacts.add.phoneFormat}
      </p>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {rows.map((row, index) => {
        const result = results[row.key];
        const done = isDone(result);

        return (
          <fieldset
            key={row.key}
            className="flex flex-col gap-2 rounded-lg border border-neutral-200 p-3"
            disabled={done}
          >
            <div className="flex items-center justify-between">
              <legend className="text-body font-bold text-secondary">
                {interpolate(dictionary.contacts.add.rowTitle, { number: index + 1 })}
              </legend>
              {rows.length > 1 && !done && (
                <button
                  type="button"
                  aria-label={interpolate(dictionary.contacts.add.removeRow, { number: index + 1 })}
                  onClick={() => removeRow(row.key)}
                  className="cursor-pointer text-neutral-500 hover:text-error"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              <TextField
                aria-label={dictionary.common.phone}
                hint={dictionary.contacts.add.phoneHint}
                value={row.phone}
                maxLength={16}
                onChange={(event) => updateRow(row.key, "phone", event.target.value)}
              />
              <TextField
                aria-label={dictionary.common.name}
                hint={dictionary.common.name}
                value={row.full_name}
                maxLength={255}
                onChange={(event) => updateRow(row.key, "full_name", event.target.value)}
              />
              <div className="sm:col-span-2">
                <TextField
                  aria-label={dictionary.contacts.add.notes}
                  hint={dictionary.contacts.add.notes}
                  value={row.notes}
                  onChange={(event) => updateRow(row.key, "notes", event.target.value)}
                />
              </div>
            </div>

            {result && (
              <p className={`text-body ${done ? "text-success" : "text-error"}`}>
                {done ? dictionary.contacts.add.created : (result.message ?? dictionary.contacts.add.invalid)}
              </p>
            )}
          </fieldset>
        );
      })}

      <Button
        type="button"
        variant="action"
        className="self-start"
        // A new row is only offered once the last one has a phone, so empty rows do not pile up.
        disabled={rows.length >= MAX_ROWS || !rows[rows.length - 1].phone.trim()}
        onClick={() => setRows((prev) => [...prev, newRow()])}
      >
        <Plus className="h-4 w-4" />
        {dictionary.contacts.add.addRow}
      </Button>

      <Button type="submit" variant="primary" disabled={pendingRows.length === 0} loading={loading}>
        {dictionary.common.add}
      </Button>
    </form>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={dictionary.common.close}
          onClick={close}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>
        {form}
      </div>
    </div>
  );
}
