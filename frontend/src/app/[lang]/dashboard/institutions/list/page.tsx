"use client";

import { useCallback, useEffect, useState } from "react";
import { Confirmation } from "@/components/common/Confirmation";
import { Dropdown } from "@/components/common/Dropdown";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import {
  approveInstitution,
  deactivateInstitution,
  listInstitutions,
  rejectInstitution,
} from "@/lib/api/admin";
import type {
  Institution,
  InstitutionDetailResponse,
  InstitutionStatus,
} from "@/types/admin";
import type { Pagination } from "@/types/pagination";
import { labelFor } from "@/helpers/labels";
import { useDictionary } from "@/lib/i18n/I18nProvider";

type StatusFilter = "all" | InstitutionStatus;
type ConfirmKind = "reject" | "deactivate";

/** The order of the status filter: every status of the backend, after "all". */
const FILTER_VALUES: StatusFilter[] = ["all", "pending", "approved", "rejected", "suspended"];

export default function ListInstitutionsPage() {
  const { institutions: texts, auth, common } = useDictionary();
  const genericError = common.errors.unexpected;
  const filterOptions = FILTER_VALUES.map((value) => ({ value, label: texts.filter[value] }));
  const confirmText: Record<ConfirmKind, string> = {
    reject: texts.confirmReject,
    deactivate: texts.confirmDeactivate,
  };
  const columns: ListItemColumn<Institution>[] = [
    { label: common.name, render: (i) => i.name },
    { label: common.type, render: (i) => labelFor(auth.institutionTypes, i.type) },
    { label: common.country, render: (i) => i.country_name },
    { label: common.description, render: (i) => i.description || "—" },
    { label: common.status, render: (i) => labelFor(texts.status, i.status) },
  ];

  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [page, setPage] = useState(1);
  const [pageLoading, setPageLoading] = useState(true);
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [pending, setPending] = useState<{
    institution: Institution;
    kind: ConfirmKind;
  } | null>(null);
  const [snackbar, setSnackbar] = useState<{
    message: string;
    type: SnackbarType;
  } | null>(null);

  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  // Loads the current page; the status filter is applied by the backend.
  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      try {
        const result = await listInstitutions(
          page,
          filter === "all" ? undefined : filter,
        );
        if (cancelled) return;

        if (result.success) {
          setInstitutions(result.data ?? []);
          setPagination(result.pagination);
        } else {
          setSnackbar({ message: result.message, type: "error" });
        }
      } catch (err) {
        if (cancelled) return;
        setSnackbar({
          message: err instanceof Error ? err.message : genericError,
          type: "error",
        });
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [page, filter, genericError]);

  function handleFilterChange(value: StatusFilter) {
    setFilter(value);
    setPage(1);
  }

  async function runAction(
    institution: Institution,
    call: (id: string) => Promise<InstitutionDetailResponse>,
  ) {
    setLoadingId(institution.id);

    try {
      const result = await call(institution.id);

      if (result.success && result.data) {
        const updated = result.data;
        // A row whose new status no longer matches the active filter leaves the page.
        setInstitutions((prev) =>
          filter !== "all" && updated.status !== filter
            ? prev.filter((i) => i.id !== updated.id)
            : prev.map((i) => (i.id === updated.id ? updated : i)),
        );
        setSnackbar({ message: result.message, type: "success" });
      } else {
        setSnackbar({ message: result.message, type: "error" });
      }
    } catch (err) {
      setSnackbar({
        message: err instanceof Error ? err.message : genericError,
        type: "error",
      });
    } finally {
      setLoadingId(null);
    }
  }

  function getActions(institution: Institution): ListItemAction[] {
    const loading = loadingId === institution.id;
    const approve: ListItemAction = {
      label:
        institution.status === "pending" ? texts.actions.approve : texts.actions.reactivate,
      onClick: () => runAction(institution, approveInstitution),
      loading,
    };

    switch (institution.status) {
      case "pending":
        return [
          approve,
          {
            label: texts.actions.reject,
            onClick: () => setPending({ institution, kind: "reject" }),
            loading,
          },
        ];
      case "approved":
        return [
          {
            label: common.deactivate,
            onClick: () => setPending({ institution, kind: "deactivate" }),
            loading,
          },
        ];
      case "rejected":
      case "suspended":
        return [approve];
      default:
        return [];
    }
  }

  async function handleConfirm() {
    if (!pending) return;
    const { institution, kind } = pending;
    await runAction(
      institution,
      kind === "reject" ? rejectInstitution : deactivateInstitution,
    );
    setPending(null);
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-title text-secondary">{texts.title}</h1>
        <Dropdown
          compact
          aria-label={texts.filterLabel}
          value={filter}
          onChange={(e) => handleFilterChange(e.target.value as StatusFilter)}
          options={filterOptions}
        />
      </div>

      <ListItems
        items={institutions}
        getKey={(institution) => institution.id}
        getActions={getActions}
        emptyMessage={pageLoading ? common.loading : texts.empty}
        columns={columns}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      <Confirmation
        open={pending !== null}
        text={pending ? confirmText[pending.kind] : ""}
        onConfirm={handleConfirm}
        onCancel={() => setPending(null)}
        loading={pending !== null && loadingId === pending.institution.id}
      />

      <Snackbar
        open={snackbar !== null}
        message={snackbar?.message ?? ""}
        type={snackbar?.type ?? "success"}
        onClose={closeSnackbar}
      />
    </div>
  );
}
