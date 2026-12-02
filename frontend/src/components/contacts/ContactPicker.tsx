"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { TextField } from "@/components/common/TextField";
import { contactStateLabel } from "@/helpers/messaging";
import { listContacts } from "@/lib/api/messaging";
import { pluralise } from "@/lib/i18n/format";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import type { Contact } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

interface ContactPickerProps {
  /** Ids of the contacts currently selected. */
  selected: ReadonlySet<string>;
  /** Selects the contact if it is not selected, otherwise unselects it. Nothing is saved here. */
  onToggle: (contactId: string) => void;
  /** The X button: closes without confirming. */
  onClose: () => void;
  /** The "Done" button. Defaults to `onClose`. */
  onConfirm?: () => void;
}

/**
 * Modal to choose contacts from the institution's list (20 per page, searchable).
 * "+" selects a contact and turns into "-", which unselects it. It only changes the
 * selection: the caller decides when to save.
 */
export function ContactPicker({ selected, onToggle, onClose, onConfirm }: ContactPickerProps) {
  const dictionary = useDictionary();
  const tag = useLocaleTag();
  const [term, setTerm] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const columns = useMemo<ListItemColumn<Contact>[]>(
    () => [
      { label: dictionary.common.name, render: (c) => c.full_name ?? "-" },
      { label: dictionary.common.phone, render: (c) => c.phone },
      { label: dictionary.common.status, render: (c) => contactStateLabel(c, dictionary) },
    ],
    [dictionary],
  );

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        const result = await listContacts(page, { search });
        if (cancelled) return;
        if (result.success) {
          setContacts(result.data ?? []);
          setPagination(result.pagination);
        } else {
          setError(result.message);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
        }
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [page, search, dictionary]);

  function handleSearch(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setSearch(term.trim());
  }

  return (
    <div className="fixed inset-0 z-[55] flex items-center justify-center bg-black/40 px-4">
      <div className="relative flex max-h-[90vh] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={dictionary.common.close}
          onClick={onClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        {/* Only this area scrolls: the confirm button below stays fixed. */}
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-6 pb-4 [&>*]:shrink-0">
        <div className="text-center">
          <h2 className="text-title text-secondary">{dictionary.contacts.add.title}</h2>
          <p className="text-body text-neutral-500">
            {pluralise(tag, dictionary.contacts.picker.selectedCount, selected.size)}
          </p>
        </div>

        <form className="flex items-start gap-2" onSubmit={handleSearch}>
          <div className="flex-1">
            <TextField
              aria-label={dictionary.contacts.searchLabel}
              hint={dictionary.contacts.searchHint}
              value={term}
              onChange={(event) => setTerm(event.target.value)}
            />
          </div>
          <Button type="submit" variant="action" className="mt-1.5" loading={pageLoading}>
            {dictionary.common.search}
          </Button>
        </form>

        {error && (
          <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <ListItems
          items={contacts}
          getKey={(contact) => contact.id}
          columns={columns}
          getActions={(contact) => {
            const isSelected = selected.has(contact.id);
            return [
              {
                label: isSelected ? "-" : "+",
                ariaLabel: isSelected
                  ? dictionary.contacts.picker.removeFromSelection
                  : dictionary.contacts.picker.chooseContact,
                onClick: () => onToggle(contact.id),
              },
            ];
          }}
          emptyMessage={pageLoading ? dictionary.common.loading : dictionary.contacts.empty}
          pagination={pagination}
          paginationLoading={pageLoading}
          onPrevious={() => setPage((p) => p - 1)}
          onNext={() => setPage((p) => p + 1)}
        />
        </div>

        <div className="shrink-0 border-t border-neutral-100 px-6 py-4">
          <Button
            type="button"
            variant="primary"
            className="w-full"
            disabled={selected.size === 0}
            onClick={onConfirm ?? onClose}
          >
            {dictionary.contacts.picker.done}
          </Button>
        </div>
      </div>
    </div>
  );
}
