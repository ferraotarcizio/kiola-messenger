"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { useOperatorRegistration } from "@/hooks/useOperatorRegistration";

/**
 * Operator registration form. The invitation token is read from the URL
 * (`?token=...`, from the invitation email); the email comes from the invitation
 * on the backend, so only the data required by the User is asked here.
 */
export function OperatorDetailsForm() {
  const router = useRouter();
  const token = useSearchParams().get("token");
  const { register, loading, error } = useOperatorRegistration();

  const [name, setName] = useState("");
  const [contact, setContact] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  if (!token) {
    return (
      <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-sm text-error">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>Convite inválido.</span>
      </div>
    );
  }

  const canSubmit = name && contact && password && confirmPassword;

  async function handleSubmit() {
    if (!canSubmit || !token) return;

    try {
      const result = await register({
        token,
        name,
        contact,
        password,
        confirm_password: confirmPassword,
      });

      if (result.success && result.access_token) {
        await fetch("/api/auth/session", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ access_token: result.access_token }),
        });
        router.push("/dashboard");
      }
    } catch {
      // The hook already exposes the error message.
    }
  }

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        handleSubmit();
      }}
    >
      <TextField label="Nome completo" value={name} onChange={(e) => setName(e.target.value)} />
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

      {error && <span className="text-sm text-error">{error}</span>}

      <Button type="submit" variant="primary" disabled={!canSubmit} loading={loading}>
        Registrar
      </Button>
    </form>
  );
}
