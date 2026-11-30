"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle } from "lucide-react";
import { Confirmation } from "@/components/common/Confirmation";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { ProviderDetails } from "@/components/providers/messages/ProviderDetails";
import { deleteProvider, listProviders, selectProvider } from "@/lib/api/providers";
import type { Pagination } from "@/types/pagination";
import type { Provider } from "@/types/providers";

const LIST_PATH = "/dashboard/providers/list";

/** Display names of the provider types (the Virtual one has no registered type). */
const TYPE_LABELS: Record<Provider["type"], string> = {
  virtual: "Virtual",
  twilio: "Twilio",
  vonage: "Vonage",
  infobip: "Infobip",
  telnyx: "Telnyx",
};

const COLUMNS: ListItemColumn<Provider>[] = [
  { label: "Nome", render: (p) => p.name },
  { label: "Tipo", render: (p) => TYPE_LABELS[p.type] ?? p.type },
  {
    label: "Estado",
    render: (p) =>
      p.is_preferred ? <span className="font-bold text-primary">Preferido</span> : "-",
  },
];

/** Which action of which provider is running, to show the spinner on the right button. */
interface BusyAction {
  id: string;
  label: "Selecionar" | "Remover";
}

/**
 * Paginated list of the institution's SMS providers (admin only; the backend answers 401 to
 * other roles and the menu item is hidden for them). `?action=add` opens the add dialog.
 */
export function Providers() {
  const router = useRouter();
  const showAdd = useSearchParams().get("action") === "add";

  const [providers, setProviders] = useState<Provider[]>([]);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<BusyAction | null>(null);
  const [pendingRemoval, setPendingRemoval] = useState<Provider | null>(null);
  const [editing, setEditing] = useState<Provider | null>(null);
  const [snackbar, setSnackbar] = useState<{ type: SnackbarType; message: string } | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  // Loads the current page; `reloadKey` forces a reload of the same page after an action.
  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        const result = await listProviders(page);
        if (cancelled) return;

        if (!result.success) {
          setError(result.message);
        } else if ((result.data ?? []).length === 0 && page > 1) {
          // The last item of the page was removed: step back to the previous page.
          setPage((p) => p - 1);
          return;
        } else {
          setProviders(result.data ?? []);
          setPagination(result.pagination);
        }
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Unexpected error");
      }
      if (!cancelled) setPageLoading(false);
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [page, reloadKey]);

  const reload = () => setReloadKey((key) => key + 1);

  async function handleSelect(provider: Provider) {
    setBusy({ id: provider.id, label: "Selecionar" });
    try {
      const result = await selectProvider(provider.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      // The new preferred provider replaces the old one, so the whole page is reloaded.
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : "Unexpected error" });
    } finally {
      setBusy(null);
    }
  }

  async function handleRemove() {
    if (!pendingRemoval) return;
    const provider = pendingRemoval;

    setBusy({ id: provider.id, label: "Remover" });
    try {
      const result = await deleteProvider(provider.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : "Unexpected error" });
    } finally {
      setBusy(null);
      setPendingRemoval(null);
    }
  }

  function getActions(provider: Provider): ListItemAction[] {
    const isBusy = (label: BusyAction["label"]) => busy?.id === provider.id && busy.label === label;

    // Virtual cannot be edited or removed; it only offers "Selecionar" when it is not preferred.
    if (provider.is_virtual) {
      return provider.is_preferred
        ? []
        : [{ label: "Selecionar", onClick: () => handleSelect(provider), loading: isBusy("Selecionar") }];
    }

    const edit: ListItemAction = { label: "Editar", onClick: () => setEditing(provider) };
    // The preferred provider can only be edited (it cannot be removed or selected again).
    if (provider.is_preferred) return [edit];

    return [
      { label: "Remover", onClick: () => setPendingRemoval(provider), loading: isBusy("Remover") },
      { label: "Selecionar", onClick: () => handleSelect(provider), loading: isBusy("Selecionar") },
      edit,
    ];
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <h1 className="text-title font-bold text-secondary">Providers</h1>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={providers}
        getKey={(provider) => provider.id}
        columns={COLUMNS}
        getActions={getActions}
        getItemBorder={(provider) =>
          provider.is_preferred ? "border-2 border-primary" : "border border-neutral-200"
        }
        emptyMessage={pageLoading ? "A carregar..." : "Nenhum provider encontrado."}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      <Confirmation
        open={pendingRemoval !== null}
        text={`O provider “${pendingRemoval?.name ?? ""}” será removido.`}
        onConfirm={handleRemove}
        onCancel={() => setPendingRemoval(null)}
        loading={busy?.label === "Remover"}
      />

      {showAdd && (
        <ProviderDetails
          onClose={() => router.replace(LIST_PATH)}
          onSaved={(_saved, message) => {
            setSnackbar({ type: "success", message });
            reload();
          }}
        />
      )}

      {editing && (
        <ProviderDetails
          key={editing.id}
          provider={editing}
          onClose={() => setEditing(null)}
          onSaved={(_saved, message) => {
            setSnackbar({ type: "success", message });
            reload();
          }}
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
