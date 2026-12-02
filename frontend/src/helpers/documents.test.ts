import { describe, expect, it } from "vitest";
import { testDictionary } from "@/lib/i18n/renderWithI18n";
import type { DocumentItem } from "@/types/documents";
import {
  formatBytes,
  maxDocumentSize,
  processingLabel,
  statusLabel,
  validateDocumentFile,
} from "./documents";

const pt = testDictionary("pt").documents;
const en = testDictionary("en").documents;

function documentItem(overrides: Partial<DocumentItem> = {}): DocumentItem {
  return {
    id: "d1",
    group_id: "g1",
    group_name: "Farmers",
    filename: "guide.pdf",
    size_bytes: 1000,
    status: "pending",
    error: null,
    chunk_count: 0,
    processed_chunks: 0,
    created_at: "2026-01-01T10:00:00Z",
    updated_at: "2026-01-01T10:00:00Z",
    ...overrides,
  };
}

describe("validateDocumentFile", () => {
  const pdf = new File(["data"], "guide.pdf", { type: "application/pdf" });

  it("accepts a PDF", () => {
    expect(validateDocumentFile(pdf, pt, "pt-PT")).toBeNull();
  });

  it("refuses a file that is not a PDF, in each language", () => {
    const text = new File(["data"], "notes.txt");
    expect(validateDocumentFile(text, pt, "pt-PT")).toBe("Só são aceites ficheiros PDF.");
    expect(validateDocumentFile(text, en, "en-GB")).toBe("Only PDF files are accepted.");
  });

  it("refuses an empty file", () => {
    const empty = new File([], "empty.pdf");
    expect(validateDocumentFile(empty, pt, "pt-PT")).toBe("O ficheiro está vazio.");
    expect(validateDocumentFile(empty, en, "en-GB")).toBe("The file is empty.");
  });

  it("refuses a file over the limit, naming the limit", () => {
    const big = new File([new Uint8Array(3 * 1024 * 1024 + 1)], "big.pdf");
    expect(validateDocumentFile(big, pt, "pt-PT")).toBe("O ficheiro excede o limite de 3 MB.");
    expect(validateDocumentFile(big, en, "en-GB")).toBe("The file exceeds the 3 MB limit.");
  });
});

describe("formatBytes", () => {
  it("writes the size with the decimal mark of the locale", () => {
    expect(formatBytes(512, "en-GB")).toBe("512 B");
    expect(formatBytes(812 * 1024, "en-GB")).toBe("812 KB");
    expect(formatBytes(2.4 * 1024 * 1024, "en-GB")).toBe("2.4 MB");
    expect(formatBytes(2.4 * 1024 * 1024, "pt-PT")).toBe("2,4 MB");
    expect(maxDocumentSize("pt-PT")).toBe("3 MB");
  });
});

describe("statusLabel", () => {
  it("names each status in both languages", () => {
    expect(statusLabel("pending", pt)).toBe("Na fila");
    expect(statusLabel("ready", pt)).toBe("Pronto");
    expect(statusLabel("pending", en)).toBe("Queued");
    expect(statusLabel("failed", en)).toBe("Failed");
  });

  it("shows an unknown status as received", () => {
    expect(statusLabel("archived" as never, pt)).toBe("archived");
  });
});

describe("processingLabel", () => {
  it("describes each stage in Portuguese", () => {
    expect(processingLabel(documentItem(), pt, "pt-PT")).toBe("Na fila de processamento...");
    expect(processingLabel(documentItem({ status: "processing" }), pt, "pt-PT")).toBe(
      "A preparar o documento...",
    );
    expect(
      processingLabel(
        documentItem({ status: "processing", chunk_count: 12, processed_chunks: 5 }),
        pt,
        "pt-PT",
      ),
    ).toBe("A processar 5 de 12 partes");
    expect(processingLabel(documentItem({ status: "ready" }), pt, "pt-PT")).toBe(
      "Documento adicionado!",
    );
    expect(processingLabel(documentItem({ status: "failed" }), pt, "pt-PT")).toBe(
      "O processamento falhou.",
    );
  });

  it("describes the stages in English", () => {
    expect(processingLabel(documentItem(), en, "en-GB")).toBe("Waiting in the processing queue...");
    expect(
      processingLabel(
        documentItem({ status: "processing", chunk_count: 12, processed_chunks: 5 }),
        en,
        "en-GB",
      ),
    ).toBe("Processing 5 of 12 parts");
  });

  it("shows the reason of a failure as received", () => {
    const failed = documentItem({ status: "failed", error: "Could not read the file." });
    expect(processingLabel(failed, pt, "pt-PT")).toBe("Could not read the file.");
  });
});
