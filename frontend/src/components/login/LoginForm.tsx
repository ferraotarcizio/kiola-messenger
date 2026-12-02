"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useImperativeHandle, useState, forwardRef } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Dialogo } from "@/components/common/Dialogo";
import { TextField } from "@/components/common/TextField";
import { useLogin } from "@/hooks/useLogin";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

export interface LoginFormHandle {
  fillCredentials: (email: string, password: string) => void;
}

export const LoginForm = forwardRef<LoginFormHandle>(function LoginForm(_props, ref) {
  const router = useRouter();
  const localePath = useLocalePath();
  const { auth } = useDictionary();
  const { login, loading, error } = useLogin();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showForgotNotice, setShowForgotNotice] = useState(false);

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
      router.push(localePath("/dashboard"));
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
          <h2 className="text-title text-secondary">{auth.login.welcome}</h2>
          <p className="text-caption text-neutral-500">{auth.login.subtitle}</p>
        </div>
      </div>

      <TextField
        label={auth.fields.email}
        type="email"
        hint={auth.login.emailHint}
        autoComplete="email"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />

      <TextField
        label={auth.fields.password}
        type="password"
        hint="••••••••"
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-caption text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <Button type="submit" variant="primary" loading={loading} className="w-full">
        {auth.login.submit}
      </Button>

      <Button
        type="button"
        variant="text"
        size="small"
        onClick={() => setShowForgotNotice(true)}
        className="self-center"
      >
        {auth.login.forgotPassword}
      </Button>

      <Dialogo
        open={showForgotNotice}
        title={auth.login.forgotPassword}
        text={auth.login.forgotPasswordNotice}
        onClose={() => setShowForgotNotice(false)}
      />
    </form>
  );
});
