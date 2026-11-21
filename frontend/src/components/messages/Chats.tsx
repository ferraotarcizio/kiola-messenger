"use client";

import { useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { Chat } from "@/components/messages/Chat";
import { contactTitle, conversationBadge, formatDateTime } from "@/helpers/messaging";
import { listConversations } from "@/lib/api/messaging";
import type { Conversation, ConversationStatus } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

type Filter = "all" | "unsolved";

const COLUMNS: ListItemColumn<Conversation>[] = [
  { label: "Contacto", render: (c) => contactTitle(c.contact.full_name, c.contact.phone) },
  { label: "Grupo", render: (c) => c.group_name },
  { label: "Última mensagem", render: (c) => c.last_message_preview ?? "-" },
  { label: "Actividade", render: (c) => formatDateTime(c.last_message_at) },
  {
    label: "Estado",
    render: (c) => {
      const badge = conversationBadge(c.status);
      return <span className={`font-bold ${badge.textClass}`}>{badge.label}</span>;
    },
  },
];

/** List of conversations (newest first) with the filter "Todas | Por resolver"; opens a chat. */
export function Chats() {
  const [filter, setFilter] = useState<Filter>("all");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // Reloads when the filter, the page or the open chat changes (so statuses are fresh on return).
  useEffect(() => {
    if (selectedId) return;
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      setError(null);
      const status: ConversationStatus | undefined = filter === "unsolved" ? "unsolved" : undefined;
      try {
        const result = await listConversations(page, status);
        if (cancelled) return;
        if (result.success) {
          setConversations(result.data ?? []);
          setPagination(result.pagination);
        } else {
          setError(result.message);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Unexpected error");
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [filter, page, selectedId]);

  function changeFilter(next: Filter) {
    setFilter(next);
    setPage(1);
  }

  if (selectedId) {
    return <Chat conversationId={selectedId} onBack={() => setSelectedId(null)} />;
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-title font-bold text-secondary">Mensagens</h1>

        <div className="flex gap-2" role="group" aria-label="Filtrar conversas">
          <Button
            type="button"
            variant={filter === "all" ? "primary" : "action"}
            aria-pressed={filter === "all"}
            onClick={() => changeFilter("all")}
          >
            Todas
          </Button>
          <Button
            type="button"
            variant={filter === "unsolved" ? "primary" : "action"}
            aria-pressed={filter === "unsolved"}
            onClick={() => changeFilter("unsolved")}
          >
            Por resolver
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
        columns={COLUMNS}
        getItemBorder={(conversation) => conversationBadge(conversation.status).borderClass}
        getActions={(conversation) => [{ label: "Abrir", onClick: () => setSelectedId(conversation.id) }]}
        emptyMessage={
          pageLoading
            ? "A carregar..."
            : filter === "unsolved"
              ? "Nenhuma conversa por resolver."
              : "Ainda não há conversas."
        }
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />
    </div>
  );
}
