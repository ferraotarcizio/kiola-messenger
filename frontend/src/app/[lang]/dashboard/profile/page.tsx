"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { UpdateProfile, type ProfileField } from "@/components/common/UpdateProfile";
import { labelFor } from "@/helpers/labels";
import { getProfile, updateProfile } from "@/lib/api/profile";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import type { Profile, UpdateProfileRequest } from "@/types/profile";

interface FieldDef {
  key: keyof Omit<Profile, "editable_fields">;
  label: string;
  format?: (value: string) => string;
  multiline?: boolean;
  inputMode?: ProfileField["inputMode"];
}

/** The profile fields, with their labels and the way their API values are shown. */
function getFieldDefs({ common, profile, institutions }: Dictionary): FieldDef[] {
  const adminStatusLabels = { active: common.active, inactive: common.inactive };
  return [
    { key: "full_name", label: common.name },
    { key: "email", label: common.email },
    { key: "contact", label: common.contact, inputMode: "tel" },
    { key: "institution_name", label: profile.fields.institution },
    { key: "institution_description", label: common.description, multiline: true },
    {
      key: "institution_status",
      label: profile.fields.institutionStatus,
      format: (value) => labelFor(institutions.status, value),
    },
    { key: "country_name", label: common.country },
    {
      key: "admin_status",
      label: common.status,
      format: (value) => labelFor(adminStatusLabels, value),
    },
  ];
}

/** Fields shown for this profile: the ones the backend returned, plus the editable ones. */
function getVisibleFields(profile: Profile, defs: FieldDef[]): FieldDef[] {
  return defs.filter(
    (def) => profile[def.key] !== null || profile.editable_fields.includes(def.key),
  );
}

function getColumns(profile: Profile, defs: FieldDef[]): ListItemColumn<Profile>[] {
  return getVisibleFields(profile, defs).map((def) => ({
    label: def.label,
    render: (p) => {
      const value = p[def.key];
      if (!value) return "—";
      return def.format ? def.format(value) : value;
    },
  }));
}

function getFormFields(profile: Profile, defs: FieldDef[]): ProfileField[] {
  return getVisibleFields(profile, defs).map((def) => ({
    key: def.key,
    label: def.label,
    value: profile[def.key] ?? "",
    editable: profile.editable_fields.includes(def.key),
    multiline: def.multiline,
    inputMode: def.inputMode,
  }));
}

export default function ProfilePage() {
  const dictionary = useDictionary();
  const { common, profile: texts } = dictionary;
  const unexpectedError = common.errors.unexpected;
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [snackbar, setSnackbar] = useState<{
    message: string;
    type: SnackbarType;
  } | null>(null);

  const closeSnackbar = useCallback(() => setSnackbar(null), []);
  const defs = getFieldDefs(dictionary);

  useEffect(() => {
    async function load() {
      try {
        const result = await getProfile();
        if (result.success && result.data) {
          setProfile(result.data);
        } else {
          setSnackbar({ message: result.message, type: "error" });
        }
      } catch (err) {
        setSnackbar({
          message: err instanceof Error ? err.message : unexpectedError,
          type: "error",
        });
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [unexpectedError]);

  async function handleUpdate(changes: Record<string, string>) {
    const result = await updateProfile(changes as UpdateProfileRequest);

    if (result.success && result.data) {
      setProfile(result.data);
      setSnackbar({ message: result.message, type: "success" });
    }
    return { success: result.success, message: result.message };
  }

  const actions: ListItemAction[] = [{ label: common.edit, onClick: () => setEditing(true) }];

  return (
    <div className="flex w-full max-w-5xl flex-col gap-5">
      <h1 className="text-title text-secondary">{texts.title}</h1>

      <ListItems
        items={profile ? [profile] : []}
        getKey={() => "profile"}
        getActions={() => actions}
        emptyMessage={loading ? common.loading : texts.notFound}
        columns={profile ? getColumns(profile, defs) : []}
      />

      {editing && profile && (
        <UpdateProfile
          fields={getFormFields(profile, defs)}
          onClose={() => setEditing(false)}
          onSubmit={handleUpdate}
        />
      )}

      <Snackbar
        open={snackbar !== null}
        message={snackbar?.message ?? ""}
        type={snackbar?.type ?? "success"}
        onClose={closeSnackbar}
      />
    </div>
  );
}
