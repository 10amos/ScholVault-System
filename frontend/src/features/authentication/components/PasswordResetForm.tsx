"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import { confirmPasswordReset } from "@/features/authentication/services/auth";

export function PasswordResetForm({
  uid,
  token,
}: {
  uid: string;
  token: string;
}) {
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      const result = await confirmPasswordReset({
        uid,
        token,
        new_password: password,
        password_confirm: passwordConfirm,
      });
      setMessage(result.message);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Unable to reset password.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      description="Choose a new password. Reset links expire after one hour."
      title="Reset password"
    >
      {!uid || !token ? (
        <AuthMessage>The password reset link is incomplete.</AuthMessage>
      ) : (
        <form className="space-y-4" onSubmit={(event) => void submit(event)}>
          {error && <AuthMessage>{error}</AuthMessage>}
          {message && <AuthMessage variant="success">{message}</AuthMessage>}
          <AuthField
            autoComplete="new-password"
            label="New password (at least 12 characters)"
            name="new_password"
            onChange={setPassword}
            type="password"
            value={password}
          />
          <AuthField
            autoComplete="new-password"
            label="Confirm new password"
            name="password_confirm"
            onChange={setPasswordConfirm}
            type="password"
            value={passwordConfirm}
          />
          <AuthSubmit disabled={submitting}>
            {submitting ? "Saving…" : "Set new password"}
          </AuthSubmit>
        </form>
      )}
      <p className="mt-5 text-center text-sm text-slate-600">
        <Link className="font-medium text-blue-700 hover:underline" href="/login">
          Return to sign in
        </Link>
      </p>
    </AuthCard>
  );
}
