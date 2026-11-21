"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { ContactPicker } from "@/components/contacts/ContactPicker";
import {
  getGroup,
  listContacts,
  listGroupMembers,
  removeGroupMember,
} from "@/lib/api/messaging";
import { applyMemberChanges, loadActiveMemberIds } from "@/lib/groupMembers";
import type { Contact, Group } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

interface ListContactsProps {
  /** When set, lists the members of this group (with "Adicionar" and "Remover"). */
  groupId?: string;
}

/** A row of the list: a contact plus its membership state when listing a group. */
interface ContactRow {
  contact: Contact;
  /** Membership state; undefined when listing all contacts. */
  memberActive?: boolean;
}

function stateLabel(row: ContactRow): string {
  if (row.contact.opted_out_at) return "Cancelou (STOP)";
  if (!row.contact.is_active) return "Inativo";
  if (row.memberActive === false) return "Removido do grupo";
  return "Ativo";
}

const COLUMNS: ListItemColumn<ContactRow>[] = [
  { label: "Nome", render: (r) => r.contact.full_name ?? "-" },
  { label: "Telefone", render: (r) => r.contact.phone },
  { label: "Estado", render: stateLabel },
];

/** Paginated contacts of the institution, or the members of one group. */
export function ListContacts({ groupId }: ListContactsProps) {
  const [group, setGroup] = useState<Group | null>(null);
  const [rows, setRows] = useState<ContactRow[]>([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [snackbar, setSnackbar] = useState<{ type: SnackbarType; message: string } | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  // Picker used by "Adicionar": existing contacts are chosen (never created) and saved on "Concluído".
  const [showPicker, setShowPicker] = useState(false);
  const [pickerLoading, setPickerLoading] = useState(false);
  const [memberIds, setMemberIds] = useState<Set<string>>(new Set());
  const [selected, setSelected] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!groupId) return;
    let cancelled = false;
    getGroup(groupId)
      .then((result) => {
        if (!cancelled && result.success) setGroup(result.data);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [groupId]);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        if (groupId) {
          const result = await listGroupMembers(groupId, page);
          if (cancelled) return;
          if (result.success) {
            setRows((result.data ?? []).map((m) => ({ contact: m.contact, memberActive: m.is_active })));
            setPagination(result.pagination);
          } else {
            setError(result.message);
          }
        } else {
          const result = await listContacts(page);
          if (cancelled) return;
          if (result.success) {
            setRows((result.data ?? []).map((contact) => ({ contact })));
            setPagination(result.pagination);
          } else {
            setError(result.message);
          }
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Unexpected error");
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [groupId, page, reloadKey]);

  async function handleRemove(contactId: string) {
    if (!groupId) return;

    setRemovingId(contactId);
    setError(null);
    try {
      const result = await removeGroupMember(groupId, contactId);
      if (result.success) {
        setSnackbar({ type: "success", message: "Contacto removido do grupo." });
        setReloadKey((key) => key + 1);
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setRemovingId(null);
    }
  }

  /** Opens the picker with the current members already selected. */
  async function openPicker() {
    if (!groupId) return;

    setPickerLoading(true);
    setError(null);
    try {
      const result = await loadActiveMemberIds(groupId);
      if ("error" in result) {
        setError(result.error);
        return;
      }
      setMemberIds(result.ids);
      setSelected(new Set(result.ids));
      setShowPicker(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setPickerLoading(false);
    }
  }

  function toggleContact(contactId: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(contactId)) next.delete(contactId);
      else next.add(contactId);
      return next;
    });
  }

  /** "Concluído": saves the choice (adds the new contacts, removes the unselected ones). */
  async function confirmPicker() {
    if (!groupId) return;

    setShowPicker(false);
    setPageLoading(true);
    try {
      const changes = await applyMemberChanges(groupId, memberIds, selected);
      if (changes.error) {
        setError(changes.error);
      } else {
        setSnackbar({ type: "success", message: "Contactos do grupo actualizados." });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setReloadKey((key) => key + 1);
    }
  }

  function getActions(row: ContactRow): ListItemAction[] {
    if (!groupId || row.memberActive === false) return [];
    return [
      {
        label: "Remover",
        onClick: () => handleRemove(row.contact.id),
        loading: removingId === row.contact.id,
      },
    ];
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-title font-bold text-secondary">
          {groupId ? `Contactos do grupo${group ? ` “${group.name}”` : ""}` : "Contactos"}
        </h1>

        {groupId && (
          <Button type="button" variant="primary" loading={pickerLoading} onClick={openPicker}>
            Adicionar
          </Button>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={rows}
        getKey={(row) => row.contact.id}
        columns={COLUMNS}
        getActions={getActions}
        emptyMessage={pageLoading ? "A carregar..." : "Nenhum contacto encontrado."}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      {showPicker && (
        <ContactPicker
          selected={selected}
          onToggle={toggleContact}
          onClose={() => setShowPicker(false)}
          onConfirm={confirmPicker}
        />
      )}

      <Snackbar
        open={snackbar !== null}
        message={snackbar?.message ?? ""}
        type={snackbar?.type ?? "success"}
        onClose={closeSnackbar}
      />
    </div>
  );
}
