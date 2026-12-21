"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import { useAuth } from "@/features/authentication/hooks/useAuth";
import { portalPathForUser } from "@/features/authentication/components/ProtectedPortal";

export function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const user = await login(email, password);
      router.replace(portalPathForUser(user));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      description="Sign in to your ScholVault account."
      title="Welcome back"
    >
      <form className="space-y-4" onSubmit={(event) => void submit(event)}>
        {error && <AuthMessage>{error}</AuthMessage>}
        <AuthField
          autoComplete="email"
          label="Email"
          name="email"
          onChange={setEmail}
          type="email"
          value={email}
        />
        <AuthField
          autoComplete="current-password"
          label="Password"
          name="password"
          onChange={setPassword}
          type="password"
          value={password}
        />
        <div className="flex justify-end">
          <Link className="text-sm font-medium text-blue-700 hover:underline" href="/forgot-password">
            Forgot password?
          </Link>
        </div>
        <AuthSubmit disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </AuthSubmit>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600">
        Parent account?{" "}
        <Link className="font-medium text-blue-700 hover:underline" href="/register">
          Register
        </Link>
      </p>
    </AuthCard>
  );
}
