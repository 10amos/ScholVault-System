"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiRequest } from "@/services/api";
import {
  authorizePaymentPlan,
  createParentPaymentPlan,
  getAuthorizationTerms,
  getCollectionPolicies,
  getParentPaymentDashboard,
  getParentPaymentPlans,
  getPaymentAuthorizations,
  withdrawPaymentAuthorization,
  type AuthorizationTerms,
  type FeeCollectionPolicy,
  type ParentCollectionDashboard,
  type ParentPaymentPlan,
  type PaymentAuthorization,
} from "@/services/collections";

type InvoiceOption = {
  id: string;
  invoice_number: string;
  student_name?: string;
  balance_due: string;
  currency?: string;
  status: string;
  due_date: string;
};

function formatMoney(value: string | number, currency = "NGN") {
  return `${currency} ${Number(value).toLocaleString("en-NG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function statusBadgeClass(status: string) {
  switch (status) {
    case "ACTIVE":
    case "AUTHORIZED":
    case "PAID":
    case "SUCCESSFUL":
    case "COMPLETED":
      return "bg-emerald-50 text-emerald-800 border-emerald-200";
    case "PENDING":
    case "PARTIALLY_PAID":
    case "PROCESSING":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "FAILED":
    case "DEFAULTED":
    case "OVERDUE":
    case "WITHDRAWN":
      return "bg-red-50 text-red-800 border-red-200";
    default:
      return "bg-slate-100 text-slate-700 border-slate-200";
  }
}

export function ParentPaymentDashboard() {
  const [dashboard, setDashboard] = useState<ParentCollectionDashboard | null>(
    null,
  );
  const [plans, setPlans] = useState<ParentPaymentPlan[]>([]);
  const [authorizations, setAuthorizations] = useState<PaymentAuthorization[]>(
    [],
  );
  const [policies, setPolicies] = useState<FeeCollectionPolicy[]>([]);
  const [invoices, setInvoices] = useState<InvoiceOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Create plan form state
  const [selectedInvoiceId, setSelectedInvoiceId] = useState("");
  const [selectedPolicyId, setSelectedPolicyId] = useState("");
  const [frequency, setFrequency] =
    useState<ParentPaymentPlan["frequency"]>("MONTHLY");
  const [instalmentCount, setInstalmentCount] = useState("3");
  const [creating, setCreating] = useState(false);

  // Authorization review state
  const [termsModal, setTermsModal] = useState<AuthorizationTerms | null>(null);
  const [termsConfirmed, setTermsConfirmed] = useState(false);
  const [authorizing, setAuthorizing] = useState(false);
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    const [
      dashboardData,
      plansPage,
      authPage,
      policiesPage,
      invoicePayload,
    ] = await Promise.all([
      getParentPaymentDashboard(),
      getParentPaymentPlans(),
      getPaymentAuthorizations(),
      getCollectionPolicies(),
      apiRequest<{ results?: InvoiceOption[] } | InvoiceOption[]>(
        "/invoices/?limit=100",
      ),
    ]);
    const invoiceList = Array.isArray(invoicePayload)
      ? invoicePayload
      : invoicePayload.results ?? [];
    const payableInvoices = invoiceList.filter(
      (inv) =>
        Number(inv.balance_due) > 0 &&
        ["ISSUED", "PARTIALLY_PAID", "OVERDUE"].includes(inv.status),
    );

    setDashboard(dashboardData);
    setPlans(plansPage.results);
    setAuthorizations(authPage.results);
    setPolicies(policiesPage.results);
    setInvoices(payableInvoices);
    const firstInvoice = payableInvoices[0];
    if (!selectedInvoiceId && firstInvoice) {
      setSelectedInvoiceId(firstInvoice.id);
    }
    const firstPolicy = policiesPage.results[0];
    if (!selectedPolicyId && firstPolicy) {
      setSelectedPolicyId(firstPolicy.id);
      setFrequency(firstPolicy.collection_frequency);
    }
  }, [selectedInvoiceId, selectedPolicyId]);

  useEffect(() => {
    let active = true;
    async function init() {
      try {
        await loadAll();
        if (active) setError(null);
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load parent payment dashboard.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [loadAll]);

  async function handleCreatePlan(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedInvoiceId || !selectedPolicyId) {
      setError("Select an invoice and an active collection policy.");
      return;
    }
    setCreating(true);
    setError(null);
    setFeedback(null);
    try {
      const count = Number(instalmentCount);
      const created = await createParentPaymentPlan({
        invoice_id: selectedInvoiceId,
        collection_policy_id: selectedPolicyId,
        frequency,
        instalment_count: frequency === "ONE_TIME" ? 1 : count,
      });
      setFeedback(
        `Payment plan created for invoice ${created.invoice_number}. Review and authorize it below to enable automatic wallet collections.`,
      );
      await loadAll();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to create payment plan.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function openAuthorizationTerms(planId: string) {
    setError(null);
    setFeedback(null);
    setTermsConfirmed(false);
    try {
      const terms = await getAuthorizationTerms(planId);
      setTermsModal(terms);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to load authorization terms.",
      );
    }
  }

  async function handleAuthorizePlan() {
    if (!termsModal || !termsConfirmed) return;
    setAuthorizing(true);
    setError(null);
    try {
      await authorizePaymentPlan(
        termsModal.payment_plan_id,
        true,
        termsModal.terms_version,
      );
      setTermsModal(null);
      setTermsConfirmed(false);
      setFeedback(
        `Automatic wallet collection authorized for invoice ${termsModal.invoice_number}.`,
      );
      await loadAll();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to authorize payment plan.",
      );
    } finally {
      setAuthorizing(false);
    }
  }

  async function handleWithdrawAuthorization(authId: string) {
    if (
      !window.confirm(
        "Withdraw this payment authorization? Future scheduled wallet collections for this plan will be paused.",
      )
    ) {
      return;
    }
    setWithdrawingId(authId);
    setError(null);
    setFeedback(null);
    try {
      await withdrawPaymentAuthorization(authId);
      setFeedback("Payment authorization withdrawn and plan paused.");
      await loadAll();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to withdraw authorization.",
      );
    } finally {
      setWithdrawingId(null);
    }
  }

  if (loading) {
    return (
      <p className="text-sm text-slate-600" role="status">
        Loading payment dashboard…
      </p>
    );
  }

  const currency = dashboard?.currency ?? "NGN";

  return (
    <section className="space-y-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
            Parent portal
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
            Payment plans &amp; automatic collections
          </h1>
          <p className="mt-2 text-slate-600">
            Manage instalment schedules, wallet authorizations, and scheduled
            deduction history.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            href={
              dashboard?.wallet
                ? `/parent/wallet/deposit?wallet=${dashboard.wallet.id}`
                : "/parent/wallet"
            }
          >
            Fund wallet
          </Link>
          <Link
            className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            href="/parent/invoices"
          >
            View invoices
          </Link>
        </div>
      </header>

      {error && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      {feedback && (
        <p
          className="rounded-md bg-emerald-50 p-3 text-sm text-emerald-800"
          role="status"
        >
          {feedback}
        </p>
      )}

      {dashboard && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">Wallet available balance</p>
            <p className="mt-2 text-2xl font-semibold text-slate-950">
              {dashboard.wallet
                ? formatMoney(
                    dashboard.wallet.available_balance,
                    dashboard.wallet.currency,
                  )
                : "No wallet"}
            </p>
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">Active / pending plans</p>
            <p className="mt-2 text-2xl font-semibold text-slate-950">
              {dashboard.plans.active} active · {dashboard.plans.pending} pending
            </p>
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">Total paid on plans</p>
            <p className="mt-2 text-2xl font-semibold text-emerald-700">
              {formatMoney(dashboard.plans.total_paid_amount, currency)}
            </p>
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">Next scheduled collection</p>
            {dashboard.next_collection ? (
              <p className="mt-2 text-lg font-semibold text-slate-950">
                {formatMoney(
                  dashboard.next_collection.remaining_amount,
                  dashboard.next_collection.currency,
                )}{" "}
                <span className="block text-xs font-normal text-slate-500">
                  Due {dashboard.next_collection.due_date} ·{" "}
                  {dashboard.next_collection.invoice_number}
                </span>
              </p>
            ) : (
              <p className="mt-2 text-sm text-slate-500">None scheduled</p>
            )}
          </article>
        </div>
      )}

      {/* Create Payment Plan */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-lg font-semibold text-slate-950">
          Set up a new payment plan
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Plans remain pending until you explicitly review and authorize wallet
          collection terms.
        </p>
        {invoices.length === 0 || policies.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">
            {invoices.length === 0
              ? "You have no open invoices eligible for a new payment plan."
              : "No active fee collection policies are currently available."}
          </p>
        ) : (
          <form
            className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
            onSubmit={handleCreatePlan}
          >
            <label className="block text-sm">
              <span className="font-medium text-slate-700">Invoice</span>
              <select
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                onChange={(e) => setSelectedInvoiceId(e.target.value)}
                value={selectedInvoiceId}
              >
                {invoices.map((inv) => (
                  <option key={inv.id} value={inv.id}>
                    {inv.invoice_number} (
                    {formatMoney(inv.balance_due, inv.currency ?? currency)})
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-sm">
              <span className="font-medium text-slate-700">
                Collection policy
              </span>
              <select
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                onChange={(e) => {
                  const id = e.target.value;
                  setSelectedPolicyId(id);
                  const pol = policies.find((p) => p.id === id);
                  if (pol) setFrequency(pol.collection_frequency);
                }}
                value={selectedPolicyId}
              >
                {policies.map((pol) => (
                  <option key={pol.id} value={pol.id}>
                    {pol.name} ({pol.collection_frequency})
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-sm">
              <span className="font-medium text-slate-700">Frequency</span>
              <select
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
                onChange={(e) =>
                  setFrequency(
                    e.target.value as ParentPaymentPlan["frequency"],
                  )
                }
                value={frequency}
              >
                <option value="MONTHLY">Monthly</option>
                <option value="WEEKLY">Weekly</option>
                <option value="ONE_TIME">One-time</option>
              </select>
            </label>

            <label className="block text-sm">
              <span className="font-medium text-slate-700">Instalments</span>
              <input
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                disabled={frequency === "ONE_TIME"}
                max={24}
                min={1}
                onChange={(e) => setInstalmentCount(e.target.value)}
                type="number"
                value={frequency === "ONE_TIME" ? "1" : instalmentCount}
              />
            </label>

            <div className="sm:col-span-2 lg:col-span-4">
              <button
                className="rounded-md bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                disabled={creating}
                type="submit"
              >
                {creating ? "Creating plan…" : "Create payment plan"}
              </button>
            </div>
          </form>
        )}
      </section>

      {/* Authorization Terms Modal / Panel */}
      {termsModal && (
        <section
          aria-label="Authorization terms"
          className="rounded-xl border-2 border-blue-600 bg-blue-50/40 p-6"
        >
          <h2 className="text-lg font-semibold text-slate-950">
            Authorize automatic wallet collection — {termsModal.invoice_number}
          </h2>
          <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
            {termsModal.terms}
          </p>
          <p className="mt-3 text-sm font-medium text-slate-900">
            Total authorized amount:{" "}
            {formatMoney(termsModal.authorized_amount, termsModal.currency)} ·{" "}
            {termsModal.frequency} ({termsModal.instalments.length} instalments)
          </p>
          <ul className="mt-3 grid gap-2 sm:grid-cols-3">
            {termsModal.instalments.map((item) => (
              <li
                className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700"
                key={item.number}
              >
                #{item.number} · {item.due_date} ·{" "}
                {formatMoney(item.amount_due, termsModal.currency)}
              </li>
            ))}
          </ul>
          <label className="mt-4 flex items-center gap-2 text-sm text-slate-800">
            <input
              checked={termsConfirmed}
              onChange={(e) => setTermsConfirmed(e.target.checked)}
              type="checkbox"
            />
            <span>
              I confirm and authorize automatic debits from my school wallet
              according to this schedule (terms {termsModal.terms_version}).
            </span>
          </label>
          <div className="mt-4 flex gap-3">
            <button
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
              disabled={!termsConfirmed || authorizing}
              onClick={handleAuthorizePlan}
              type="button"
            >
              {authorizing ? "Authorizing…" : "Confirm authorization"}
            </button>
            <button
              className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              onClick={() => setTermsModal(null)}
              type="button"
            >
              Cancel
            </button>
          </div>
        </section>
      )}

      {/* Payment Plans */}
      <section className="space-y-4">
        <h2 className="text-lg font-semibold text-slate-950">
          Your payment plans
        </h2>
        {plans.length === 0 ? (
          <p className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
            No payment plans created yet.
          </p>
        ) : (
          <div className="space-y-4">
            {plans.map((plan) => (
              <article
                className="rounded-xl border border-slate-200 bg-white p-5"
                key={plan.id}
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Link
                        className="font-semibold text-blue-800 hover:underline"
                        href={`/parent/invoices/${plan.invoice}`}
                      >
                        {plan.invoice_number}
                      </Link>
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusBadgeClass(plan.status)}`}
                      >
                        {plan.status}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      {plan.student_name} · {plan.policy_name} ·{" "}
                      {plan.frequency}
                    </p>
                  </div>
                  <div className="text-right text-sm">
                    <p className="font-semibold text-slate-950">
                      Paid {formatMoney(plan.amount_paid, plan.currency)} /{" "}
                      {formatMoney(plan.total_amount, plan.currency)}
                    </p>
                    <p className="text-slate-500">
                      Outstanding:{" "}
                      {formatMoney(plan.outstanding_amount, plan.currency)}
                    </p>
                  </div>
                </div>

                {plan.status === "PENDING" && (
                  <div className="mt-4">
                    <button
                      className="rounded-md bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
                      onClick={() => openAuthorizationTerms(plan.id)}
                      type="button"
                    >
                      Review &amp; authorize plan
                    </button>
                  </div>
                )}

                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500">
                      <tr>
                        <th className="py-2 pr-4">#</th>
                        <th className="py-2 pr-4">Due date</th>
                        <th className="py-2 pr-4">Amount due</th>
                        <th className="py-2 pr-4">Paid</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {plan.instalments.map((inst) => (
                        <tr key={inst.id}>
                          <td className="py-2 pr-4">{inst.instalment_number}</td>
                          <td className="py-2 pr-4">{inst.due_date}</td>
                          <td className="py-2 pr-4">
                            {formatMoney(inst.amount_due, plan.currency)}
                          </td>
                          <td className="py-2 pr-4">
                            {formatMoney(inst.amount_paid, plan.currency)}
                          </td>
                          <td className="py-2">
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusBadgeClass(inst.status)}`}
                            >
                              {inst.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Authorizations */}
      <section className="rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-4 text-lg font-semibold text-slate-950">
          Wallet collection authorizations
        </h2>
        {authorizations.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No payment authorizations recorded yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3">Invoice</th>
                  <th className="px-4 py-3">Authorized</th>
                  <th className="px-4 py-3">Expires</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {authorizations.map((auth) => (
                  <tr key={auth.id}>
                    <td className="px-4 py-3 font-mono text-xs">
                      {auth.authorization_reference}
                    </td>
                    <td className="px-4 py-3">{auth.invoice_number}</td>
                    <td className="px-4 py-3">
                      {formatMoney(auth.authorized_amount, auth.currency)}
                    </td>
                    <td className="px-4 py-3">{auth.expiry_date}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusBadgeClass(auth.authorization_status)}`}
                      >
                        {auth.authorization_status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {auth.authorization_status === "AUTHORIZED" ? (
                        <button
                          className="rounded-md border border-red-300 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                          disabled={withdrawingId === auth.id}
                          onClick={() => handleWithdrawAuthorization(auth.id)}
                          type="button"
                        >
                          {withdrawingId === auth.id
                            ? "Withdrawing…"
                            : "Withdraw"}
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">
                          {auth.withdrawn_at
                            ? `Withdrawn ${new Date(auth.withdrawn_at).toLocaleDateString()}`
                            : "Inactive"}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Collection Attempts */}
      <section className="rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-4 text-lg font-semibold text-slate-950">
          Scheduled collection attempts
        </h2>
        {!dashboard || dashboard.recent_attempts.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No automated collection attempts have run yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3">Invoice</th>
                  <th className="px-4 py-3">Instalment</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {dashboard.recent_attempts.map((attempt) => (
                  <tr key={attempt.id}>
                    <td className="px-4 py-3 font-mono text-xs">
                      {attempt.attempt_reference}
                    </td>
                    <td className="px-4 py-3">{attempt.invoice_number}</td>
                    <td className="px-4 py-3">
                      #{attempt.instalment_number} (try {attempt.attempt_number})
                    </td>
                    <td className="px-4 py-3">
                      {formatMoney(attempt.amount, attempt.currency)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusBadgeClass(attempt.status)}`}
                      >
                        {attempt.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {attempt.failure_reason ||
                        attempt.wallet_payment_reference ||
                        "Scheduled"}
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
