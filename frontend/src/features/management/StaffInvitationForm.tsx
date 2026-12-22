"use client";

import { useState, type FormEvent } from "react";

import {
  createStaffInvitation,
  type StaffRole,
} from "@/features/authentication/services/invitations";
import { ApiError } from "@/services/api";

const staffRoles: Array<{ value: StaffRole; label: string }> = [
  { value: "SCHOOL_ADMIN", label: "School administrator" },
  { value: "SCHOOL_ACCOUNTANT", label: "School accountant" },
  { value: "TEACHER", label: "Teacher" },
];

function isStaffRole(value: string): value is StaffRole {
  return staffRoles.some((item) => item.value === value);
}

export function StaffInvitationForm() {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<StaffRole>("SCHOOL_ACCOUNTANT");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [invitation, setInvitation] = useState<{
    email: string;
    role: StaffRole;
    expiresAt: string;
  } | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setInvitation(null);
    try {
      const created = await createStaffInvitation(email.trim(), role);
      setInvitation({
        email: created.email,
        role: created.role,
        expiresAt: new Date(created.expires_at).toLocaleDateString(),
      });
      setEmail("");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : caught instanceof Error
            ? caught.message
            : "Unable to create the staff invitation.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="max-w-3xl space-y-6">
      <header>
        <p className="text-sm font-semibold text-sv-blue">School access</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-sv-ink">
          Invite a staff member
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-sv-muted">
          The invitation is sent for your active school. The selected role is
          assigned only after the invitee accepts.
        </p>
      </header>

      <form
        className="space-y-5 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm sm:p-7"
        onSubmit={(event) => void submit(event)}
      >
        {error && (
          <p
            className="rounded-lg bg-red-50 p-3 text-sm text-red-800"
            role="alert"
          >
            {error}
          </p>
        )}
        {invitation && (
          <p
            className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900"
            role="status"
          >
            Invitation created for {invitation.email} as{" "}
            {staffRoles.find((item) => item.value === invitation.role)?.label}.
            It expires on {invitation.expiresAt}.
          </p>
        )}

        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="staff-email"
        >
          Staff email
          <input
            autoComplete="email"
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="staff-email"
            name="email"
            onChange={(event) => setEmail(event.target.value)}
            required
            type="email"
            value={email}
          />
        </label>

        <label
          className="grid gap-1.5 text-sm font-medium"
          htmlFor="staff-role"
        >
          School role
          <select
            className="min-h-11 rounded-lg bg-sv-wash px-3 font-normal outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
            id="staff-role"
            name="role"
            onChange={(event) => {
              if (isStaffRole(event.target.value)) {
                setRole(event.target.value);
              }
            }}
            value={role}
          >
            {staffRoles.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>

        <div className="rounded-xl bg-sv-canvas p-4 text-sm leading-6 text-sv-muted">
          Invitations expire after seven days. The API validates the selected
          role and active school before creating an invitation.
        </div>

        <button
          className="min-h-11 rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue disabled:cursor-not-allowed disabled:opacity-60"
          disabled={saving}
          type="submit"
        >
          {saving ? "Creating invitation…" : "Send invitation"}
        </button>
      </form>
    </section>
  );
}
