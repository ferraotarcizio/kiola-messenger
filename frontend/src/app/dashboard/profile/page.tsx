"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { UpdateProfile, type ProfileField } from "@/components/common/UpdateProfile";
import { getProfile, updateProfile } from "@/lib/api/profile";
import type { Profile, UpdateProfileRequest } from "@/types/profile";

const INSTITUTION_STATUS_LABELS: Record<string, string> = {
  pending: "Pendente",
  approved: "Aprovada",
  rejected: "Rejeitada",
  suspended: "Suspensa",
};

const ADMIN_STATUS_LABELS: Record<string, string> = {
  active: "Ativo",
  inactive: "Inativo",
};

interface FieldDef {
  key: keyof Omit<Profile, "editable_fields">;
  label: string;
  format?: (value: string) => string;
  multiline?: boolean;
  inputMode?: ProfileField["inputMode"];
}

const FIELD_DEFS: FieldDef[] = [
  { key: "full_name", label: "Nome" },
  { key: "email", label: "Email" },
  { key: "contact", label: "Contacto", inputMode: "tel" },
  { key: "institution_name", label: "Instituição" },
  { key: "institution_description", label: "Descrição", multiline: true },
  {
    key: "institution_status",
    label: "Estado da instituição",
    format: (value) => INSTITUTION_STATUS_LABELS[value] ?? value,
  },
  { key: "country_name", label: "País" },
  {
    key: "admin_status",
    label: "Estado",
    format: (value) => ADMIN_STATUS_LABELS[value] ?? value,
  },
];

/** Fields shown for this profile: the ones the backend returned, plus the editable ones. */
function getVisibleFields(profile: Profile): FieldDef[] {
  return FIELD_DEFS.filter(
    (def) => profile[def.key] !== null || profile.editable_fields.includes(def.key),
  );
}

function getColumns(profile: Profile): ListItemColumn<Profile>[] {
  return getVisibleFields(profile).map((def) => ({
    label: def.label,
    render: (p) => {
      const value = p[def.key];
      if (!value) return "—";
      return def.format ? def.format(value) : value;
    },
  }));
}

function getFormFields(profile: Profile): ProfileField[] {
  return getVisibleFields(profile).map((def) => ({
    key: def.key,
    label: def.label,
    value: profile[def.key] ?? "",
    editable: profile.editable_fields.includes(def.key),
    multiline: def.multiline,
    inputMode: def.inputMode,
  }));
}

export default function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [snackbar, setSnackbar] = useState<{
    message: string;
    type: SnackbarType;
  } | null>(null);

  const closeSnackbar = useCallback(() => setSnackbar(null), []);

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
          message: err instanceof Error ? err.message : "Unexpected error",
          type: "error",
        });
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function handleUpdate(changes: Record<string, string>) {
    const result = await updateProfile(changes as UpdateProfileRequest);

    if (result.success && result.data) {
      setProfile(result.data);
      setSnackbar({ message: result.message, type: "success" });
    }
    return { success: result.success, message: result.message };
  }

  const actions: ListItemAction[] = [{ label: "Editar", onClick: () => setEditing(true) }];

  return (
    <div className="flex w-full max-w-5xl flex-col gap-5">
      <h1 className="text-title font-bold text-secondary">Perfil</h1>

      <ListItems
        items={profile ? [profile] : []}
        getKey={() => "profile"}
        getActions={() => actions}
        emptyMessage={loading ? "A carregar..." : "Perfil não encontrado."}
        columns={profile ? getColumns(profile) : []}
      />

      {editing && profile && (
        <UpdateProfile
          fields={getFormFields(profile)}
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
