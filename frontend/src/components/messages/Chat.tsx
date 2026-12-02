"use client";

import { useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowLeft } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { DeliveryTick } from "@/components/messages/DeliveryTick";
import { contactTitle, conversationBadge } from "@/helpers/messaging";
import { usePolling } from "@/hooks/usePolling";
import { getConversation, replyToConversation, setConversationStatus } from "@/lib/api/messaging";
import { formatDateTime, interpolate } from "@/lib/i18n/format";
import { useDictionary, useLocaleTag } from "@/lib/i18n/I18nProvider";
import type { ConversationDetail, Message } from "@/types/messaging";

interface ChatProps {
  conversationId: string;
  onBack: () => void;
}

/** Title of a bubble: the contact (name + phone), the operator's name or "Kiola" (the AI). */
function bubbleTitle(message: Message, groupName: string): string {
  if (message.sender_type === "contact") {
    return contactTitle(message.contact_name, message.contact_phone);
  }
  // The first outbound message is the group's broadcast.
  return message.broadcast_id ? `${groupName} · ${message.sender_name}` : message.sender_name;
}

/** One conversation: messages in time order, reply box and the solved/unsolved button. */
export function Chat({ conversationId, onBack }: ChatProps) {
  const dictionary = useDictionary();
  const tag = useLocaleTag();
  const [conversation, setConversation] = useState<ConversationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [statusLoading, setStatusLoading] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const result = await getConversation(conversationId);
        if (cancelled) return;
        if (result.success) {
          setConversation(result.data);
        } else {
          setError(result.message);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [conversationId, reloadKey, dictionary]);

  // Poll by re-running the load above: it only sets `loading` to false, so there is no spinner
  // after the first load, and the typed text is not touched.
  usePolling(() => setReloadKey((key) => key + 1));

  // Depends on the message count only, so a poll without new messages keeps the scroll position.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [conversation?.messages.length]);

  async function handleSend() {
    if (!text.trim()) return;

    setSending(true);
    setError(null);
    try {
      const result = await replyToConversation(conversationId, text.trim());
      if (!result.success) {
        setError(result.message);
        return;
      }
      setText("");
      setReloadKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setSending(false);
    }
  }

  async function handleToggleStatus() {
    if (!conversation) return;

    setStatusLoading(true);
    setError(null);
    try {
      const result = await setConversationStatus(
        conversationId,
        conversation.status === "unsolved" ? "solved" : "unsolved",
      );
      if (result.success && result.data) {
        setConversation({ ...conversation, status: result.data.status });
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setStatusLoading(false);
    }
  }

  const badge = conversation ? conversationBadge(conversation.status, dictionary) : null;
  const labels = dictionary.messages.conversation;

  return (
    <div className="flex w-full max-w-3xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button type="button" variant="text" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" />
          {dictionary.common.back}
        </Button>

        {conversation && badge && (
          <div className="flex items-center gap-3">
            <span className={`text-body font-bold ${badge.textClass}`}>{badge.label}</span>
            <Button type="button" variant="action" loading={statusLoading} onClick={handleToggleStatus}>
              {conversation.status === "unsolved" ? labels.markSolved : labels.reopen}
            </Button>
          </div>
        )}
      </div>

      {conversation && badge && (
        <header className={`rounded-lg bg-white px-4 py-3 shadow-sm ${badge.borderClass}`}>
          <h1 className="text-title text-secondary">
            {contactTitle(conversation.contact.full_name, conversation.contact.phone)}
          </h1>
          <p className="text-body text-neutral-500">
            {interpolate(labels.group, { name: conversation.group_name })}
            {conversation.assigned_user_name
              ? ` · ${interpolate(labels.assignedTo, { name: conversation.assigned_user_name })}`
              : ""}
          </p>
          {conversation.status === "unsolved" && conversation.escalation_note && (
            <p className="mt-1 text-body text-secondary">
              <span className="font-bold">{labels.aiNote} </span>
              {conversation.escalation_note}
            </p>
          )}
        </header>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="flex max-h-[55vh] min-h-48 flex-col gap-3 overflow-y-auto rounded-lg border border-neutral-200 bg-neutral-50 p-4">
        {loading && <p className="text-body text-neutral-500">{dictionary.common.loading}</p>}

        {conversation?.messages.map((message) => {
          const outbound = message.direction === "outbound";
          return (
            <div key={message.id} className={`flex ${outbound ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] rounded-lg px-3 py-2 shadow-sm ${
                  outbound ? "bg-primary/10" : "border border-neutral-200 bg-white"
                }`}
              >
                <p className="text-body font-bold text-secondary">
                  {bubbleTitle(message, conversation.group_name)}
                </p>
                <p className="whitespace-pre-wrap break-words text-body text-secondary">{message.body}</p>
                <p className="mt-1 flex items-center justify-end gap-2 text-body text-neutral-500">
                  {formatDateTime(tag, message.created_at)}
                  {outbound && <DeliveryTick status={message.delivery_status} error={message.error} compact />}
                </p>
              </div>
            </div>
          );
        })}
        <div ref={endRef} />
      </div>

      <form
        className="flex items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          handleSend();
        }}
      >
        <div className="flex-1">
          <TextField
            multiline
            aria-label={labels.replyLabel}
            hint={labels.replyHint}
            value={text}
            maxLength={1600}
            rows={2}
            onChange={(event) => setText(event.target.value)}
          />
        </div>
        <Button type="submit" variant="primary" disabled={!text.trim() || !conversation} loading={sending}>
          {dictionary.common.send}
        </Button>
      </form>
    </div>
  );
}
