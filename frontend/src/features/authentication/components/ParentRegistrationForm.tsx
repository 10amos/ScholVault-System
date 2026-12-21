"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  AuthCard,
  AuthField,
  AuthMessage,
  AuthSubmit,
} from "@/features/authentication/components/AuthCard";
import { registerParent } from "@/features/authentication/services/auth";

export function ParentRegistrationForm({ reference }: { reference: string }) {
  const [registrationReference, setRegistrationReference] = useState(reference);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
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
      const result = await registerParent({
        first_name: firstName,
        last_name: lastName,
        email,
        phone_number: phone,
        password,
        password_confirm: passwordConfirm,
        reference: registrationReference,
      });
      setMessage(result.message);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Registration failed.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      description="Parent registration is available only through a school-issued invitation."
      title="Create parent account"
    >
      <form className="space-y-4" onSubmit={(event) => void submit(event)}>
        {error && <AuthMessage>{error}</AuthMessage>}
        {message && <AuthMessage variant="success">{message}</AuthMessage>}
        {!registrationReference && (
          <AuthField
            label="School registration reference"
            name="reference"
            onChange={setRegistrationReference}
            value={registrationReference}
          />
        )}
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
          autoComplete="email"
          label="Email"
          name="email"
          onChange={setEmail}
          type="email"
          value={email}
        />
        <AuthField
          autoComplete="tel"
          label="Phone number"
          name="phone_number"
          onChange={setPhone}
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
        <AuthSubmit disabled={submitting || !registrationReference}>
          {submitting ? "Creating account…" : "Create account"}
        </AuthSubmit>
      </form>
      <p className="mt-5 text-center text-sm text-slate-600">
        Already registered?{" "}
        <Link className="font-medium text-blue-700 hover:underline" href="/login">
          Sign in
        </Link>
      </p>
    </AuthCard>
  );
}
