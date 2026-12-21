"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import { requestPasswordReset } from "@/features/authentication/services/auth";

export function ForgotPasswordForm() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      const result = await requestPasswordReset(email);
      setMessage(result.message);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to request password reset.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      description="We will send a time-limited password reset link if the account can be found."
      title="Forgot password"
    >
      <form className="space-y-4" onSubmit={(event) => void submit(event)}>
        {error && <AuthMessage>{error}</AuthMessage>}
        {message && <AuthMessage variant="success">{message}</AuthMessage>}
        <AuthField
          autoComplete="email"
          label="Email"
          name="email"
          onChange={setEmail}
          type="email"
          value={email}
        />
        <AuthSubmit disabled={submitting}>
          {submitting ? "Sending…" : "Send reset link"}
        </AuthSubmit>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600">
        <Link className="font-medium text-blue-700 hover:underline" href="/login">
          Return to sign in
        </Link>
      </p>
    </AuthCard>
  );
}
