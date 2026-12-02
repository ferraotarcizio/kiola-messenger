"use client";

import { FormEvent, useMemo, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { TextField } from "@/components/common/TextField";
import { contactStateLabel } from "@/helpers/messaging";
import { listContacts } from "@/lib/api/messaging";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { Contact } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

/** Search contacts by name or phone and list the results, 20 per page. */
export function SearchContacts() {
  const dictionary = useDictionary();
  const [term, setTerm] = useState("");
  /** The term of the search shown below (what the page buttons keep using). */
  const [searched, setSearched] = useState<string | null>(null);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const columns = useMemo<ListItemColumn<Contact>[]>(
    () => [
      { label: dictionary.common.name, render: (c) => c.full_name ?? "-" },
      { label: dictionary.common.phone, render: (c) => c.phone },
      { label: dictionary.common.status, render: (c) => contactStateLabel(c, dictionary) },
    ],
    [dictionary],
  );

  async function search(searchTerm: string, page: number) {
    setLoading(true);
    setError(null);
    try {
      const result = await listContacts(page, { search: searchTerm });
      if (result.success) {
        setContacts(result.data ?? []);
        setPagination(result.pagination);
        setSearched(searchTerm);
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (term.trim()) search(term.trim(), 1);
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <h1 className="text-title text-secondary">{dictionary.contacts.search.title}</h1>

      <form className="flex items-start gap-2" onSubmit={handleSubmit}>
        <div className="flex-1">
          <TextField
            aria-label={dictionary.contacts.searchLabel}
            hint={dictionary.contacts.searchHint}
            value={term}
            onChange={(event) => setTerm(event.target.value)}
          />
        </div>
        <Button type="submit" variant="primary" className="mt-1.5" disabled={!term.trim()} loading={loading}>
          {dictionary.common.search}
        </Button>
      </form>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {searched !== null && (
        <ListItems
          items={contacts}
          getKey={(contact) => contact.id}
          columns={columns}
          getActions={() => []}
          emptyMessage={interpolate(dictionary.contacts.search.noResults, { term: searched })}
          pagination={pagination}
          paginationLoading={loading}
          onPrevious={() => search(searched, (pagination?.page ?? 2) - 1)}
          onNext={() => search(searched, (pagination?.page ?? 0) + 1)}
        />
      )}
    </div>
  );
}
