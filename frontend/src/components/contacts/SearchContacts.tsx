"use client";

import { FormEvent, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { TextField } from "@/components/common/TextField";
import { listContacts } from "@/lib/api/messaging";
import type { Contact } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

const COLUMNS: ListItemColumn<Contact>[] = [
  { label: "Nome", render: (c) => c.full_name ?? "-" },
  { label: "Telefone", render: (c) => c.phone },
  {
    label: "Estado",
    render: (c) => (c.opted_out_at ? "Cancelou (STOP)" : c.is_active ? "Ativo" : "Inativo"),
  },
];

/** Search contacts by name or phone and list the results, 20 per page. */
export function SearchContacts() {
  const [term, setTerm] = useState("");
  /** The term of the search shown below (what the page buttons keep using). */
  const [searched, setSearched] = useState<string | null>(null);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
      setError(err instanceof Error ? err.message : "Unexpected error");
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
      <h1 className="text-title font-bold text-secondary">Pesquisar contactos</h1>

      <form className="flex items-start gap-2" onSubmit={handleSubmit}>
        <div className="flex-1">
          <TextField
            aria-label="Nome ou telefone"
            hint="Nome ou telefone do contacto"
            value={term}
            onChange={(event) => setTerm(event.target.value)}
          />
        </div>
        <Button type="submit" variant="primary" className="mt-1.5" disabled={!term.trim()} loading={loading}>
          Pesquisar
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
          columns={COLUMNS}
          getActions={() => []}
          emptyMessage={`Nenhum contacto encontrado para “${searched}”.`}
          pagination={pagination}
          paginationLoading={loading}
          onPrevious={() => search(searched, (pagination?.page ?? 2) - 1)}
          onNext={() => search(searched, (pagination?.page ?? 0) + 1)}
        />
      )}
    </div>
  );
}
