"use client";

import { ChangeEvent, FormEvent, useRef } from "react";
import { AlertCircle, FileText, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Dropdown } from "@/components/common/Dropdown";
import { LoadingBar, type LoadingBarStatus } from "@/components/common/LoadingBar";

import {
  ACCEPTED_DOCUMENT_TYPES,
  formatBytes,
  processingLabel,
  processingPercent,
} from "@/helpers/documents";
import { useDocumentUpload } from "@/hooks/useDocumentUpload";

interface UploadDocumentsProps {
  /** Closes the dialog (the X button). Leaving does not cancel a document being processed. */
  onClose: () => void;
}

/**
 * Dialog to add a PDF to a group. The group is chosen first, then "Selecionar documento"
 * appears. After "Enviar" a bar shows the upload and then the real processing progress
 * (green tick when ready, red cross when it failed). The form stays locked meanwhile.
 */
export function UploadDocuments({ onClose }: UploadDocumentsProps) {
  const upload = useDocumentUpload();
  const inputRef = useRef<HTMLInputElement>(null);
  const { phase, current } = upload;

  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    upload.selectFile(event.target.files?.[0] ?? null);
    // Lets the same file be chosen again after it was refused or replaced.
    event.target.value = "";
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void upload.submit();
  }

  let bar: { status: LoadingBarStatus; percent?: number; label: string } | null = null;
  if (phase === "uploading") {
    bar = { status: "active", percent: upload.uploadPercent, label: "Anexando o documento..." };
  } else if (current && phase === "processing") {
    bar = {
      status: "active",
      percent: processingPercent(current),
      label: processingLabel(current),
    };
  } else if (current && phase === "done") {
    bar = { status: "success", percent: 100, label: processingLabel(current) };
  } else if (current && phase === "failed") {
    bar = { status: "error", percent: 100, label: processingLabel(current) };
  }

  const options = upload.groups.map((group) => ({ value: group.id, label: group.name }));
  const noGroups = !upload.groupsLoading && options.length === 0;
  const finished = phase === "done" || phase === "failed";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative max-h-[90vh] w-full max-w-md overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label="Fechar"
          onClick={onClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        <form className="flex flex-col gap-4" onSubmit={handleSubmit}>
          <h1 className="text-center text-title font-bold text-secondary">
            Adicionar documentos ao grupo
          </h1>

          {upload.error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{upload.error}</span>
            </div>
          )}

          {noGroups ? (
            <p className="text-body text-neutral-500">
              Não existem grupos activos. Crie ou active um grupo antes de adicionar documentos.
            </p>
          ) : (
            <Dropdown
              label="Selecione o grupo"
              required
              value={upload.groupId}
              options={options}
              disabled={upload.locked || upload.groupsLoading}
              onChange={(event) => upload.selectGroup(event.target.value)}
            />
          )}

          {upload.groupId && !noGroups && (
            <>
              <input
                ref={inputRef}
                type="file"
                accept={ACCEPTED_DOCUMENT_TYPES}
                className="hidden"
                tabIndex={-1}
                onChange={handleFile}
              />
              <Button
                type="button"
                variant="action"
                disabled={upload.locked || upload.file !== null}
                onClick={() => inputRef.current?.click()}
              >
                Selecionar documento
              </Button>
              <p className="text-body text-neutral-500">Só PDF, até 3 MB.</p>
            </>
          )}

          {upload.file && phase === "idle" && (
            <div className="flex items-center gap-2 rounded-lg bg-neutral-50 px-3 py-2 text-body text-secondary">
              <FileText className="h-4 w-4 shrink-0 text-primary" />
              <span className="min-w-0 flex-1 break-words">{upload.file.name}</span>
              <span className="shrink-0 text-neutral-500">{formatBytes(upload.file.size)}</span>
              <button
                type="button"
                aria-label="Remover documento"
                title="Remover documento"
                onClick={upload.clearFile}
                className="shrink-0 cursor-pointer text-neutral-400 hover:text-error"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}

          {current && phase !== "idle" && phase !== "uploading" && (
            <div className="flex items-center gap-2 rounded-lg bg-neutral-50 px-3 py-2 text-body text-secondary">
              <FileText className="h-4 w-4 shrink-0 text-primary" />
              <span className="min-w-0 flex-1 break-words">{current.filename}</span>
              <span className="shrink-0 text-neutral-500">{current.group_name}</span>
            </div>
          )}

          {bar && <LoadingBar status={bar.status} percent={bar.percent} label={bar.label} />}

          {finished ? (
            <Button type="button" variant="primary" onClick={upload.reset}>
              Adicionar outro documento
            </Button>
          ) : (
            <Button
              type="submit"
              variant="primary"
              disabled={!upload.groupId || !upload.file || upload.locked}
              loading={phase === "uploading"}
            >
              Enviar
            </Button>
          )}
        </form>
      </div>
    </div>
  );
}
