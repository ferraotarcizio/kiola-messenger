"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { Chat } from "@/components/messages/Chat";
import { usePolling } from "@/hooks/usePolling";
import { contactTitle, conversationBadge } from "@/helpers/messaging";
import { listConversations } from "@/lib/api/messaging";
import { LIST_PAGE_WIDTH } from "@/lib/layout";
import { formatDateTime } from "@/lib/i18n/format";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import type { Conversation, ConversationStatus } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

type Filter = "all" | "unsolved";

/** List of conversations (newest first) with the filter "All | Unsolved"; opens a chat. */
export function Chats() {
  const dictionary = useDictionary();
  const tag = useLocaleTag();
  const [filter, setFilter] = useState<Filter>("all");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // Id of the latest user-driven request; stale responses are ignored so they never overwrite newer data.
  const requestIdRef = useRef(0);

  const columns = useMemo<ListItemColumn<Conversation>[]>(
    () => [
      {
        label: dictionary.messages.columns.contact,
        render: (c) => contactTitle(c.contact.full_name, c.contact.phone),
      },
      { label: dictionary.messages.columns.group, render: (c) => c.group_name },
      {
        label: dictionary.messages.columns.lastMessage,
        render: (c) => c.last_message_preview ?? "-",
        truncate: true,
      },
      {
        label: dictionary.messages.columns.activity,
        render: (c) => formatDateTime(tag, c.last_message_at),
      },
      {
        label: dictionary.common.status,
        render: (c) => {
          const badge = conversationBadge(c.status, dictionary);
          return <span className={`font-bold ${badge.textClass}`}>{badge.label}</span>;
        },
      },
    ],
    [dictionary, tag],
  );

  // A silent load (polling) shows no spinner or error and keeps the current filter, page and items.
  const loadConversations = useCallback(
    async (silent: boolean) => {
      // Only user-driven loads start a new request id; a poll just checks that none started meanwhile.
      const requestId = silent ? requestIdRef.current : ++requestIdRef.current;
      if (!silent) {
        setPageLoading(true);
        setError(null);
      }
      const status: ConversationStatus | undefined = filter === "unsolved" ? "unsolved" : undefined;
      try {
        const result = await listConversations(page, status);
        if (requestId !== requestIdRef.current) return;
        if (result.success) {
          setConversations(result.data ?? []);
          setPagination(result.pagination);
          setError(null);
        } else if (!silent) {
          setError(result.message);
        }
      } catch (err) {
        if (requestId === requestIdRef.current && !silent) {
          setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
        }
      } finally {
        if (requestId === requestIdRef.current && !silent) setPageLoading(false);
      }
    },
    [filter, page, dictionary],
  );

  // Reloads when the filter, the page or the open chat changes (so statuses are fresh on return).
  useEffect(() => {
    if (selectedId) {
      // Invalidate any request still in flight while a chat is open.
      requestIdRef.current++;
      return;
    }
    // The loader sets the loading flag on purpose; it syncs with the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadConversations(false);
  }, [loadConversations, selectedId]);

  // Refresh the list every 3 s, only while no chat is open.
  usePolling(() => loadConversations(true), 3000, !selectedId);
  function changeFilter(next: Filter) {
    setFilter(next);
    setPage(1);
  }

  if (selectedId) {
    return <Chat conversationId={selectedId} onBack={() => setSelectedId(null)} />;
  }

  return (
    <div className={`flex ${LIST_PAGE_WIDTH} flex-col gap-5`}>
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-title text-secondary">{dictionary.messages.title}</h1>

        <div className="flex gap-2" role="group" aria-label={dictionary.messages.filterLabel}>
          <Button
            type="button"
            variant={filter === "all" ? "primary" : "action"}
            aria-pressed={filter === "all"}
            onClick={() => changeFilter("all")}
          >
            {dictionary.messages.filter.all}
          </Button>
          <Button
            type="button"
            variant={filter === "unsolved" ? "primary" : "action"}
            aria-pressed={filter === "unsolved"}
            onClick={() => changeFilter("unsolved")}
          >
            {dictionary.messages.filter.unsolved}
          </Button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={conversations}
        getKey={(conversation) => conversation.id}
        columns={columns}
        getItemBorder={(conversation) => conversationBadge(conversation.status, dictionary).borderClass}
        getActions={(conversation) => [
          { label: dictionary.messages.open, onClick: () => setSelectedId(conversation.id) },
        ]}
        emptyMessage={
          pageLoading
            ? dictionary.common.loading
            : filter === "unsolved"
              ? dictionary.messages.empty.unsolved
              : dictionary.messages.empty.all
        }
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />
    </div>
  );
}
