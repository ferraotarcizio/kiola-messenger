"use client";

import { useState } from "react";
import { Plus, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import type { SnackbarType } from "@/components/common/Snackbar";
import { TextField } from "@/components/common/TextField";
import { inviteOperators } from "@/lib/api/operators";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary } from "@/lib/i18n/I18nProvider";

/** Same limit as the backend `invite` route (operators.md, Requirement 5). */
const MAX_EMAILS = 20;

function getHint(index: number, labels: Dictionary["auth"]["invitation"]): string {
  return index === 0
    ? labels.firstEmailHint
    : interpolate(labels.nextEmailHint, { ordinal: labels.ordinals[index] });
}
export interface InvitationResult {
  type: SnackbarType;
  message: string;
}

interface OperatorInvitationFormProps {
  onClose: () => void;
  onResult: (result: InvitationResult) => void;
}

/**
 * "Invite operators" dialog: one email field to start, a "+" button adds more
 * (up to MAX_EMAILS), and the submit button sends the invitations. The result is reported
 * to the caller (to be shown in a Snackbar) so it outlives the dialog.
 */
export function OperatorInvitationForm({ onClose, onResult }: OperatorInvitationFormProps) {
  const { auth, common } = useDictionary();
  const [emails, setEmails] = useState<string[]>([""]);
  const [loading, setLoading] = useState(false);

  const filledEmails = emails.map((email) => email.trim()).filter(Boolean);

  function handleChange(index: number, value: string) {
    setEmails((prev) => prev.map((email, i) => (i === index ? value : email)));
  }

  async function handleSubmit() {
    if (filledEmails.length === 0) return;

    setLoading(true);
    try {
      const result = await inviteOperators(filledEmails);

      if (!result.success) {
        onResult({ type: "error", message: result.message });
        return;
      }

      if (result.already_exists.length > 0) {
        onResult({ type: "warning", message: result.message });
      } else {
        onResult({ type: "success", message: auth.invitation.success });
      }
      onClose();
    } catch (err) {
      onResult({
        type: "error",
        message: err instanceof Error ? err.message : common.errors.unexpected,
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative max-h-[90vh] w-full max-w-md overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={common.close}
          onClick={onClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>

        <h1 className="mb-6 text-center text-title text-blue-900">
          {auth.invitation.title}
        </h1>

        <form
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            handleSubmit();
          }}
        >
          {emails.map((email, index) => (
            <TextField
              key={index}
              type="email"
              hint={getHint(index, auth.invitation)}
              autoComplete="off"
              value={email}
              onChange={(event) => handleChange(index, event.target.value)}
            />
          ))}

          <Button
            type="button"
            variant="action"
            aria-label={auth.invitation.addEmail}
            disabled={emails.length >= MAX_EMAILS}
            onClick={() => setEmails((prev) => [...prev, ""])}
            className="self-start"
          >
            <Plus className="h-4 w-4" />
          </Button>

          <Button type="submit" variant="primary" disabled={filledEmails.length === 0} loading={loading}>
            {auth.invitation.submit}
          </Button>
        </form>
      </div>
    </div>
  );
}
