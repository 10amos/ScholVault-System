"use client";

import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import { ResourcePage } from "@/features/management/ResourcePage";
import { ApiError, apiRequest } from "@/services/api";

type StudentOption = {
  id: string;
  first_name: string;
  middle_name: string;
  last_name: string;
  admission_number: string;
};

type ListResponse<T> = T[] | { results: T[] };

type LoadedStudents = {
  key: string;
  students: StudentOption[];
  error: string | null;
};

const relationshipTypes = [
  { value: "GUARDIAN", label: "Guardian" },
  { value: "FATHER", label: "Father" },
  { value: "MOTHER", label: "Mother" },
  { value: "OTHER", label: "Other" },
];

function getRecords<T>(response: ListResponse<T>) {
  return Array.isArray(response) ? response : response.results;
}

export function ParentInvitationManager() {
  const { user } = useAuth();
  const activeSchoolId = user?.active_school?.id ?? null;
  const [reload, setReload] = useState(0);
  const studentsKey = `${activeSchoolId ?? "no-school"}:${reload}`;
  const [loadedStudents, setLoadedStudents] = useState<LoadedStudents>({
    key: "",
    students: [],
    error: null,
  });
  const studentsAreCurrent = loadedStudents.key === studentsKey;
  const loading = !studentsAreCurrent;
  const loadError = studentsAreCurrent ? loadedStudents.error : null;
  const students = loading || loadError ? [] : loadedStudents.students;
  const [email, setEmail] = useState("");
  const [studentId, setStudentId] = useState("");
  const [relationshipType, setRelationshipType] = useState("GUARDIAN");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void apiRequest<ListResponse<StudentOption>>("/students/?status=ACTIVE")
      .then((response) => {
        if (active) {
          setLoadedStudents({
            key: studentsKey,
            students: getRecords(response),
            error: null,
          });
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setLoadedStudents({
            key: studentsKey,
            students: [],
            error:
              caught instanceof ApiError
                ? caught.message
                : "Unable to load students for the active school.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [studentsKey]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setSaving(true);

    try {
      const invitation = await apiRequest<{
        email: string;
        email_delivery: "local_outbox" | "provider";
      }>("/parents/invitations/", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim(),
          student_id: studentId,
          relationship_type: relationshipType,
        }),
      });
      setMessage(
        invitation.email_delivery === "local_outbox"
          ? `Invitation created for ${invitation.email}, but no email was delivered. This development server writes emails to backend/dev-emails/. Configure Resend to send to inboxes.`
          : `Invitation email submitted to the configured provider for ${invitation.email}. The parent can register and access the linked student after verification.`,
      );
      setEmail("");
      setStudentId("");
      setRelationshipType("GUARDIAN");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to send the parent invitation.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function resendInvitation() {
    setError(null);
    setMessage(null);
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid parent email to resend an invitation.");
      return;
    }

    setSaving(true);
    try {
      const invitation = await apiRequest<{
        email: string;
        email_delivery: "local_outbox" | "provider";
      }>(
        "/parents/invitations/resend/",
        {
          method: "POST",
          body: JSON.stringify({ email: email.trim() }),
        },
      );
      setMessage(
        invitation.email_delivery === "local_outbox"
          ? `A new invitation was created for ${invitation.email}, but no email was delivered. This development server writes emails to backend/dev-emails/. Configure an email provider to send to inboxes.`
          : `A new invitation was sent to ${invitation.email}. The previous invitation link is no longer valid.`,
      );
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to resend the parent invitation.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="space-y-5">
        <header>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
            ScholVault
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
            Parents and guardians
          </h1>
          <p className="mt-2 max-w-3xl text-slate-600">
            Invite a parent using a student in your active school. Accepting the
            invitation creates a verified parent account and student link.
          </p>
        </header>

        {loading && (
          <p
            className="rounded-lg bg-white p-4 text-sm text-slate-600"
            role="status"
          >
            Loading active-school students…
          </p>
        )}
        {loadError && (
          <div
            className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
            role="alert"
          >
            <span>{loadError}</span>
            <button
              className="rounded-md border border-red-200 px-3 py-1.5 font-medium hover:bg-red-100"
              onClick={() => setReload((current) => current + 1)}
              type="button"
            >
              Retry
            </button>
          </div>
        )}
        {!loading && !loadError && students.length === 0 && (
          <p
            className="rounded-lg bg-blue-50 p-4 text-sm text-blue-950"
            role="note"
          >
            Register an active student before inviting a parent or guardian.
          </p>
        )}

        <form
          className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-2"
          onSubmit={(event) => void submit(event)}
        >
          <h2 className="text-lg font-semibold text-slate-900 md:col-span-2">
            Invite parent or guardian
          </h2>
          {error && (
            <p
              className="rounded-md bg-red-50 p-3 text-sm text-red-800 md:col-span-2"
              role="alert"
            >
              {error}
            </p>
          )}
          {message && (
            <p
              className="rounded-md bg-emerald-50 p-3 text-sm text-emerald-800 md:col-span-2"
              role="status"
            >
              {message}
            </p>
          )}
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Parent email *
            <input
              autoComplete="email"
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Student *
            <select
              className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal disabled:bg-slate-100"
              disabled={loading || students.length === 0}
              onChange={(event) => setStudentId(event.target.value)}
              required
              value={studentId}
            >
              <option value="">Choose a student</option>
              {students.map((student) => (
                <option key={student.id} value={student.id}>
                  {student.first_name}{" "}
                  {student.middle_name ? `${student.middle_name} ` : ""}
                  {student.last_name} — {student.admission_number}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Relationship *
            <select
              className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal"
              onChange={(event) => setRelationshipType(event.target.value)}
              required
              value={relationshipType}
            >
              {relationshipTypes.map((relationship) => (
                <option key={relationship.value} value={relationship.value}>
                  {relationship.label}
                </option>
              ))}
            </select>
          </label>
          <div className="flex items-center gap-3 md:col-span-2">
            <button
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving || loading || students.length === 0}
              type="submit"
            >
              {saving ? "Sending invitation…" : "Send invitation"}
            </button>
            <button
              className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={saving || !email.trim()}
              onClick={() => void resendInvitation()}
              type="button"
            >
              {saving ? "Sending…" : "Resend pending invitation"}
            </button>
          </div>
        </form>
      </section>

      <ResourcePage
        columns={[
          { key: "first_name", label: "First name" },
          { key: "last_name", label: "Last name" },
          { key: "email", label: "Email" },
          { key: "email_verified", label: "Email verified" },
          { key: "occupation", label: "Occupation" },
          { key: "emergency_contact", label: "Emergency contact" },
        ]}
        description="Review parent accounts that have registered and are linked to your active school."
        detailPrefix="/admin/parents/"
        endpoint="/parents/"
        title="Parent directory"
      />
    </div>
  );
}
