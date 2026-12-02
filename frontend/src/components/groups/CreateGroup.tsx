"use client";

import { FormEvent, useEffect, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { ContactPicker } from "@/components/contacts/ContactPicker";
import { createGroup, updateGroup } from "@/lib/api/messaging";
import { applyMemberChanges, loadActiveMemberIds } from "@/lib/groupMembers";
import { interpolate } from "@/lib/i18n/format";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { Group } from "@/types/messaging";

interface CreateGroupProps {
  /** Group to edit. Without it the form creates a new group. */
  group?: Group;
  /** Closes the dialog (the X button). */
  onClose: () => void;
  /** Called with the saved group after a successful create or update (contacts included). */
  onDone?: (group: Group) => void;
}

/**
 * Group form: creates a group (POST) or, with `group`, updates its name and description
 * (PATCH, button "Update"). The button "Add contacts" opens a picker; the choice
 * is only saved on submit (members are added, and removed when editing). Always a dialog.
 */
export function CreateGroup({ group, onClose, onDone }: CreateGroupProps) {
  const dictionary = useDictionary();
  const isEdit = group !== undefined;
  const [name, setName] = useState(group?.name ?? "");
  const [description, setDescription] = useState(group?.description ?? "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Group saved by this form when creating; a retry after a partial failure updates it. */
  const [saved, setSaved] = useState<Group | null>(null);
  /** Contacts chosen in the picker. */
  const [selected, setSelected] = useState<Set<string>>(new Set());
  /** Active members the server already has (empty for a new group, loaded when editing). */
  const [memberIds, setMemberIds] = useState<Set<string>>(new Set());
  const [membersLoading, setMembersLoading] = useState(isEdit);
  const [showPicker, setShowPicker] = useState(false);

  // When editing, the selection starts with the current members of the group.
  useEffect(() => {
    if (!group) return;
    let cancelled = false;

    loadActiveMemberIds(group.id)
      .then((result) => {
        if (cancelled) return;
        if ("error" in result) {
          setError(result.error);
        } else {
          setMemberIds(result.ids);
          setSelected(new Set(result.ids));
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
        }
      })
      .finally(() => {
        if (!cancelled) setMembersLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [group, dictionary]);

  /** The X button. When creating, the form is cleared: Next.js can keep the state of a page left behind. */
  function handleClose() {
    if (!isEdit) {
      setName("");
      setDescription("");
      setSelected(new Set());
      setMemberIds(new Set());
      setSaved(null);
      setError(null);
    }
    onClose();
  }

  function toggleContact(contactId: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(contactId)) next.delete(contactId);
      else next.add(contactId);
      return next;
    });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;

    setLoading(true);
    setError(null);
    const payload = { name: name.trim(), description: description.trim() || null };

    try {
      const existing = group ?? saved;
      const result = existing
        ? await updateGroup(existing.id, payload)
        : await createGroup(payload);

      if (!result.success || !result.data) {
        setError(result.message);
        return;
      }
      const target = result.data;
      if (!isEdit) setSaved(target);

      const changes = await applyMemberChanges(target.id, memberIds, selected);
      setMemberIds(changes.known);
      if (changes.error) {
        setError(interpolate(dictionary.groups.form.contactsNotUpdated, { error: changes.error }));
        return;
      }

      if (!isEdit) {
        setSaved(null);
        setName("");
        setDescription("");
        setSelected(new Set());
        setMemberIds(new Set());
      }
      onDone?.(target);
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setLoading(false);
    }
  }

  const form = (
    <form className="flex flex-col gap-4" onSubmit={handleSubmit}>
      <h1 className="text-center text-title text-secondary">
        {isEdit ? dictionary.groups.form.editTitle : dictionary.groups.form.createTitle}
      </h1>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <TextField
        label={dictionary.groups.form.nameLabel}
        hint={dictionary.groups.form.nameHint}
        value={name}
        maxLength={255}
        onChange={(event) => setName(event.target.value)}
      />
      <TextField
        multiline
        label={dictionary.common.description}
        hint={dictionary.groups.form.descriptionHint}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />

      <Button
        type="button"
        variant="action"
        disabled={!name.trim() || membersLoading}
        loading={membersLoading}
        onClick={() => setShowPicker(true)}
      >
        {selected.size > 0
          ? interpolate(dictionary.groups.form.addContactsCount, { count: selected.size })
          : dictionary.groups.form.addContacts}
      </Button>

      <Button
        type="submit"
        variant="primary"
        disabled={!name.trim() || membersLoading}
        loading={loading}
      >
        {isEdit ? dictionary.common.update : dictionary.common.create}
      </Button>
    </form>
  );

  // Outside the <form>: the picker has its own search form.
  const picker = showPicker && (
    <ContactPicker
      selected={selected}
      onToggle={toggleContact}
      onClose={() => setShowPicker(false)}
    />
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="relative max-h-[90vh] w-full max-w-md overflow-y-auto rounded-2xl border border-neutral-200 bg-white p-8 shadow-2xl shadow-neutral-900/20">
        <button
          type="button"
          aria-label={dictionary.common.close}
          onClick={handleClose}
          className="absolute right-4 top-4 cursor-pointer text-neutral-400 hover:text-neutral-600"
        >
          <X className="h-5 w-5" />
        </button>
        {form}
      </div>
      {picker}
    </div>
  );
}
