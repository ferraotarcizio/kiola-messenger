"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Confirmation } from "@/components/common/Confirmation";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { LoadingBar } from "@/components/common/LoadingBar";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import {
  formatBytes,
  isInProgress,
  processingLabel,
  processingPercent,
  statusLabel,
} from "@/helpers/documents";
import { usePolling } from "@/hooks/usePolling";
import { deleteDocument, listDocuments } from "@/lib/api/documents";
import { formatDateTime } from "@/lib/i18n/format";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import type { DocumentItem } from "@/types/documents";
import type { Pagination } from "@/types/pagination";

const POLL_INTERVAL_MS = 3000;

/** Paginated list of the institution's documents, with live progress and delete. */
export function ListDocuments() {
  const { documents: texts, common } = useDictionary();
  const tag = useLocaleTag();
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pendingDocument, setPendingDocument] = useState<DocumentItem | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [snackbar, setSnackbar] = useState<{ type: SnackbarType; message: string } | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);
  const unexpectedError = common.errors.unexpected;

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        const result = await listDocuments(page);
        if (cancelled) return;
        if (result.success) {
          setDocuments(result.data ?? []);
          setPagination(result.pagination);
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
    void load();
    return () => {
      cancelled = true;
    };
  }, [page, reloadKey, unexpectedError]);

  // While any document is queued or processing, refresh this page quietly (no loading state).
  const anyInProgress = documents.some(isInProgress);
  const refresh = useCallback(async () => {
    const result = await listDocuments(page);
    if (result.success) {
      setDocuments(result.data ?? []);
      setPagination(result.pagination);
    }
  }, [page]);
  usePolling(refresh, POLL_INTERVAL_MS, anyInProgress);

  async function handleDelete() {
    if (!pendingDocument) return;
    const target = pendingDocument;
    setDeletingId(target.id);
    try {
      const result = await deleteDocument(target.id);
      if (result.success) {
        setSnackbar({ type: "success", message: result.message });
        // The last row of a page that is not the first: go back, there is nothing left here.
        if (documents.length === 1 && page > 1) setPage((p) => p - 1);
        else setReloadKey((key) => key + 1);
      } else {
        setSnackbar({ type: "error", message: result.message });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : unexpectedError);
    } finally {
      setDeletingId(null);
      setPendingDocument(null);
    }
  }

  function getActions(document: DocumentItem): ListItemAction[] {
    // The backend refuses to delete a document while it is being processed.
    if (document.status === "processing") return [];
    return [
      {
        label: common.delete,
        onClick: () => setPendingDocument(document),
        loading: deletingId === document.id,
      },
    ];
  }

  /** The state of a document: a bar while the worker is on it, the plain label otherwise. */
  function renderStatus(document: DocumentItem) {
    if (isInProgress(document)) {
      return (
        <LoadingBar
          status="active"
          percent={processingPercent(document)}
          label={processingLabel(document, texts, tag)}
        />
      );
    }
    if (document.status === "failed") {
      return (
        <LoadingBar
          status="error"
          percent={100}
          label={document.error ?? statusLabel("failed", texts)}
        />
      );
    }
    return statusLabel(document.status, texts);
  }

  const columns: ListItemColumn<DocumentItem>[] = [
    { label: texts.columns.document, render: (d) => d.filename },
    { label: common.group, render: (d) => d.group_name },
    { label: texts.columns.size, render: (d) => formatBytes(d.size_bytes, tag) },
    { label: texts.columns.added, render: (d) => formatDateTime(tag, d.created_at) },
    { label: common.status, render: renderStatus },
  ];

  return (
    <div className="flex w-full max-w-4xl flex-col gap-5">
      <h1 className="text-title text-secondary">{texts.title}</h1>
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      <ListItems
        items={documents}
        getKey={(document) => document.id}
        columns={columns}
        getActions={getActions}
        emptyMessage={pageLoading ? common.loading : texts.empty}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />
      <Confirmation
        open={pendingDocument !== null}
        text={texts.confirmDelete}
        onConfirm={handleDelete}
        onCancel={() => setPendingDocument(null)}
        loading={pendingDocument !== null && deletingId === pendingDocument.id}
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
