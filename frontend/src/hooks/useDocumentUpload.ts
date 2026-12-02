"use client";

import { useCallback, useEffect, useState } from "react";
import { validateDocumentFile } from "@/helpers/documents";
import { usePolling } from "@/hooks/usePolling";
import {
  getDocument,
  listDocuments,
  uploadDocument,
} from "@/lib/api/documents";
import { loadActiveGroups } from "@/lib/groups";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import type { DocumentItem } from "@/types/documents";
import type { Group } from "@/types/messaging";

/** Where the page is: choosing a file, sending it, waiting for the worker, or finished. */
export type UploadPhase =
  | "idle"
  | "uploading"
  | "processing"
  | "done"
  | "failed";

const POLL_INTERVAL_MS = 1500;

/**
 * State of the "add document" page.
 *
 * - Loads the active groups, and the document still being processed (if any), when it opens.
 * - Sends the PDF with its upload percentage, then polls the document for the real
 *   processing progress until it is `ready` or `failed`.
 * - While a document is uploading or processing, everything that picks a new one is locked.
 */
export function useDocumentUpload() {
  const { documents: texts, common } = useDictionary();
  const unexpectedError = common.errors.unexpected;
  const tag = useLocaleTag();
  const [groups, setGroups] = useState<Group[]>([]);
  const [groupsLoading, setGroupsLoading] = useState(true);
  const [groupId, setGroupId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<UploadPhase>("idle");
  const [uploadPercent, setUploadPercent] = useState(0);
  const [current, setCurrent] = useState<DocumentItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      const [groupsResult, activeResult] = await Promise.all([
        loadActiveGroups(),
        listDocuments(1, { status: ["pending", "processing"] }),
      ]);
      if (cancelled) return;
      if ("error" in groupsResult) setError(groupsResult.error);
      else setGroups(groupsResult.groups);
      const running = activeResult.success ? activeResult.data?.[0] : undefined;
      if (running) {
        // Left the page with a document running: show it again and keep the form locked.
        setCurrent(running);
        setGroupId(running.group_id);
        setPhase("processing");
      }
      setGroupsLoading(false);
    }
    load().catch((err) => {
      if (cancelled) return;
      setError(err instanceof Error ? err.message : unexpectedError);
      setGroupsLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [unexpectedError]);

  const poll = useCallback(async () => {
    if (!current) return;
    const result = await getDocument(current.id);
    if (!result.success || !result.data) {
      if (result.message === "Document not found!") {
        // Deleted from the list page while it was processing.
        setCurrent(null);
        setPhase("idle");
        setError(texts.upload.documentRemoved);
      }
      return; // any other failure is temporary: the next tick tries again
    }
    setCurrent(result.data);
    if (result.data.status === "ready") setPhase("done");
    else if (result.data.status === "failed") setPhase("failed");
  }, [current, texts.upload.documentRemoved]);

  usePolling(poll, POLL_INTERVAL_MS, phase === "processing");

  const locked = phase === "uploading" || phase === "processing";

  function selectGroup(id: string) {
    if (locked) return;
    setGroupId(id);
    setError(null);
  }

  /** Validates a chosen file; an invalid one is refused with a message and not kept. */
  function selectFile(chosen: File | null) {
    if (locked || !chosen) return;
    const problem = validateDocumentFile(chosen, texts, tag);
    if (problem) {
      setFile(null);
      setError(problem);
      return;
    }
    setFile(chosen);
    setError(null);
  }

  /** Removes the chosen file (the "x" next to it), so another one can be selected. */
  function clearFile() {
    if (locked) return;
    setFile(null);
    setError(null);
  }

  async function submit() {
    if (locked || !groupId || !file) return;
    setError(null);
    setUploadPercent(0);
    setPhase("uploading");
    const result = await uploadDocument(groupId, file, setUploadPercent);
    if (!result.success || !result.data) {
      setPhase("idle");
      setError(result.message);
      return;
    }
    setCurrent(result.data);
    setPhase("processing");
  }

  /** After a finished document: clear the file and the bar, keep the chosen group. */
  function reset() {
    if (locked) return;
    setFile(null);
    setCurrent(null);
    setUploadPercent(0);
    setPhase("idle");
    setError(null);
  }

  return {
    groups,
    groupsLoading,
    groupId,
    file,
    phase,
    locked,
    uploadPercent,
    current,
    error,
    selectGroup,
    selectFile,
    clearFile,
    submit,
    reset,
  };
}
