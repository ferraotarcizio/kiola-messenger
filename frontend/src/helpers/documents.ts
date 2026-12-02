/** Rules and display helpers for documents (same limits as the backend). */
import { labelFor } from "@/helpers/labels";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import { formatNumber, interpolate } from "@/lib/i18n/format";
import type { DocumentItem, DocumentStatus } from "@/types/documents";

/** The `documents` texts of a dictionary. The helpers below take them, so they hold no text. */
export type DocumentTexts = Dictionary["documents"];

export const MAX_DOCUMENT_BYTES = 3 * 1024 * 1024;
export const ACCEPTED_DOCUMENT_TYPES = "application/pdf,.pdf";

/** The size limit as shown to the user, for example "3 MB". */
export function maxDocumentSize(tag: string): string {
  return formatBytes(MAX_DOCUMENT_BYTES, tag);
}

/** Returns an error message for a file the backend would refuse, or null when it is fine. */
export function validateDocumentFile(
  file: File,
  texts: DocumentTexts,
  tag: string,
): string | null {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    return texts.validation.notPdf;
  }
  if (file.size === 0) {
    return texts.validation.empty;
  }
  if (file.size > MAX_DOCUMENT_BYTES) {
    return interpolate(texts.validation.tooLarge, {
      max: maxDocumentSize(tag),
    });
  }
  return null;
}

/** Human-readable size, e.g. "812 KB" or "2,4 MB" (the decimal mark follows the locale tag). */
export function formatBytes(bytes: number, tag: string): string {
  if (bytes < 1024) return `${formatNumber(tag, bytes)} B`;
  if (bytes < 1024 * 1024)
    return `${formatNumber(tag, Math.round(bytes / 1024))} KB`;
  const megabytes = new Intl.NumberFormat(tag, {
    maximumFractionDigits: 1,
  }).format(bytes / (1024 * 1024));
  return `${megabytes} MB`;
}

/** The name of a document status, looked up by the API value. */
export function statusLabel(
  status: DocumentStatus,
  texts: DocumentTexts,
): string {
  return labelFor(texts.status, status);
}

/** A document the worker still has to finish. */
export function isInProgress(document: Pick<DocumentItem, "status">): boolean {
  return document.status === "pending" || document.status === "processing";
}

/**
 * Real processing progress (0 to 100), or `undefined` while it is not known yet
 * (queued, or the passages are not counted yet).
 */
export function processingPercent(document: DocumentItem): number | undefined {
  if (document.status === "ready") return 100;
  if (document.status !== "processing" || document.chunk_count === 0)
    return undefined;
  return Math.round((document.processed_chunks / document.chunk_count) * 100);
}

/**
 * Short description of where a document is, for the progress bar. The reason of a failure comes
 * from the worker and is shown as received.
 */
export function processingLabel(
  document: DocumentItem,
  texts: DocumentTexts,
  tag: string,
): string {
  switch (document.status) {
    case "pending":
      return texts.progress.queued;
    case "processing":
      return document.chunk_count === 0
        ? texts.progress.preparing
        : interpolate(texts.progress.processing, {
            done: formatNumber(tag, document.processed_chunks),
            total: formatNumber(tag, document.chunk_count),
          });
    case "ready":
      return texts.progress.ready;
    case "failed":
      return document.error ?? texts.progress.failed;
  }
}
