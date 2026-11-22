"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Dialogo } from "@/components/common/Dialogo";
import { ListItems, type ListItemColumn } from "@/components/common/ListItems";
import { Snackbar } from "@/components/common/Snackbar";
import { TextField } from "@/components/common/TextField";
import { DeliveryTick } from "@/components/messages/DeliveryTick";
import { usePolling } from "@/hooks/usePolling";
import { contactTitle, formatDateTime, pendingCount } from "@/helpers/messaging";
import { createBroadcast, getBroadcast, getGroup, listBroadcasts } from "@/lib/api/messaging";
import type { Broadcast, Group, Message } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";

interface MessagesProps {
  groupId: string;
}

const BROADCAST_COLUMNS: ListItemColumn<Broadcast>[] = [
  { label: "Mensagem", render: (b) => b.body },
  { label: "Enviada em", render: (b) => formatDateTime(b.created_at) },
  { label: "Entregues", render: (b) => `${b.delivered_count}/${b.recipient_count}` },
  { label: "Pendentes", render: (b) => pendingCount(b) },
  { label: "Falhadas", render: (b) => b.failed_count },
];

const RECIPIENT_COLUMNS: ListItemColumn<Message>[] = [
  { label: "Destinatário", render: (m) => contactTitle(m.contact_name, m.contact_phone) },
  { label: "Estado", render: (m) => <DeliveryTick status={m.delivery_status} error={m.error} /> },
];

/** Broadcasts sent to one group, their delivery counts and a box to send a new message. */
export function Messages({ groupId }: MessagesProps) {
  const [group, setGroup] = useState<Group | null>(null);
  const [showDescription, setShowDescription] = useState(false);

  const [broadcasts, setBroadcasts] = useState<Broadcast[]>([]);
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [selected, setSelected] = useState<Broadcast | null>(null);
  const [recipients, setRecipients] = useState<Message[]>([]);
  const [recipientPage, setRecipientPage] = useState(1);
  const [recipientPagination, setRecipientPagination] = useState<Pagination | null>(null);
  const [recipientsLoading, setRecipientsLoading] = useState(false);

  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [snackbar, setSnackbar] = useState<string | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  // Group name and description (loaded once).
  useEffect(() => {
    let cancelled = false;
    getGroup(groupId)
      .then((result) => {
        if (cancelled) return;
        if (result.success) setGroup(result.data);
        else setError(result.message);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Unexpected error");
      });
    return () => {
      cancelled = true;
    };
  }, [groupId]);

  // Latest view state, read after an await to drop responses that are no longer relevant
  // (the user changed page, closed the broadcast or the component unmounted).
  const viewRef = useRef({ alive: true, groupId, page, selectedId: null as string | null, recipientPage });
  useEffect(() => {
    viewRef.current = { alive: true, groupId, page, selectedId: selected?.id ?? null, recipientPage };
  });
  useEffect(() => {
    return () => {
      viewRef.current.alive = false;
    };
  }, []);

  // Broadcasts of the group (newest first). A silent load (polling) shows no loading state
  // and never reports errors, so the list does not flicker.
  const loadBroadcasts = useCallback(
    async (silent: boolean) => {
      if (!silent) setPageLoading(true);
      try {
        const result = await listBroadcasts(groupId, page);
        const view = viewRef.current;
        if (!view.alive || view.groupId !== groupId || view.page !== page) return;
        if (result.success) {
          setBroadcasts(result.data ?? []);
          setPagination(result.pagination);
        } else if (!silent) {
          setError(result.message);
        }
      } catch (err) {
        if (!silent && viewRef.current.alive) setError(err instanceof Error ? err.message : "Unexpected error");
      } finally {
        if (!silent && viewRef.current.alive) setPageLoading(false);
      }
    },
    [groupId, page],
  );

  useEffect(() => {
    // The loader sets the loading flag on purpose; it syncs with the server, not with other state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadBroadcasts(false);
  }, [loadBroadcasts, reloadKey]);

  // Recipients of a broadcast, with the same silent behaviour.
  const loadRecipients = useCallback(
    async (broadcastId: string, silent: boolean) => {
      if (!silent) setRecipientsLoading(true);
      try {
        const result = await getBroadcast(broadcastId, recipientPage);
        const view = viewRef.current;
        if (!view.alive || view.selectedId !== broadcastId || view.recipientPage !== recipientPage) return;
        if (result.success) {
          if (result.data) setSelected(result.data);
          setRecipients(result.messages ?? []);
          setRecipientPagination(result.pagination);
        } else if (!silent) {
          setError(result.message);
        }
      } catch (err) {
        if (!silent && viewRef.current.alive) setError(err instanceof Error ? err.message : "Unexpected error");
      } finally {
        if (!silent && viewRef.current.alive) setRecipientsLoading(false);
      }
    },
    [recipientPage],
  );

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (selected) void loadRecipients(selected.id, false);
    // `selected` is refreshed by the response itself, so only its id and the loader trigger a load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id, loadRecipients]);

  // Refresh the counters and the open recipient list every 3 s while mounted.
  usePolling(async () => {
    await Promise.all([
      loadBroadcasts(true),
      selected ? loadRecipients(selected.id, true) : Promise.resolve(),
    ]);
  });
  function openBroadcast(broadcast: Broadcast) {
    setRecipients([]);
    setRecipientPage(1);
    setSelected(broadcast);
  }

  async function handleSend() {
    if (!text.trim()) return;

    setSending(true);
    setSendError(null);
    try {
      const result = await createBroadcast(groupId, text.trim());
      if (!result.success) {
        setSendError(result.message);
        return;
      }
      setText("");
      setSnackbar("Mensagem enviada ao grupo.");
      setSelected(null);
      if (page === 1) setReloadKey((key) => key + 1);
      else setPage(1);
    } catch (err) {
      setSendError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-5">
      <div className="flex items-center justify-between gap-2">
        <Button
          type="button"
          variant="text"
          className="max-w-full truncate !px-0 text-title font-bold"
          disabled={!group}
          onClick={() => setShowDescription(true)}
        >
          {group?.name ?? "Grupo"}
        </Button>
        <span className="text-body text-neutral-500">Mensagens enviadas</span>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        items={broadcasts}
        getKey={(broadcast) => broadcast.id}
        columns={BROADCAST_COLUMNS}
        getActions={(broadcast) => [
          {
            label: selected?.id === broadcast.id ? "Ocultar" : "Ver envio",
            onClick: () => (selected?.id === broadcast.id ? setSelected(null) : openBroadcast(broadcast)),
          },
        ]}
        emptyMessage={pageLoading ? "A carregar..." : "Ainda não enviou mensagens a este grupo."}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => {
          setSelected(null);
          setPage((p) => p - 1);
        }}
        onNext={() => {
          setSelected(null);
          setPage((p) => p + 1);
        }}
      />

      {selected && (
        <section className="flex flex-col gap-2">
          <h2 className="text-title font-bold text-secondary">Entrega por destinatário</h2>
          <ListItems
            items={recipients}
            getKey={(message) => message.id}
            columns={RECIPIENT_COLUMNS}
            getActions={() => []}
            emptyMessage={recipientsLoading ? "A carregar..." : "Sem destinatários."}
            pagination={recipientPagination}
            paginationLoading={recipientsLoading}
            onPrevious={() => setRecipientPage((p) => p - 1)}
            onNext={() => setRecipientPage((p) => p + 1)}
          />
        </section>
      )}

      <form
        className="flex flex-col gap-3 rounded-lg border border-neutral-200 bg-white p-4 shadow-sm"
        onSubmit={(event) => {
          event.preventDefault();
          handleSend();
        }}
      >
        <TextField
          multiline
          label="Nova mensagem"
          hint="Escreva a mensagem para todos os membros do grupo"
          value={text}
          maxLength={1600}
          error={sendError ?? undefined}
          onChange={(event) => setText(event.target.value)}
        />
        <Button type="submit" variant="primary" className="self-end" disabled={!text.trim()} loading={sending}>
          Enviar
        </Button>
      </form>

      <Dialogo
        open={showDescription}
        title={group?.name}
        text={group?.description?.trim() || "Este grupo não tem descrição."}
        onClose={() => setShowDescription(false)}
      />

      <Snackbar open={snackbar !== null} message={snackbar ?? ""} type="success" onClose={closeSnackbar} />
    </div>
  );
}
