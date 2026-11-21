"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/common/Button";
import { Dropdown } from "@/components/common/Dropdown";
import { TextField } from "@/components/common/TextField";
import { useInstitutionRegistration } from "@/hooks/useInstitutionRegistration";
import { listCountries } from "@/lib/api/billing";
import type { InstitutionType } from "@/types/auth";
import type { Country } from "@/types/billing";

const INSTITUTION_TYPE_OPTIONS: { value: InstitutionType; label: string }[] = [
  { value: "government", label: "Governo" },
  { value: "ngo", label: "ONG" },
  { value: "healthcare", label: "Saúde" },
  { value: "education", label: "Educação" },
  { value: "other", label: "Outro" },
];

interface InstitutionDetailsFormProps {
  email: string;
  verificationCode: string;
}

/** Step 3: full registration form — creates User + Institution + admin InstitutionMembership. */
export function InstitutionDetailsForm({ email, verificationCode }: InstitutionDetailsFormProps) {
  const router = useRouter();
  const { register, loading, error } = useInstitutionRegistration();

  const [fullName, setFullName] = useState("");
  const [contact, setContact] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [institutionName, setInstitutionName] = useState("");
  const [institutionType, setInstitutionType] = useState<InstitutionType | "">("");
  const [institutionCountryId, setInstitutionCountryId] = useState("");
  const [institutionDescription, setInstitutionDescription] = useState("");
  const [countries, setCountries] = useState<Country[]>([]);

  useEffect(() => {
    listCountries()
      .then((result) => setCountries(result.data ?? []))
      .catch(() => setCountries([]));
  }, []);

  const canSubmit =
    fullName &&
    contact &&
    password &&
    confirmPassword &&
    institutionName &&
    institutionType &&
    institutionCountryId;

  async function handleSubmit() {
    if (!canSubmit || !institutionType) return;

    const result = await register({
      full_name: fullName,
      contact,
      email,
      password,
      confirm_password: confirmPassword,
      verification_code: verificationCode,
      institution_name: institutionName,
      institution_type: institutionType,
      institution_country_id: institutionCountryId,
      institution_description: institutionDescription || undefined,
    });

    if (result.success && result.access_token) {
      await fetch("/api/auth/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: result.access_token }),
      });
      router.push("/dashboard");
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <TextField label="Nome completo" value={fullName} onChange={(e) => setFullName(e.target.value)} />
      <TextField
        label="Contacto"
        type="number"
        autoComplete="tel"
        maxLength={30}
        value={contact}
        onChange={(e) => setContact(e.target.value)}
      />
      <TextField
        label="Senha"
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <TextField
        label="Confirmar senha"
        type="password"
        value={confirmPassword}
        onChange={(e) => setConfirmPassword(e.target.value)}
      />
      <TextField
        label="Nome da instituição"
        value={institutionName}
        onChange={(e) => setInstitutionName(e.target.value)}
      />
      <Dropdown
        label="Tipo de instituição"
        options={INSTITUTION_TYPE_OPTIONS}
        value={institutionType}
        onChange={(e) => setInstitutionType(e.target.value as InstitutionType)}
      />
      <Dropdown
        label="País"
        options={countries.map((country) => ({ value: country.id, label: country.name }))}
        value={institutionCountryId}
        onChange={(e) => setInstitutionCountryId(e.target.value)}
      />
      <TextField
        label="Descrição (opcional)"
        multiline
        value={institutionDescription}
        onChange={(e) => setInstitutionDescription(e.target.value)}
      />

      {error && <span className="text-sm text-error">{error}</span>}

      <Button variant="primary" disabled={!canSubmit} loading={loading} onClick={handleSubmit}>
        Registrar
      </Button>
    </div>
  );
}
