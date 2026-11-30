/** Rules and display helpers for documents (same limits as the backend). */
import type { DocumentItem, DocumentStatus } from "@/types/documents";

export const MAX_DOCUMENT_BYTES = 3 * 1024 * 1024;
export const ACCEPTED_DOCUMENT_TYPES = "application/pdf,.pdf";

/** Returns an error message for a file the backend would refuse, or null when it is fine. */
export function validateDocumentFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    return "Só são aceites ficheiros PDF.";
  }
  if (file.size === 0) {
    return "O ficheiro está vazio.";
  }
  if (file.size > MAX_DOCUMENT_BYTES) {
    return "O ficheiro excede o limite de 3 MB.";
  }
  return null;
}

/** Human-readable size, e.g. "812 KB" or "2.4 MB". */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const STATUS_LABELS: Record<DocumentStatus, string> = {
  pending: "Na fila",
  processing: "A processar",
  ready: "Pronto",
  failed: "Falhou",
};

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

/** Short description of where a document is, for the progress bar. */
export function processingLabel(document: DocumentItem): string {
  switch (document.status) {
    case "pending":
      return "Na fila de processamento...";
    case "processing":
      return document.chunk_count === 0
        ? "A preparar o documento..."
        : `A processar ${document.processed_chunks} de ${document.chunk_count} partes`;
    case "ready":
      return "Documento adicionado!";
    case "failed":
      return document.error ?? "O processamento falhou.";
  }
}
