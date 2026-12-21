"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import {
  resendVerification,
  verifyEmail,
} from "@/features/authentication/services/auth";

export function VerifyEmailForm({ token }: { token: string }) {
  const [status, setStatus] = useState<"ready" | "verified" | "failed">(
    token ? "ready" : "failed",
  );
  const [error, setError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await verifyEmail(token);
      setStatus("verified");
    } catch (caught) {
      setStatus("failed");
      setError(
        caught instanceof Error ? caught.message : "Verification failed.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function resend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setResendMessage(null);
    try {
      const result = await resendVerification(email);
      setResendMessage(result.message);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Unable to resend email.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      description="Confirm your email address to activate your ScholVault account."
      title="Email verification"
    >
      {status === "verified" && (
        <AuthMessage variant="success">Your email is verified.</AuthMessage>
      )}
      {status === "ready" && (
        <form className="space-y-4" onSubmit={(event) => void verify(event)}>
          <AuthSubmit disabled={submitting}>
            {submitting ? "Verifying…" : "Verify email"}
          </AuthSubmit>
        </form>
      )}
      {status === "failed" && (
        <div className="space-y-4">
          {error && <AuthMessage>{error}</AuthMessage>}
          <p className="text-sm text-slate-600">
            Request a new verification email if your link has expired.
          </p>
          <form className="space-y-4" onSubmit={(event) => void resend(event)}>
            {resendMessage && (
              <AuthMessage variant="success">{resendMessage}</AuthMessage>
            )}
            <AuthField
              autoComplete="email"
              label="Email"
              name="email"
              onChange={setEmail}
              type="email"
              value={email}
            />
            <AuthSubmit disabled={submitting}>
              {submitting ? "Sending…" : "Resend verification"}
            </AuthSubmit>
          </form>
        </div>
      )}
      <p className="mt-5 text-center text-sm text-slate-600">
        <Link className="font-medium text-blue-700 hover:underline" href="/login">
          Continue to sign in
        </Link>
      </p>
    </AuthCard>
  );
}
