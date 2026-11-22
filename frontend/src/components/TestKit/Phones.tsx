"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, MessageSquareOff } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { usePolling } from "@/hooks/usePolling";
import { getTestKitDevice, replyFromDevice } from "@/lib/api/messaging";
import type { DeviceInfo, DeviceThread } from "@/types/messaging";

const MAX_PHONES = 3;

interface PhonesProps {
  devices: DeviceInfo[];
}

interface PhoneProps {
  device: DeviceInfo;
  /** Opens the next phone. Absent on the last phone, so the chain stops there. */
  onOpenAnother?: () => void;
}

interface ThreadListProps {
  threads: DeviceThread[];
  selectedAddress: string | null;
  onSelect: (senderAddress: string) => void;
}

/** Time of day of an ISO date-time, for the bubbles. */
function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString("pt-PT", { hour: "2-digit", minute: "2-digit" });
}

/** One chip-like button per thread, labelled with the group name and its sender address. */
function ThreadList({ threads, selectedAddress, onSelect }: ThreadListProps) {
  return (
    <div className="flex gap-2 overflow-x-auto px-3 py-2" role="tablist" aria-label="Conversas">
      {threads.map((thread) => {
        const selected = thread.sender_address === selectedAddress;
        return (
          <Button
            key={thread.conversation_id}
            type="button"
            role="tab"
            aria-selected={selected}
            variant={selected ? "primary" : "action"}
            className="shrink-0 whitespace-nowrap"
            onClick={() => onSelect(thread.sender_address)}
          >
            {thread.group_name} · {thread.sender_address}
          </Button>
        );
      })}
    </div>
  );
}

/** One virtual phone: header, threads, SMS bubbles and a composer that replies on the selected thread. */
function Phone({ device, onOpenAnother }: PhoneProps) {
  const [threads, setThreads] = useState<DeviceThread[]>([]);
  const [selectedAddress, setSelectedAddress] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mountedRef = useRef(true);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // Fetches the device and stores the outcome. The loading flag is only ever cleared,
  // never set again, so polled refreshes stay silent and do not flicker.
  const refresh = useCallback(async () => {
    try {
      const result = await getTestKitDevice(device.id);
      if (!mountedRef.current) return;
      if (result.success && result.data) {
        setThreads(result.data.threads);
        setLoadError(null);
      } else {
        setLoadError(result.message);
      }
    } catch (err) {
      if (mountedRef.current) setLoadError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      if (mountedRef.current) setLoading(false);
    }
  }, [device.id]);

  // First load. The call is deferred out of the effect body, as in Chat.tsx.
  useEffect(() => {
    const timer = setTimeout(() => void refresh(), 0);
    return () => clearTimeout(timer);
  }, [refresh]);

  usePolling(refresh);

  // The selection is kept by sender address across polls; it defaults to the most recent thread.
  const selectedThread = threads.find((thread) => thread.sender_address === selectedAddress) ?? threads[0] ?? null;
  const messageCount = selectedThread?.messages.length ?? 0;

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messageCount, selectedThread?.sender_address]);

  async function handleSend() {
    const body = text.trim();
    if (!body || !selectedThread) return;

    setSending(true);
    setError(null);
    try {
      const result = await replyFromDevice(device.id, selectedThread.sender_address, body);
      if (!result.success) {
        setError(result.message);
        return;
      }
      setText("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setSending(false);
    }
  }

  const contactName = device.contact_name ?? "Contacto";

  return (
    <section
      aria-label={`Telefone ${device.id}`}
      className="flex flex-col gap-2"
    >
      <div className="flex h-[34rem] w-full flex-col overflow-hidden rounded-[2rem] border-8 border-secondary bg-white shadow-xl">
        {/* Notch and header */}
        <div className="flex flex-col items-center bg-secondary pb-2">
          <span className="mb-1 h-1.5 w-16 rounded-full bg-neutral-700" aria-hidden="true" />
        </div>
        <header className="flex items-center justify-between gap-2 bg-primary px-4 py-2 text-white">
          <h2 className="truncate text-title font-bold">{contactName}</h2>
          <span className="shrink-0 text-body">Telefone {device.id}</span>
        </header>

        {threads.length > 0 && (
          <div className="border-b border-neutral-100 bg-white">
            <ThreadList
              threads={threads}
              selectedAddress={selectedThread?.sender_address ?? null}
              onSelect={setSelectedAddress}
            />
          </div>
        )}

        {/* Screen */}
        <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto bg-neutral-50 p-3">
          {loading && <p className="text-body text-neutral-500">A carregar...</p>}

          {!loading && loadError && threads.length === 0 && (
            <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{loadError}</span>
            </div>
          )}

          {!loading && !loadError && threads.length === 0 && (
            <div className="flex flex-1 flex-col items-center justify-center gap-2 px-4 text-center">
              <MessageSquareOff className="h-8 w-8 text-neutral-300" aria-hidden="true" />
              <p className="text-title font-bold text-neutral-700">Sem mensagens</p>
              <p className="text-body text-neutral-500">Envie uma mensagem ao grupo na vista do operador.</p>
            </div>
          )}

          {selectedThread?.messages.map((message) => {
            // Inbound = typed on this phone; outbound = received from the group.
            const typedHere = message.direction === "inbound";
            return (
              <div key={message.id} className={`flex ${typedHere ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[85%] rounded-2xl px-3 py-2 shadow-sm ${
                    typedHere
                      ? "rounded-br-sm bg-primary text-white"
                      : "rounded-bl-sm border border-neutral-100 bg-white text-secondary"
                  }`}
                >
                  <p className="whitespace-pre-wrap break-words text-body">{message.body}</p>
                  <p className={`mt-1 text-right text-body ${typedHere ? "text-white/80" : "text-neutral-500"}`}>
                    {formatTime(message.created_at)}
                  </p>
                </div>
              </div>
            );
          })}
          <div ref={endRef} />
        </div>

        {/* Composer */}
        <form
          className="flex flex-col gap-1 border-t border-neutral-100 bg-white p-2"
          onSubmit={(event) => {
            event.preventDefault();
            void handleSend();
          }}
        >
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <TextField
                aria-label="Mensagem"
                hint="Escreva uma resposta"
                value={text}
                maxLength={1600}
                disabled={!selectedThread}
                onChange={(event) => setText(event.target.value)}
              />
            </div>
            <Button
              type="submit"
              variant="primary"
              className="mt-1.5"
              loading={sending}
              disabled={!selectedThread || !text.trim()}
            >
              Enviar
            </Button>
          </div>
          {error && (
            <p role="alert" className="flex items-start gap-1 text-body text-error">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </p>
          )}
        </form>
      </div>

      {onOpenAnother && (
        <Button type="button" variant="text" onClick={onOpenAnother}>
          Abrir outro
        </Button>
      )}
    </section>
  );
}

/** Up to three virtual phones, opened one after another through "Abrir outro". */
export function Phones({ devices }: PhonesProps) {
  const [openCount, setOpenCount] = useState(1);

  const visible = devices.slice(0, Math.min(openCount, MAX_PHONES));

  return (
    // One column on mobile, two columns from md. Phones open in order, so the grid fills row by row
    // and closed phones leave no holes (only open phones are rendered).
    <div className="grid w-full grid-cols-1 items-start gap-6 md:grid-cols-2">
      {visible.map((device, index) => {
        const isLastOpen = index === visible.length - 1;
        // Only the last open phone offers the next one, and the third phone never does.
        const canOpenAnother = isLastOpen && index < MAX_PHONES - 1 && index + 1 < devices.length;
        return (
          <Phone
            key={device.id}
            device={device}
            onOpenAnother={canOpenAnother ? () => setOpenCount(index + 2) : undefined}
          />
        );
      })}
    </div>
  );
}
