"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Confirmation } from "@/components/common/Confirmation";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar } from "@/components/common/Snackbar";
import { SearchUserDialog } from "@/components/institutions/SearchUserDialog";
import {
  OperatorInvitationForm,
  type InvitationResult,
} from "@/components/registration/OperatorInvitationForm";
import {
  activateOperator,
  deactivateOperator,
  listOperators,
  searchUsers,
} from "@/lib/api/operators";
import type { Operator, OperatorStatus, SearchedUser } from "@/types/institutions";
import type { Pagination } from "@/types/pagination";
import { formatDate, interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocalePath, useLocaleTag } from "@/lib/i18n/I18nProvider";

const LIST_PATH = "/dashboard/operators/list";

/** A row shown by the page: a listed operator, or a search result (no email, has a registration date). */
type OperatorRow = Omit<Operator, "email"> & { email?: string; registered_at?: string };

interface SearchState {
  name: string;
  results: OperatorRow[];
  pagination: Pagination | null;
}

function toRow(user: SearchedUser): OperatorRow {
  return {
    user_id: user.id,
    full_name: user.name,
    contact: user.contact,
    status_membership: user.status_membership,
    registered_at: user.registered_at,
  };
}

function OperatorsList() {
  const router = useRouter();
  const localePath = useLocalePath();
  const tag = useLocaleTag();
  const { operators: texts, common } = useDictionary();
  const unexpectedError = common.errors.unexpected;
  const action = useSearchParams().get("action");
  const showInvitation = action === "add";
  const showSearch = action === "search";

  const [snackbar, setSnackbar] = useState<InvitationResult | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  const [operators, setOperators] = useState<OperatorRow[]>([]);
  const [listPage, setListPage] = useState(1);
  const [listPagination, setListPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [search, setSearch] = useState<SearchState | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pendingOperator, setPendingOperator] = useState<OperatorRow | null>(null);

  const nameColumn: ListItemColumn<OperatorRow> = { label: common.name, render: (o) => o.full_name };
  const emailColumn: ListItemColumn<OperatorRow> = {
    label: common.email,
    render: (o) => o.email ?? "-",
  };
  const contactColumn: ListItemColumn<OperatorRow> = {
    label: common.contact,
    render: (o) => o.contact ?? "-",
  };
  const registeredColumn: ListItemColumn<OperatorRow> = {
    label: texts.columns.registeredOn,
    render: (o) => (o.registered_at ? formatDate(tag, o.registered_at) : "-"),
  };
  const statusColumn: ListItemColumn<OperatorRow> = {
    label: common.status,
    render: (o) => (o.status_membership === "active" ? common.active : common.inactive),
  };
  /** Columns for the full operators list (has email, no registration date). */
  const listColumns = [nameColumn, emailColumn, contactColumn, statusColumn];
  /** Columns for search results (has registration date, no email). */
  const searchColumns = [nameColumn, contactColumn, registeredColumn, statusColumn];

  // Loads the current page of the full operators list.
  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      try {
        const result = await listOperators(listPage);
        if (cancelled) return;

        if (result.success) {
          setOperators(result.data ?? []);
          setListPagination(result.pagination);
        } else {
          setError(result.message);
        }
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : unexpectedError);
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [listPage, unexpectedError]);

  /** Loads another page of the active search (same name). */
  async function goToSearchPage(page: number) {
    if (!search) return;

    setPageLoading(true);
    setError(null);
    try {
      const result = await searchUsers(search.name, page);
      if (result.success) {
        setSearch({
          name: search.name,
          results: (result.data ?? []).map(toRow),
          pagination: result.pagination,
        });
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : unexpectedError);
    } finally {
      setPageLoading(false);
    }
  }

  function changePage(delta: 1 | -1) {
    if (search) {
      goToSearchPage((search.pagination?.page ?? 1) + delta);
    } else {
      setListPage((p) => p + delta);
    }
  }

  /** Updates the status of one operator in both the full list and the search results. */
  function applyStatus(userId: string, status: OperatorStatus) {
    const update = (rows: OperatorRow[]) =>
      rows.map((row) => (row.user_id === userId ? { ...row, status_membership: status } : row));

    setOperators(update);
    setSearch((prev) => (prev ? { ...prev, results: update(prev.results) } : prev));
  }

  async function handleToggleStatus(operator: OperatorRow) {
    setLoadingId(operator.user_id);
    setError(null);

    const isActive = operator.status_membership === "active";

    try {
      const result = isActive
        ? await deactivateOperator(operator.user_id)
        : await activateOperator(operator.user_id);

      if (result.success) {
        applyStatus(operator.user_id, isActive ? "inactive" : "active");
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : unexpectedError);
    } finally {
      setLoadingId(null);
    }
  }

  function getActions(operator: OperatorRow): ListItemAction[] {
    return [
      {
        label: operator.status_membership === "active" ? common.deactivate : common.activate,
        onClick: () => setPendingOperator(operator),
        loading: loadingId === operator.user_id,
      },
    ];
  }

  async function handleConfirm() {
    if (!pendingOperator) return;
    await handleToggleStatus(pendingOperator);
    setPendingOperator(null);
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between">
        <h1 className="text-title text-secondary">
          {search ? interpolate(texts.searchResults, { name: search.name }) : texts.title}
        </h1>

        {search && (
          <Button
            type="button"
            variant="text"
            className="border border-primary shadow-none hover:bg-primary/5"
            onClick={() => setSearch(null)}
          >
            {texts.showAll}
          </Button>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-caption text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={search ? search.results : operators}
        getKey={(operator) => operator.user_id}
        getActions={getActions}
        emptyMessage={pageLoading ? common.loading : texts.empty}
        columns={search ? searchColumns : listColumns}
        pagination={search ? search.pagination : listPagination}
        paginationLoading={pageLoading}
        onPrevious={() => changePage(-1)}
        onNext={() => changePage(1)}
      />

      <Confirmation
        open={pendingOperator !== null}
        text={
          pendingOperator?.status_membership === "active"
            ? texts.confirmDeactivate
            : texts.confirmActivate
        }
        onConfirm={handleConfirm}
        onCancel={() => setPendingOperator(null)}
        loading={pendingOperator !== null && loadingId === pendingOperator.user_id}
      />

      {showInvitation && (
        <OperatorInvitationForm
          onClose={() => router.replace(localePath(LIST_PATH))}
          onResult={setSnackbar}
        />
      )}

      {showSearch && (
        <SearchUserDialog
          onClose={() => router.replace(localePath(LIST_PATH))}
          onResults={(name, users, pagination) =>
            setSearch({ name, results: users.map(toRow), pagination })
          }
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

// useSearchParams needs a Suspense boundary while cacheComponents is enabled.
export default function ListOperatorsPage() {
  return (
    <Suspense fallback={null}>
      <OperatorsList />
    </Suspense>
  );
}
