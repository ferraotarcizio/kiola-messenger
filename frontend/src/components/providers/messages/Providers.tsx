"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle } from "lucide-react";
import { Confirmation } from "@/components/common/Confirmation";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";
import { interpolate } from "@/lib/i18n/format";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { ProviderDetails } from "@/components/providers/messages/ProviderDetails";
import { labelFor } from "@/helpers/labels";
import { deleteProvider, listProviders, selectProvider } from "@/lib/api/providers";
import type { Pagination } from "@/types/pagination";
import type { Provider } from "@/types/providers";

const LIST_PATH = "/dashboard/providers/list";

/** Product names of the provider types. They are the same in every language. */
const TYPE_LABELS: Record<Provider["type"], string> = {
  virtual: "Virtual",
  twilio: "Twilio",
  vonage: "Vonage",
  infobip: "Infobip",
  telnyx: "Telnyx",
};

function buildColumns(dictionary: Dictionary): ListItemColumn<Provider>[] {
  return [
    { label: dictionary.common.name, render: (p) => p.name },
    { label: dictionary.common.type, render: (p) => labelFor(TYPE_LABELS, p.type) },
    {
      label: dictionary.common.status,
      render: (p) =>
        p.is_preferred ? (
          <span className="font-bold text-primary">{dictionary.common.preferred}</span>
        ) : (
          "-"
        ),
    },
  ];
}

/** Which action of which provider is running, to show the spinner on the right button. */
interface BusyAction {
  id: string;
  action: "select" | "remove";
}

/**
 * Paginated list of the institution's SMS providers (admin only; the backend answers 401 to
 * other roles and the menu item is hidden for them). `?action=add` opens the add dialog.
 */
export function Providers() {
  const router = useRouter();
  const localePath = useLocalePath();
  const dictionary = useDictionary();
  const { providers: texts, common } = dictionary;
  const unexpectedError = common.errors.unexpected;
  const columns = buildColumns(dictionary);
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
        setError(err instanceof Error ? err.message : unexpectedError);
      }
      if (!cancelled) setPageLoading(false);
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [page, reloadKey, unexpectedError]);

  const reload = () => setReloadKey((key) => key + 1);

  async function handleSelect(provider: Provider) {
    setBusy({ id: provider.id, action: "select" });
    try {
      const result = await selectProvider(provider.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      // The new preferred provider replaces the old one, so the whole page is reloaded.
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : unexpectedError });
    } finally {
      setBusy(null);
    }
  }

  async function handleRemove() {
    if (!pendingRemoval) return;
    const provider = pendingRemoval;

    setBusy({ id: provider.id, action: "remove" });
    try {
      const result = await deleteProvider(provider.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : unexpectedError });
    } finally {
      setBusy(null);
      setPendingRemoval(null);
    }
  }

  function getActions(provider: Provider): ListItemAction[] {
    const isBusy = (action: BusyAction["action"]) => busy?.id === provider.id && busy.action === action;
    const select: ListItemAction = {
      label: common.selectAction,
      onClick: () => handleSelect(provider),
      loading: isBusy("select"),
    };

    // Virtual cannot be edited or removed; it only offers "Select" when it is not preferred.
    if (provider.is_virtual) return provider.is_preferred ? [] : [select];

    const edit: ListItemAction = { label: common.edit, onClick: () => setEditing(provider) };
    // The preferred provider can only be edited (it cannot be removed or selected again).
    if (provider.is_preferred) return [edit];

    return [
      { label: common.remove, onClick: () => setPendingRemoval(provider), loading: isBusy("remove") },
      select,
      edit,
    ];
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <h1 className="text-title text-secondary">{texts.title}</h1>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={providers}
        getKey={(provider) => provider.id}
        columns={columns}
        getActions={getActions}
        getItemBorder={(provider) =>
          provider.is_preferred ? "border-2 border-primary" : "border border-neutral-200"
        }
        emptyMessage={pageLoading ? common.loading : texts.empty}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      <Confirmation
        open={pendingRemoval !== null}
        text={interpolate(texts.confirmRemove, { name: pendingRemoval?.name ?? "" })}
        onConfirm={handleRemove}
        onCancel={() => setPendingRemoval(null)}
        loading={busy?.action === "remove"}
      />

      {showAdd && (
        <ProviderDetails
          onClose={() => router.replace(localePath(LIST_PATH))}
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
