"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useImperativeHandle, useState, forwardRef } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { TextField } from "@/components/common/TextField";
import { useLogin } from "@/hooks/useLogin";

export interface LoginFormHandle {
  fillCredentials: (email: string, password: string) => void;
}

export const LoginForm = forwardRef<LoginFormHandle>(function LoginForm(_props, ref) {
  const router = useRouter();
  const { login, loading, error } = useLogin();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useImperativeHandle(ref, () => ({
    fillCredentials: (nextEmail: string, nextPassword: string) => {
      setEmail(nextEmail);
      setPassword(nextPassword);
    },
  }));

  async function handleSubmit() {
    const result = await login(email, password);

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
    <form
      className="flex flex-col gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        handleSubmit();
      }}
    >
      <div className="flex flex-col items-center gap-4 text-center">
        <Image
          src="/kiola_logo.png"
          alt="Kiola Messenger"
          width={110}
          height={110}
          className="h-auto w-auto"
        />
        <div className="flex flex-col gap-1">
          <h2 className="text-xl font-semibold text-secondary">Bem-vindo</h2>
          <p className="text-sm text-neutral-500">Utilize as suas credenciais para entrar.</p>
        </div>
      </div>

      <TextField
        label="Email"
        type="email"
        hint="nome@instituicao.org"
        autoComplete="email"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />

      <TextField
        label="Senha"
        type="password"
        hint="••••••••"
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-sm text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <Button type="submit" variant="primary" loading={loading} className="w-full">
        Entrar
      </Button>

      <Button
        type="button"
        variant="text"
        onClick={() => router.push("/forgot-password")}
        className="self-center"
      >
        Esqueci minha senha
      </Button>
    </form>
  );
});
