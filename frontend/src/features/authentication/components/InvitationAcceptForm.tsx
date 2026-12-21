"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import { portalPathForUser } from "@/features/authentication/components/ProtectedPortal";
import { useAuth } from "@/features/authentication/hooks/useAuth";
import { acceptInvitation } from "@/features/authentication/services/auth";

export function InvitationAcceptForm({ token }: { token: string }) {
  const { user, loading, reload } = useAuth();
  const router = useRouter();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const session = await acceptInvitation({
        token,
        ...(!user
          ? {
              first_name: firstName,
              last_name: lastName,
              phone_number: phone,
              password,
              password_confirm: passwordConfirm,
            }
          : {}),
      });
      await reload();
      router.replace(
        portalPathForUser({
          is_superuser: session.user.is_superuser,
          memberships: session.memberships,
        }),
      );
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to accept this invitation.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (!token) {
    return (
      <AuthCard
        description="Use the invitation link provided by your school."
        title="Accept invitation"
      >
        <AuthMessage>The invitation link is incomplete.</AuthMessage>
      </AuthCard>
    );
  }

  if (loading) {
    return (
      <AuthCard
        description="Checking your current session."
        title="Accept invitation"
      >
        <p className="text-sm text-slate-600">Loading…</p>
      </AuthCard>
    );
  }

  if (user) {
    return (
      <AuthCard
        description={`Accept the school staff invitation while signed in as ${user.email}.`}
        title="Accept invitation"
      >
        <form className="space-y-4" onSubmit={(event) => void submit(event)}>
          {error && <AuthMessage>{error}</AuthMessage>}
          <AuthSubmit disabled={submitting}>
            {submitting ? "Accepting…" : "Accept invitation"}
          </AuthSubmit>
        </form>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      description="Create an account to accept your school staff invitation."
      title="Accept invitation"
    >
      <form className="space-y-4" onSubmit={(event) => void submit(event)}>
        {error && <AuthMessage>{error}</AuthMessage>}
        <AuthField
          autoComplete="given-name"
          label="First name"
          name="first_name"
          onChange={setFirstName}
          value={firstName}
        />
        <AuthField
          autoComplete="family-name"
          label="Last name"
          name="last_name"
          onChange={setLastName}
          value={lastName}
        />
        <AuthField
          autoComplete="tel"
          label="Phone number (optional)"
          name="phone_number"
          onChange={setPhone}
          required={false}
          type="tel"
          value={phone}
        />
        <AuthField
          autoComplete="new-password"
          label="Password (at least 12 characters)"
          name="password"
          onChange={setPassword}
          type="password"
          value={password}
        />
        <AuthField
          autoComplete="new-password"
          label="Confirm password"
          name="password_confirm"
          onChange={setPasswordConfirm}
          type="password"
          value={passwordConfirm}
        />
        <AuthSubmit disabled={submitting}>
          {submitting ? "Accepting…" : "Create account and accept"}
        </AuthSubmit>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600">
        Already have an account?{" "}
        <Link className="font-medium text-blue-700 hover:underline" href="/login">
          Sign in first, then reopen this invitation.
        </Link>
      </p>
    </AuthCard>
  );
}
