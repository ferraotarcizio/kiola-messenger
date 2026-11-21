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
  InstitutionType,
} from "@/types/admin";
import type { Pagination } from "@/types/pagination";

type StatusFilter = "all" | InstitutionStatus;
type ConfirmKind = "reject" | "deactivate";

const FILTER_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "Todos" },
  { value: "pending", label: "Pendentes" },
  { value: "approved", label: "Aprovadas" },
  { value: "rejected", label: "Rejeitadas" },
  { value: "suspended", label: "Suspensas" },
];

const STATUS_LABELS: Record<InstitutionStatus, string> = {
  pending: "Pendente",
  approved: "Aprovada",
  rejected: "Rejeitada",
  suspended: "Suspensa",
};

const TYPE_LABELS: Record<InstitutionType, string> = {
  government: "Governo",
  ngo: "ONG",
  healthcare: "Saúde",
  education: "Educação",
  other: "Outro",
};

const COLUMNS: ListItemColumn<Institution>[] = [
  { label: "Nome", render: (i) => i.name },
  { label: "Tipo", render: (i) => TYPE_LABELS[i.type] },
  { label: "País", render: (i) => i.country_name },
  { label: "Descrição", render: (i) => i.description || "—" },
  { label: "Estado", render: (i) => STATUS_LABELS[i.status] },
];

const CONFIRM_TEXT: Record<ConfirmKind, string> = {
  reject: "Esta instituição será rejeitada.",
  deactivate: "Esta instituição será desativada.",
};

const GENERIC_ERROR = "Ocorreu um erro inesperado.";

export default function ListInstitutionsPage() {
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
          message: err instanceof Error ? err.message : GENERIC_ERROR,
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
  }, [page, filter]);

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
        message: err instanceof Error ? err.message : GENERIC_ERROR,
        type: "error",
      });
    } finally {
      setLoadingId(null);
    }
  }

  function getActions(institution: Institution): ListItemAction[] {
    const loading = loadingId === institution.id;
    const approve: ListItemAction = {
      label: institution.status === "pending" ? "Aprovar" : "Reativar",
      onClick: () => runAction(institution, approveInstitution),
      loading,
    };

    switch (institution.status) {
      case "pending":
        return [
          approve,
          {
            label: "Rejeitar",
            onClick: () => setPending({ institution, kind: "reject" }),
            loading,
          },
        ];
      case "approved":
        return [
          {
            label: "Desativar",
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
        <h1 className="text-title font-bold text-secondary">Instituições</h1>
        <Dropdown
          compact
          aria-label="Filtrar por estado"
          value={filter}
          onChange={(e) => handleFilterChange(e.target.value as StatusFilter)}
          options={FILTER_OPTIONS}
        />
      </div>

      <ListItems
        items={institutions}
        getKey={(institution) => institution.id}
        getActions={getActions}
        emptyMessage={pageLoading ? "A carregar..." : "Nenhuma instituição encontrada."}
        columns={COLUMNS}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      <Confirmation
        open={pending !== null}
        text={pending ? CONFIRM_TEXT[pending.kind] : ""}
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
