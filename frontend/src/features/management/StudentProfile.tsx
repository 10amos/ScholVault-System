"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

import { API_BASE_URL, ApiError, apiRequest } from "@/services/api";

type Enrollment = {
  id: string;
  academic_session_name: string;
  class_name: string;
  class_level_number: number;
  enrollment_date: string;
  withdrawal_date: string | null;
  status: string;
};

type StudentParent = {
  relationship_id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  relationship_type: string;
  is_primary_contact: boolean;
};

type StudentInvoice = {
  id: string;
  invoice_number: string;
  status: string;
  total_amount: string | number;
  balance_due: string | number;
  due_date: string | null;
};

type StudentProfileData = {
  admission_number: string;
  first_name: string;
  middle_name: string;
  last_name: string;
  date_of_birth: string;
  gender: string;
  profile_photo: string | null;
  status: string;
  enrollment_history: Enrollment[];
  parents: StudentParent[];
  invoices: StudentInvoice[];
  outstanding_balance: string | number;
};

function formatDate(value: string | null | undefined) {
  if (!value) return "—";
  const dateValue = value.slice(0, 10);
  const date = new Date(`${dateValue}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-NG", { dateStyle: "medium" }).format(date);
}

function formatMoney(value: string | number) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  return `₦${amount.toLocaleString("en-NG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function formatLabel(value: string) {
  return value
    .toLowerCase()
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function statusClasses(status: string) {
  switch (status) {
    case "ACTIVE":
    case "ENROLLED":
    case "PAID":
    case "COMPLETED":
      return "border-emerald-200 bg-emerald-50 text-emerald-800";
    case "PENDING":
    case "PARTIALLY_PAID":
      return "border-amber-200 bg-amber-50 text-amber-800";
    case "INACTIVE":
    case "WITHDRAWN":
    case "OVERDUE":
    case "FAILED":
      return "border-red-200 bg-red-50 text-red-800";
    default:
      return "border-slate-200 bg-slate-100 text-slate-700";
  }
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-1 text-xs font-medium ${statusClasses(status)}`}
    >
      {formatLabel(status)}
    </span>
  );
}

function photoUrl(path: string | null) {
  return path ? new URL(path, API_BASE_URL).toString() : null;
}

export function StudentProfile({ studentId }: { studentId: string }) {
  const [student, setStudent] = useState<StudentProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    void apiRequest<StudentProfileData>(
      `/students/${encodeURIComponent(studentId)}/`,
    )
      .then((data) => {
        if (active) {
          setStudent(data);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load this student profile.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [reload, studentId]);

  if (loading) {
    return (
      <p className="text-sm text-slate-600" role="status">
        Loading student profile…
      </p>
    );
  }

  if (!student) {
    return (
      <section className="space-y-4">
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
          Student profile
        </h1>
        <p
          className="rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          {error ?? "Unable to load this student profile."}
        </p>
        <button
          className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          onClick={() => {
            setLoading(true);
            setReload((current) => current + 1);
          }}
          type="button"
        >
          Retry
        </button>
      </section>
    );
  }

  const name = [student.first_name, student.middle_name, student.last_name]
    .filter(Boolean)
    .join(" ");
  const imageUrl = photoUrl(student.profile_photo);

  return (
    <section className="space-y-6">
      <header className="flex flex-wrap items-center gap-4">
        <div className="flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-blue-100 text-lg font-semibold text-blue-800">
          {imageUrl ? (
            <Image
              alt=""
              className="size-full object-cover"
              height={64}
              src={imageUrl}
              unoptimized
              width={64}
            />
          ) : (
            `${student.first_name.charAt(0)}${student.last_name.charAt(0)}`.toUpperCase()
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
            Student profile
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">
            {name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Admission number: {student.admission_number}
          </p>
        </div>
        <StatusBadge status={student.status} />
      </header>

      <div className="grid gap-4 sm:grid-cols-3">
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Outstanding balance</p>
          <p className="mt-2 text-2xl font-semibold text-slate-950">
            {formatMoney(student.outstanding_balance)}
          </p>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Parents and guardians</p>
          <p className="mt-2 text-2xl font-semibold text-slate-950">
            {student.parents.length}
          </p>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Recent invoices</p>
          <p className="mt-2 text-2xl font-semibold text-slate-950">
            {student.invoices.length}
          </p>
        </article>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <h2 className="text-lg font-semibold text-slate-950">
            Student information
          </h2>
          <dl className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Date of birth
              </dt>
              <dd className="mt-1 text-sm text-slate-900">
                {formatDate(student.date_of_birth)}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Gender
              </dt>
              <dd className="mt-1 text-sm text-slate-900">
                {formatLabel(student.gender)}
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
          <h2 className="text-lg font-semibold text-slate-950">
            Enrollment history
          </h2>
          {student.enrollment_history.length === 0 ? (
            <p className="mt-4 text-sm text-slate-600">
              No enrollment history is available.
            </p>
          ) : (
            <div className="mt-4 space-y-3">
              {student.enrollment_history.map((enrollment) => (
                <article
                  className="rounded-lg border border-slate-100 bg-slate-50 p-4"
                  key={enrollment.id}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-slate-900">
                        {enrollment.class_name}
                        {enrollment.class_level_number
                          ? ` · Level ${enrollment.class_level_number}`
                          : ""}
                      </h3>
                      <p className="mt-1 text-sm text-slate-600">
                        {enrollment.academic_session_name}
                      </p>
                    </div>
                    <StatusBadge status={enrollment.status} />
                  </div>
                  <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-slate-500">
                        Enrollment date
                      </dt>
                      <dd className="mt-1 text-slate-800">
                        {formatDate(enrollment.enrollment_date)}
                      </dd>
                    </div>
                    {enrollment.withdrawal_date && (
                      <div>
                        <dt className="text-xs text-slate-500">
                          Withdrawal date
                        </dt>
                        <dd className="mt-1 text-slate-800">
                          {formatDate(enrollment.withdrawal_date)}
                        </dd>
                      </div>
                    )}
                  </dl>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <h2 className="text-lg font-semibold text-slate-950">
          Parents and guardians
        </h2>
        {student.parents.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">
            No parents or guardians are linked to this student.
          </p>
        ) : (
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {student.parents.map((parent) => (
              <article
                className="rounded-lg border border-slate-200 p-4"
                key={parent.relationship_id}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-semibold text-slate-900">
                    {parent.first_name} {parent.last_name}
                  </h3>
                  {parent.is_primary_contact && (
                    <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-800">
                      Primary contact
                    </span>
                  )}
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {formatLabel(parent.relationship_type)}
                </p>
                <dl className="mt-3 space-y-2 text-sm">
                  <div>
                    <dt className="sr-only">Email</dt>
                    <dd>
                      <a
                        className="text-blue-700 hover:underline"
                        href={`mailto:${parent.email}`}
                      >
                        {parent.email}
                      </a>
                    </dd>
                  </div>
                  {parent.phone_number && (
                    <div>
                      <dt className="sr-only">Phone</dt>
                      <dd>
                        <a
                          className="text-blue-700 hover:underline"
                          href={`tel:${parent.phone_number}`}
                        >
                          {parent.phone_number}
                        </a>
                      </dd>
                    </div>
                  )}
                </dl>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
        <h2 className="text-lg font-semibold text-slate-950">
          Recent invoices
        </h2>
        {student.invoices.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">
            No invoices have been issued for this student.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-3 py-3 font-semibold" scope="col">
                    Invoice
                  </th>
                  <th className="px-3 py-3 font-semibold" scope="col">
                    Status
                  </th>
                  <th className="px-3 py-3 font-semibold" scope="col">
                    Total
                  </th>
                  <th className="px-3 py-3 font-semibold" scope="col">
                    Balance due
                  </th>
                  <th className="px-3 py-3 font-semibold" scope="col">
                    Due date
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {student.invoices.map((invoice) => (
                  <tr key={invoice.id}>
                    <td className="whitespace-nowrap px-3 py-3 font-medium text-slate-900">
                      {invoice.invoice_number}
                    </td>
                    <td className="px-3 py-3">
                      <StatusBadge status={invoice.status} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 text-slate-700">
                      {formatMoney(invoice.total_amount)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 text-slate-700">
                      {formatMoney(invoice.balance_due)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 text-slate-700">
                      {formatDate(invoice.due_date)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </section>
  );
}
