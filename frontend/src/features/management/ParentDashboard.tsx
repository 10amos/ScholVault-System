"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, apiRequest } from "@/services/api";

type Item = Record<string, unknown> & { id: string };
type UserProfile = { first_name: string; last_name: string };

function rows(payload: unknown): Item[] {
  if (Array.isArray(payload)) return payload as Item[];
  if (payload && typeof payload === "object" && "results" in payload) {
    return Array.isArray(payload.results) ? (payload.results as Item[]) : [];
  }
  return [];
}

export function ParentDashboard() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [students, setStudents] = useState<Item[]>([]);
  const [invoices, setInvoices] = useState<Item[]>([]);
  const [payments, setPayments] = useState<Item[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void Promise.all([
      apiRequest<UserProfile>("/auth/me/"),
      apiRequest<unknown>("/students/?limit=25"),
      apiRequest<unknown>("/invoices/?limit=25"),
      apiRequest<unknown>("/payments/allocations/?limit=10"),
    ])
      .then(([user, studentPayload, invoicePayload, paymentPayload]) => {
        if (!active) return;
        setProfile(user);
        setStudents(rows(studentPayload));
        setInvoices(rows(invoicePayload));
        setPayments(rows(paymentPayload));
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load your school-fee information.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <p role="status">Loading your dashboard…</p>;
  if (error) {
    return (
      <p className="rounded-lg bg-red-50 p-4 text-red-800" role="alert">
        {error}
      </p>
    );
  }

  const outstanding = invoices.filter(
    (invoice) => Number(invoice.balance_due ?? 0) > 0,
  );
  return (
    <section className="space-y-7">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          Parent portal
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Welcome{profile?.first_name ? `, ${profile.first_name}` : ""}
        </h1>
        <p className="mt-2 text-slate-600">
          View linked students and the fee records associated with your account.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Linked students</p>
          <p className="mt-2 text-3xl font-semibold">{students.length}</p>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Outstanding invoices</p>
          <p className="mt-2 text-3xl font-semibold">{outstanding.length}</p>
        </article>
      </div>
      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-semibold">Your students</h2>
          <Link className="text-sm font-medium text-blue-700" href="/parent/children">
            View all
          </Link>
        </div>
        {students.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No students are linked to your account yet.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {students.map((student) => (
              <li className="px-5 py-4" key={student.id}>
                <Link
                  className="font-medium text-blue-800 hover:underline"
                  href={`/parent/children/${student.id}`}
                >
                  {String(student.first_name)} {String(student.last_name)}
                </Link>
                <p className="mt-1 text-sm text-slate-500">
                  Admission {String(student.admission_number)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-semibold">Recent invoices</h2>
          <Link className="text-sm font-medium text-blue-700" href="/parent/invoices">
            View all
          </Link>
        </div>
        {invoices.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">No invoices are available.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {invoices.slice(0, 5).map((invoice) => (
              <li className="flex flex-wrap justify-between gap-2 px-5 py-4" key={invoice.id}>
                <Link
                  className="font-medium text-blue-800 hover:underline"
                  href={`/parent/invoices/${invoice.id}`}
                >
                  {String(invoice.invoice_number)}
                </Link>
                <span className="text-sm text-slate-600">
                  {String(invoice.status)} · balance {String(invoice.balance_due)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-4 text-lg font-semibold">
          Recent payment history
        </h2>
        {payments.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">No payments have been recorded.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {payments.slice(0, 5).map((payment) => (
              <li className="flex flex-wrap justify-between gap-2 px-5 py-4" key={payment.id}>
                <Link
                  className="font-medium text-blue-800 hover:underline"
                  href={`/parent/invoices/${payment.invoice}`}
                >
                  {String(payment.reference || "Payment")}
                </Link>
                <span className="text-sm text-slate-600">
                  {String(payment.amount)} · {String(payment.payment_method)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
