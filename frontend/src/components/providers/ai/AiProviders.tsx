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
import { AddAiProvider } from "@/components/providers/ai/AddAiProvider";
import { deleteAiModel, listAiModels, selectAiModel } from "@/lib/api/ai-infra";
import type { AiModel } from "@/types/ai-infra";
import type { Pagination } from "@/types/pagination";

const LIST_PATH = "/dashboard/ai-models/list";

function buildColumns(dictionary: Dictionary): ListItemColumn<AiModel>[] {
  const texts = dictionary.aiModels;
  return [
    { label: dictionary.common.name, render: (m) => m.display_name },
    { label: texts.columns.model, render: (m) => m.model_name },
    { label: texts.columns.url, render: (m) => m.base_url ?? texts.defaultUrl },
    {
      label: dictionary.common.status,
      render: (m) =>
        m.is_preferred ? (
          <span className="font-bold text-primary">{dictionary.common.preferred}</span>
        ) : (
          "-"
        ),
    },
  ];
}

/** Which action of which model is running, to show the spinner on the right button. */
interface BusyAction {
  id: string;
  action: "select" | "delete";
}

/**
 * Paginated list of the AI models of the caller's scope: the institution's models for an admin,
 * the platform's models for an admin_major (the backend decides from the JWT). `?action=add`
 * opens the add dialog.
 */
export function AiProviders() {
  const router = useRouter();
  const localePath = useLocalePath();
  const dictionary = useDictionary();
  const { aiModels: texts, common } = dictionary;
  const unexpectedError = common.errors.unexpected;
  const columns = buildColumns(dictionary);
  const showAdd = useSearchParams().get("action") === "add";
  const [models, setModels] = useState<AiModel[]>([]);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<BusyAction | null>(null);
  const [pendingRemoval, setPendingRemoval] = useState<AiModel | null>(null);
  const [editing, setEditing] = useState<AiModel | null>(null);
  const [snackbar, setSnackbar] = useState<{ type: SnackbarType; message: string } | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  // Loads the current page; `reloadKey` forces a reload of the same page after an action.
  useEffect(() => {
    let cancelled = false;
    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        const result = await listAiModels(page);
        if (cancelled) return;
        if (!result.success) {
          setError(result.message);
        } else if ((result.data ?? []).length === 0 && page > 1) {
          // The last item of the page was removed: step back to the previous page.
          setPage((p) => p - 1);
          return;
        } else {
          setModels(result.data ?? []);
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

  function handleSaved(_saved: AiModel, message: string) {
    setSnackbar({ type: "success", message });
    reload();
  }

  async function handleSelect(model: AiModel) {
    setBusy({ id: model.id, action: "select" });
    try {
      const result = await selectAiModel(model.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      // The new preferred model replaces the old one, so the whole page is reloaded.
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : unexpectedError });
    } finally {
      setBusy(null);
    }
  }

  async function handleDelete() {
    if (!pendingRemoval) return;
    const model = pendingRemoval;
    setBusy({ id: model.id, action: "delete" });
    try {
      const result = await deleteAiModel(model.id);
      setSnackbar({ type: result.success ? "success" : "error", message: result.message });
      if (result.success) reload();
    } catch (err) {
      setSnackbar({ type: "error", message: err instanceof Error ? err.message : unexpectedError });
    } finally {
      setBusy(null);
      setPendingRemoval(null);
    }
  }

  function getActions(model: AiModel): ListItemAction[] {
    const isBusy = (action: BusyAction["action"]) => busy?.id === model.id && busy.action === action;
    const actions: ListItemAction[] = [
      { label: common.edit, onClick: () => setEditing(model) },
      { label: common.delete, onClick: () => setPendingRemoval(model), loading: isBusy("delete") },
    ];
    // The preferred model is already the one in use, so it cannot be selected again.
    if (!model.is_preferred) {
      actions.push({
        label: common.selectAction,
        onClick: () => handleSelect(model),
        loading: isBusy("select"),
      });
    }
    return actions;
  }

  const removalText = interpolate(
    pendingRemoval?.is_preferred ? texts.confirmDeletePreferred : texts.confirmDelete,
    { name: pendingRemoval?.display_name ?? "" },
  );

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
        items={models}
        getKey={(model) => model.id}
        columns={columns}
        getActions={getActions}
        getItemBorder={(model) =>
          model.is_preferred ? "border-2 border-primary" : "border border-neutral-200"
        }
        emptyMessage={pageLoading ? common.loading : texts.empty}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />
      <Confirmation
        open={pendingRemoval !== null}
        text={removalText}
        onConfirm={handleDelete}
        onCancel={() => setPendingRemoval(null)}
        loading={busy?.action === "delete"}
      />
      {showAdd && <AddAiProvider onClose={() => router.replace(localePath(LIST_PATH))} onSaved={handleSaved} />}
      {editing && (
        <AddAiProvider
          key={editing.id}
          model={editing}
          onClose={() => setEditing(null)}
          onSaved={handleSaved}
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
