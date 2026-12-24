"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/features/authentication/hooks/useAuth";
import { ApiError, apiRequest } from "@/services/api";

type AcademicSessionOption = {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
};

type ClassOption = {
  id: string;
  name: string;
  level: number;
  is_active: boolean;
};

type ParentOption = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  email_verified: boolean;
};

type ListResponse<T> = T[] | { results: T[] };

type ParentLink = {
  parent_id: string;
  relationship_type: string;
  is_primary_contact: boolean;
  can_receive_notifications: boolean;
};

type LoadedOptions = {
  key: string;
  sessions: AcademicSessionOption[];
  classes: ClassOption[];
  parents: ParentOption[];
  error: string | null;
};

type StudentForm = {
  first_name: string;
  middle_name: string;
  last_name: string;
  date_of_birth: string;
  gender: string;
  admission_number: string;
  academic_session_id: string;
  class_id: string;
  enrollment_date: string;
};

const initialForm: StudentForm = {
  first_name: "",
  middle_name: "",
  last_name: "",
  date_of_birth: "",
  gender: "",
  admission_number: "",
  academic_session_id: "",
  class_id: "",
  enrollment_date: "",
};

const relationshipTypes = [
  { value: "FATHER", label: "Father" },
  { value: "MOTHER", label: "Mother" },
  { value: "GUARDIAN", label: "Guardian" },
  { value: "OTHER", label: "Other" },
];

function getRecords<T>(response: ListResponse<T>) {
  return Array.isArray(response) ? response : response.results;
}

function getApiError(caught: unknown, fallback: string) {
  return caught instanceof ApiError ? caught.message : fallback;
}

export function StudentRegistrationForm() {
  const { user } = useAuth();
  const activeSchoolId = user?.active_school?.id ?? null;
  const [reload, setReload] = useState(0);
  const optionsKey = `${activeSchoolId ?? "no-school"}:${reload}`;
  const [loadedOptions, setLoadedOptions] = useState<LoadedOptions>({
    key: "",
    sessions: [],
    classes: [],
    parents: [],
    error: null,
  });
  const optionsAreCurrent = loadedOptions.key === optionsKey;
  const optionsLoading = !optionsAreCurrent;
  const optionsError = optionsAreCurrent ? loadedOptions.error : null;
  const sessions = optionsLoading || optionsError ? [] : loadedOptions.sessions;
  const classes = optionsLoading || optionsError ? [] : loadedOptions.classes;
  const parents = optionsLoading || optionsError ? [] : loadedOptions.parents;
  const [form, setForm] = useState(initialForm);
  const [parentLinks, setParentLinks] = useState<ParentLink[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void Promise.all([
      apiRequest<ListResponse<AcademicSessionOption>>("/academics/sessions/"),
      apiRequest<ListResponse<ClassOption>>("/academics/classes/"),
      apiRequest<ListResponse<ParentOption>>("/parents/"),
    ])
      .then(([sessionResponse, classResponse, parentResponse]) => {
        if (active) {
          setLoadedOptions({
            key: optionsKey,
            sessions: getRecords(sessionResponse),
            classes: getRecords(classResponse).filter(
              (schoolClass) => schoolClass.is_active,
            ),
            parents: getRecords(parentResponse).filter(
              (parent) => parent.email_verified,
            ),
            error: null,
          });
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setLoadedOptions({
            key: optionsKey,
            sessions: [],
            classes: [],
            parents: [],
            error: getApiError(
              caught,
              "Unable to load student registration options.",
            ),
          });
        }
      });

    return () => {
      active = false;
    };
  }, [optionsKey]);

  function updateField<Key extends keyof StudentForm>(
    key: Key,
    value: StudentForm[Key],
  ) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function updateParentLink(index: number, changes: Partial<ParentLink>) {
    setParentLinks((current) =>
      current.map((link, linkIndex) =>
        linkIndex === index
          ? { ...link, ...changes }
          : changes.is_primary_contact
            ? { ...link, is_primary_contact: false }
            : link,
      ),
    );
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);

    if (Boolean(form.academic_session_id) !== Boolean(form.class_id)) {
      setError(
        "Choose both an academic session and class to enroll the student.",
      );
      return;
    }

    setSaving(true);
    const payload: Record<string, unknown> = {
      first_name: form.first_name.trim(),
      middle_name: form.middle_name.trim(),
      last_name: form.last_name.trim(),
      date_of_birth: form.date_of_birth,
      gender: form.gender,
    };
    if (form.admission_number.trim()) {
      payload.admission_number = form.admission_number.trim();
    }
    if (form.academic_session_id && form.class_id) {
      payload.academic_session_id = form.academic_session_id;
      payload.class_id = form.class_id;
      if (form.enrollment_date) payload.enrollment_date = form.enrollment_date;
    }
    const selectedParentLinks = parentLinks.filter((link) => link.parent_id);
    if (selectedParentLinks.length) payload.parent_links = selectedParentLinks;

    try {
      const student = await apiRequest<{ admission_number: string }>(
        "/students/",
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
      );
      setForm(initialForm);
      setParentLinks([]);
      setMessage(
        `Student registered. Admission number: ${student.admission_number}`,
      );
    } catch (caught) {
      setError(getApiError(caught, "Unable to register this student."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          ScholVault
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Register student
        </h1>
        <p className="mt-2 max-w-3xl text-slate-600">
          Add a student, optionally enroll them in a class, and link verified
          parent accounts.
        </p>
      </header>

      {optionsLoading && (
        <p
          className="rounded-lg bg-white p-4 text-sm text-slate-600"
          role="status"
        >
          Loading sessions, classes, and parent accounts…
        </p>
      )}
      {optionsError && (
        <div
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <span>
            {optionsError} You can still register the student without enrollment
            or parent links.
          </span>
          <button
            className="rounded-md border border-red-200 px-3 py-1.5 font-medium hover:bg-red-100"
            onClick={() => setReload((current) => current + 1)}
            type="button"
          >
            Retry
          </button>
        </div>
      )}

      <form
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-5"
        onSubmit={(event) => void submit(event)}
      >
        {error && (
          <p
            className="rounded-md bg-red-50 p-3 text-sm text-red-800"
            role="alert"
          >
            {error}
          </p>
        )}
        {message && (
          <p
            className="rounded-md bg-emerald-50 p-3 text-sm text-emerald-800"
            role="status"
          >
            {message}
          </p>
        )}

        <fieldset className="grid gap-4 md:grid-cols-2">
          <legend className="mb-3 text-lg font-semibold text-slate-900">
            Student details
          </legend>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            First name *
            <input
              autoComplete="given-name"
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) =>
                updateField("first_name", event.target.value)
              }
              required
              value={form.first_name}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Middle name
            <input
              autoComplete="additional-name"
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) =>
                updateField("middle_name", event.target.value)
              }
              value={form.middle_name}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Last name *
            <input
              autoComplete="family-name"
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) => updateField("last_name", event.target.value)}
              required
              value={form.last_name}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Date of birth *
            <input
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) =>
                updateField("date_of_birth", event.target.value)
              }
              required
              type="date"
              value={form.date_of_birth}
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Gender *
            <select
              className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal"
              onChange={(event) => updateField("gender", event.target.value)}
              required
              value={form.gender}
            >
              <option value="">Select gender</option>
              <option value="FEMALE">Female</option>
              <option value="MALE">Male</option>
              <option value="OTHER">Other</option>
              <option value="NOT_SPECIFIED">Prefer not to say</option>
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Admission number
            <input
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
              onChange={(event) =>
                updateField("admission_number", event.target.value)
              }
              placeholder="Generated automatically if left blank"
              value={form.admission_number}
            />
          </label>
        </fieldset>

        <fieldset className="grid gap-4 border-t border-slate-200 pt-5 md:grid-cols-2">
          <legend className="mb-3 text-lg font-semibold text-slate-900">
            Initial enrollment (optional)
          </legend>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Academic session
            <select
              className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal disabled:bg-slate-100"
              disabled={optionsLoading || sessions.length === 0}
              onChange={(event) =>
                updateField("academic_session_id", event.target.value)
              }
              value={form.academic_session_id}
            >
              <option value="">Register without enrollment</option>
              {sessions.map((session) => (
                <option key={session.id} value={session.id}>
                  {session.name} ({session.start_date} to {session.end_date})
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Class
            <select
              className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal disabled:bg-slate-100"
              disabled={optionsLoading || classes.length === 0}
              onChange={(event) => updateField("class_id", event.target.value)}
              value={form.class_id}
            >
              <option value="">Choose a class</option>
              {classes.map((schoolClass) => (
                <option key={schoolClass.id} value={schoolClass.id}>
                  {schoolClass.name} (Level {schoolClass.level})
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Enrollment date
            <input
              className="rounded-md border border-slate-300 px-3 py-2 font-normal disabled:bg-slate-100"
              disabled={!form.academic_session_id || !form.class_id}
              onChange={(event) =>
                updateField("enrollment_date", event.target.value)
              }
              type="date"
              value={form.enrollment_date}
            />
            <span className="font-normal text-slate-500">
              Leave blank to use today’s date. Select both session and class to
              enroll.
            </span>
          </label>
          {sessions.length === 0 && !optionsLoading && !optionsError && (
            <p className="text-sm text-slate-600 md:col-span-2">
              No academic sessions available.{" "}
              <Link
                className="font-medium text-blue-700 underline"
                href="/admin/academics/sessions"
              >
                Create a session
              </Link>
              .
            </p>
          )}
          {classes.length === 0 && !optionsLoading && !optionsError && (
            <p className="text-sm text-slate-600 md:col-span-2">
              No active classes available.{" "}
              <Link
                className="font-medium text-blue-700 underline"
                href="/admin/academics/classes"
              >
                Create a class
              </Link>
              .
            </p>
          )}
        </fieldset>

        <fieldset className="space-y-4 border-t border-slate-200 pt-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <legend className="text-lg font-semibold text-slate-900">
              Parent or guardian links (optional)
            </legend>
            <button
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              disabled={optionsLoading || parents.length === 0}
              onClick={() =>
                setParentLinks((current) => [
                  ...current,
                  {
                    parent_id: "",
                    relationship_type: "GUARDIAN",
                    is_primary_contact: current.length === 0,
                    can_receive_notifications: true,
                  },
                ])
              }
              type="button"
            >
              Add parent
            </button>
          </div>
          {parentLinks.length === 0 && (
            <p className="text-sm text-slate-600">
              Link existing verified parent accounts. To add a new parent, use{" "}
              <Link
                className="font-medium text-blue-700 underline"
                href="/admin/parents"
              >
                Parent invitations
              </Link>
              .
            </p>
          )}
          {parentLinks.map((link, index) => (
            <div
              className="grid gap-3 rounded-lg border border-slate-200 p-4 md:grid-cols-2"
              key={index}
            >
              <label className="grid gap-1 text-sm font-medium text-slate-700">
                Parent account
                <select
                  className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal"
                  onChange={(event) =>
                    updateParentLink(index, { parent_id: event.target.value })
                  }
                  value={link.parent_id}
                >
                  <option value="">Choose a parent account</option>
                  {parents
                    .filter(
                      (parent) =>
                        parent.id === link.parent_id ||
                        !parentLinks.some(
                          (otherLink, otherIndex) =>
                            otherIndex !== index &&
                            otherLink.parent_id === parent.id,
                        ),
                    )
                    .map((parent) => (
                      <option key={parent.id} value={parent.id}>
                        {parent.first_name} {parent.last_name} ({parent.email})
                      </option>
                    ))}
                </select>
              </label>
              <label className="grid gap-1 text-sm font-medium text-slate-700">
                Relationship
                <select
                  className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal"
                  onChange={(event) =>
                    updateParentLink(index, {
                      relationship_type: event.target.value,
                    })
                  }
                  value={link.relationship_type}
                >
                  {relationshipTypes.map((relationship) => (
                    <option key={relationship.value} value={relationship.value}>
                      {relationship.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  checked={link.is_primary_contact}
                  onChange={(event) =>
                    updateParentLink(index, {
                      is_primary_contact: event.target.checked,
                    })
                  }
                  type="checkbox"
                />
                Primary contact
              </label>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  checked={link.can_receive_notifications}
                  onChange={(event) =>
                    updateParentLink(index, {
                      can_receive_notifications: event.target.checked,
                    })
                  }
                  type="checkbox"
                />
                Can receive notifications
              </label>
              <button
                className="justify-self-start text-sm font-medium text-red-700 underline md:col-span-2"
                onClick={() =>
                  setParentLinks((current) =>
                    current.filter((_, linkIndex) => linkIndex !== index),
                  )
                }
                type="button"
              >
                Remove parent
              </button>
            </div>
          ))}
          {!optionsLoading && parents.length === 0 && !optionsError && (
            <p className="text-sm text-slate-600">
              No parent accounts available.{" "}
              <Link
                className="font-medium text-blue-700 underline"
                href="/admin/parents"
              >
                Invite a parent
              </Link>
              .
            </p>
          )}
        </fieldset>

        <div className="flex items-center gap-3 border-t border-slate-200 pt-5">
          <button
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
            disabled={saving}
            type="submit"
          >
            {saving ? "Registering…" : "Register student"}
          </button>
        </div>
      </form>
    </section>
  );
}
