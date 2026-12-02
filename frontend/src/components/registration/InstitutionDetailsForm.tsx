"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/common/Button";
import { Dropdown } from "@/components/common/Dropdown";
import { TextField } from "@/components/common/TextField";
import { useInstitutionRegistration } from "@/hooks/useInstitutionRegistration";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";
import { listCountries } from "@/lib/api/billing";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import type { InstitutionType } from "@/types/auth";
import type { Country } from "@/types/billing";

/** Dropdown options: the `value` is the API value, the label comes from the dictionary. */
function getInstitutionTypeOptions(
  labels: Dictionary["auth"]["institutionTypes"],
): { value: InstitutionType; label: string }[] {
  return [
    { value: "government", label: labels.government },
    { value: "ngo", label: labels.ngo },
    { value: "healthcare", label: labels.healthcare },
    { value: "education", label: labels.education },
    { value: "other", label: labels.other },
  ];
}

interface InstitutionDetailsFormProps {
  email: string;
  verificationCode: string;
}

/** Step 3: full registration form — creates User + Institution + admin InstitutionMembership. */
export function InstitutionDetailsForm({ email, verificationCode }: InstitutionDetailsFormProps) {
  const router = useRouter();
  const localePath = useLocalePath();
  const { auth } = useDictionary();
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
      router.push(localePath("/dashboard"));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <TextField
        label={auth.fields.fullName}
        value={fullName}
        onChange={(e) => setFullName(e.target.value)}
      />
      <TextField
        label={auth.fields.contact}
        type="number"
        autoComplete="tel"
        maxLength={30}
        value={contact}
        onChange={(e) => setContact(e.target.value)}
      />
      <TextField
        label={auth.fields.password}
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <TextField
        label={auth.fields.confirmPassword}
        type="password"
        value={confirmPassword}
        onChange={(e) => setConfirmPassword(e.target.value)}
      />
      <TextField
        label={auth.register.institutionName}
        value={institutionName}
        onChange={(e) => setInstitutionName(e.target.value)}
      />
      <Dropdown
        label={auth.register.institutionType}
        options={getInstitutionTypeOptions(auth.institutionTypes)}
        value={institutionType}
        onChange={(e) => setInstitutionType(e.target.value as InstitutionType)}
      />
      <Dropdown
        label={auth.register.country}
        options={countries.map((country) => ({ value: country.id, label: country.name }))}
        value={institutionCountryId}
        onChange={(e) => setInstitutionCountryId(e.target.value)}
      />
      <TextField
        label={auth.register.description}
        multiline
        value={institutionDescription}
        onChange={(e) => setInstitutionDescription(e.target.value)}
      />

      {error && <span className="text-caption text-error">{error}</span>}

      <Button variant="primary" disabled={!canSubmit} loading={loading} onClick={handleSubmit}>
        {auth.register.submit}
      </Button>
    </div>
  );
}
