"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, apiRequest } from "@/services/api";
import {
  activateCollectionPolicy,
  createCollectionPolicy,
  getCollectionAttempts,
  getCollectionPolicies,
  getParentPaymentPlans,
  getSchoolCollectionDashboard,
  pauseCollectionPolicy,
  resumeCollectionPolicy,
  scheduleCollectionPolicy,
  type CollectionAttempt,
  type FeeCollectionPolicy,
  type ParentPaymentPlan,
  type SchoolCollectionDashboard,
} from "@/services/collections";

type OptionItem = { id: string; name: string };

function rows<T>(payload: { results?: T[] } | T[]): T[] {
  return Array.isArray(payload) ? payload : payload.results ?? [];
}

function formatMoney(value: string | number, currency = "NGN") {
  return `${currency} ${Number(value).toLocaleString("en-NG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function statusBadgeClass(status: string) {
  switch (status) {
    case "ACTIVE":
    case "SUCCESSFUL":
    case "COMPLETED":
      return "bg-emerald-50 text-emerald-800 border-emerald-200";
    case "SCHEDULED":
    case "PENDING":
    case "PROCESSING":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "FAILED":
    case "DEFAULTED":
    case "PAUSED":
    case "CANCELLED":
      return "bg-red-50 text-red-800 border-red-200";
    default:
      return "bg-slate-100 text-slate-700 border-slate-200";
  }
}

export function SchoolCollectionDashboard({
  portalLabel = "School collections",
}: {
  portalLabel?: string;
}) {
  const [dashboard, setDashboard] = useState<SchoolCollectionDashboard | null>(
    null,
  );
  const [policies, setPolicies] = useState<FeeCollectionPolicy[]>([]);
  const [plans, setPlans] = useState<ParentPaymentPlan[]>([]);
  const [attempts, setAttempts] = useState<CollectionAttempt[]>([]);
  const [sessions, setSessions] = useState<OptionItem[]>([]);
  const [terms, setTerms] = useState<OptionItem[]>([]);
  const [categories, setCategories] = useState<OptionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [planStatusFilter, setPlanStatusFilter] = useState("");
  const [attemptStatusFilter, setAttemptStatusFilter] = useState("");
  const [busyPolicyId, setBusyPolicyId] = useState<string | null>(null);

  // New policy form
  const [name, setName] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [termId, setTermId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [firstDate, setFirstDate] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [frequency, setFrequency] =
    useState<FeeCollectionPolicy["collection_frequency"]>("MONTHLY");
  const [allowInstallments, setAllowInstallments] = useState(true);
  const [allowPartial, setAllowPartial] = useState(true);
  const [maxRetries, setMaxRetries] = useState("3");
  const [retryInterval, setRetryInterval] = useState("3");
  const [creating, setCreating] = useState(false);

  const loadData = useCallback(async () => {
    const [
      dashboardData,
      policiesPage,
      plansPage,
      attemptsPage,
      sessionsPayload,
      termsPayload,
      categoriesPayload,
    ] = await Promise.all([
      getSchoolCollectionDashboard(),
      getCollectionPolicies(),
      getParentPaymentPlans(planStatusFilter || undefined),
      getCollectionAttempts({
        status: attemptStatusFilter || undefined,
      }),
      apiRequest<{ results?: OptionItem[] } | OptionItem[]>(
        "/academics/sessions/?limit=50",
      ),
      apiRequest<{ results?: OptionItem[] } | OptionItem[]>(
        "/academics/terms/?limit=50",
      ),
      apiRequest<{ results?: OptionItem[] } | OptionItem[]>(
        "/fees/categories/?limit=50",
      ),
    ]);
    const sessionRows = rows(sessionsPayload);
    const termRows = rows(termsPayload);
    const categoryRows = rows(categoriesPayload);

    setDashboard(dashboardData);
    setPolicies(policiesPage.results);
    setPlans(plansPage.results);
    setAttempts(attemptsPage.results);
    setSessions(sessionRows);
    setTerms(termRows);
    setCategories(categoryRows);
    const firstSession = sessionRows[0];
    const firstTerm = termRows[0];
    if (!sessionId && firstSession) setSessionId(firstSession.id);
    if (!termId && firstTerm) setTermId(firstTerm.id);
  }, [attemptStatusFilter, planStatusFilter, sessionId, termId]);

  useEffect(() => {
    let active = true;
    async function init() {
      try {
        await loadData();
        if (active) setError(null);
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load collections dashboard.",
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
  }, [loadData]);

  async function handleCreatePolicy(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim() || !sessionId || !termId || !startDate || !firstDate || !dueDate) {
      setError("Complete all required policy fields.");
      return;
    }
    setCreating(true);
    setError(null);
    setFeedback(null);
    try {
      const created = await createCollectionPolicy({
        name: name.trim(),
        academic_session: sessionId,
        term: termId,
        fee_category: categoryId || null,
        collection_start_date: startDate,
        first_collection_date: firstDate,
        collection_due_date: dueDate,
        collection_frequency: frequency,
        allow_partial_collection: allowPartial,
        allow_installments: allowInstallments,
        maximum_retry_attempts: Number(maxRetries) || 0,
        retry_interval_days: Number(retryInterval) || 1,
        notification_enabled: true,
      });
      setName("");
      setFeedback(
        `Policy "${created.name}" created in DRAFT status. Schedule and activate it when ready.`,
      );
      await loadData();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to create collection policy.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function handlePolicyAction(
    policyId: string,
    action: "schedule" | "activate" | "pause" | "resume",
  ) {
    setBusyPolicyId(policyId);
    setError(null);
    setFeedback(null);
    try {
      if (action === "schedule") await scheduleCollectionPolicy(policyId);
      else if (action === "activate") await activateCollectionPolicy(policyId);
      else if (action === "pause") await pauseCollectionPolicy(policyId);
      else await resumeCollectionPolicy(policyId);
      setFeedback(`Collection policy updated (${action}).`);
      await loadData();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to update collection policy status.",
      );
    } finally {
      setBusyPolicyId(null);
    }
  }

  if (loading) {
    return (
      <p className="text-sm text-slate-600" role="status">
        Loading collections dashboard…
      </p>
    );
  }

  const currency = dashboard?.currency ?? "NGN";

  return (
    <section className="space-y-8">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          {portalLabel}
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Automated fee collections
        </h1>
        <p className="mt-2 text-slate-600">
          Configure school collection policies, monitor parent payment plans,
          and audit scheduled wallet debit attempts.
        </p>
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
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <article className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm text-slate-500">Collection policies</p>
              <p className="mt-2 text-2xl font-semibold text-slate-950">
                {dashboard.policies.active} active
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {dashboard.policies.draft} draft · {dashboard.policies.paused}{" "}
                paused
              </p>
            </article>
            <article className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm text-slate-500">Parent payment plans</p>
              <p className="mt-2 text-2xl font-semibold text-slate-950">
                {dashboard.plans.active} active
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {dashboard.plans.pending} pending · {dashboard.plans.defaulted}{" "}
                defaulted · {dashboard.plans.completed} completed
              </p>
            </article>
            <article className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm text-slate-500">Collected via plans</p>
              <p className="mt-2 text-2xl font-semibold text-emerald-700">
                {formatMoney(dashboard.plans.total_collected_amount, currency)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Outstanding:{" "}
                {formatMoney(dashboard.plans.total_outstanding_amount, currency)}
              </p>
            </article>
            <article className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm text-slate-500">Collection attempts</p>
              <p className="mt-2 text-2xl font-semibold text-slate-950">
                {dashboard.attempts.successful} / {dashboard.attempts.total}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {dashboard.attempts.failed} failed ·{" "}
                {dashboard.invoices.overdue_count} overdue invoices
              </p>
            </article>
          </div>

          {dashboard.attempts.failed_by_reason.length > 0 && (
            <section className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">
                Failure breakdown
              </h2>
              <div className="mt-3 flex flex-wrap gap-3">
                {dashboard.attempts.failed_by_reason.map((item) => (
                  <span
                    className="rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-medium text-red-800"
                    key={item.failure_reason || "UNKNOWN"}
                  >
                    {item.failure_reason || "UNKNOWN"}: {item.count}
                  </span>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {/* Create Collection Policy */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-lg font-semibold text-slate-950">
          Create fee collection policy
        </h2>
        <form
          className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
          onSubmit={handleCreatePolicy}
        >
          <label className="block text-sm sm:col-span-2">
            <span className="font-medium text-slate-700">Policy name</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. 2026 First Term Tuition Auto-Collection"
              required
              type="text"
              value={name}
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Academic session</span>
            <select
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
              onChange={(e) => setSessionId(e.target.value)}
              value={sessionId}
            >
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Term</span>
            <select
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
              onChange={(e) => setTermId(e.target.value)}
              value={termId}
            >
              {terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">
              Fee category (optional)
            </span>
            <select
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
              onChange={(e) => setCategoryId(e.target.value)}
              value={categoryId}
            >
              <option value="">All fee categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Window start</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              onChange={(e) => setStartDate(e.target.value)}
              required
              type="date"
              value={startDate}
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">
              First collection date
            </span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              onChange={(e) => setFirstDate(e.target.value)}
              required
              type="date"
              value={firstDate}
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Window due date</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              onChange={(e) => setDueDate(e.target.value)}
              required
              type="date"
              value={dueDate}
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Frequency</span>
            <select
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
              onChange={(e) =>
                setFrequency(
                  e.target.value as FeeCollectionPolicy["collection_frequency"],
                )
              }
              value={frequency}
            >
              <option value="MONTHLY">Monthly</option>
              <option value="WEEKLY">Weekly</option>
              <option value="ONE_TIME">One-time</option>
              <option value="CUSTOM">Custom</option>
            </select>
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Max retries</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              max={10}
              min={0}
              onChange={(e) => setMaxRetries(e.target.value)}
              type="number"
              value={maxRetries}
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-slate-700">
              Retry interval (days)
            </span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              max={30}
              min={1}
              onChange={(e) => setRetryInterval(e.target.value)}
              type="number"
              value={retryInterval}
            />
          </label>
          <div className="flex items-center gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                checked={allowInstallments}
                onChange={(e) => setAllowInstallments(e.target.checked)}
                type="checkbox"
              />
              <span>Allow instalments</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                checked={allowPartial}
                onChange={(e) => setAllowPartial(e.target.checked)}
                type="checkbox"
              />
              <span>Allow partial</span>
            </label>
          </div>
          <div className="sm:col-span-2 lg:col-span-4">
            <button
              className="rounded-md bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              disabled={creating}
              type="submit"
            >
              {creating ? "Creating…" : "Create policy"}
            </button>
          </div>
        </form>
      </section>

      {/* Policies List */}
      <section className="rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-4 text-lg font-semibold text-slate-950">
          Fee collection policies
        </h2>
        {policies.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No collection policies configured yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Frequency</th>
                  <th className="px-4 py-3">Window</th>
                  <th className="px-4 py-3">Retries</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {policies.map((pol) => (
                  <tr key={pol.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {pol.name}
                    </td>
                    <td className="px-4 py-3">{pol.collection_frequency}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {pol.collection_start_date} → {pol.collection_due_date}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {pol.maximum_retry_attempts}x / {pol.retry_interval_days}d
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusBadgeClass(pol.status)}`}
                      >
                        {pol.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2">
                        {pol.status === "DRAFT" && (
                          <button
                            className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
                            disabled={busyPolicyId === pol.id}
                            onClick={() =>
                              handlePolicyAction(pol.id, "schedule")
                            }
                            type="button"
                          >
                            Schedule
                          </button>
                        )}
                        {pol.status === "SCHEDULED" && (
                          <button
                            className="rounded border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100 disabled:opacity-50"
                            disabled={busyPolicyId === pol.id}
                            onClick={() =>
                              handlePolicyAction(pol.id, "activate")
                            }
                            type="button"
                          >
                            Activate
                          </button>
                        )}
                        {pol.status === "ACTIVE" && (
                          <button
                            className="rounded border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                            disabled={busyPolicyId === pol.id}
                            onClick={() => handlePolicyAction(pol.id, "pause")}
                            type="button"
                          >
                            Pause
                          </button>
                        )}
                        {pol.status === "PAUSED" && (
                          <button
                            className="rounded border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100 disabled:opacity-50"
                            disabled={busyPolicyId === pol.id}
                            onClick={() => handlePolicyAction(pol.id, "resume")}
                            type="button"
                          >
                            Resume
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Parent Payment Plans */}
      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-950">
            Parent payment plans
          </h2>
          <select
            aria-label="Filter plans by status"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
            onChange={(e) => setPlanStatusFilter(e.target.value)}
            value={planStatusFilter}
          >
            <option value="">All statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="PENDING">Pending</option>
            <option value="PAUSED">Paused</option>
            <option value="DEFAULTED">Defaulted</option>
            <option value="COMPLETED">Completed</option>
          </select>
        </div>
        {plans.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No parent payment plans match this filter.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-3">Invoice</th>
                  <th className="px-4 py-3">Parent</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Paid / Total</th>
                  <th className="px-4 py-3">Next due</th>
                  <th className="px-4 py-3">Authorization</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {plans.map((plan) => (
                  <tr key={plan.id}>
                    <td className="px-4 py-3 font-medium">
                      {plan.invoice_number}
                    </td>
                    <td className="px-4 py-3">{plan.parent_name}</td>
                    <td className="px-4 py-3">{plan.student_name}</td>
                    <td className="px-4 py-3">
                      {formatMoney(plan.amount_paid, plan.currency)} /{" "}
                      {formatMoney(plan.total_amount, plan.currency)}
                    </td>
                    <td className="px-4 py-3">
                      {plan.next_collection_date ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {plan.authorization_status ?? "NONE"}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusBadgeClass(plan.status)}`}
                      >
                        {plan.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Collection Attempts Log */}
      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-950">
            Collection attempt log
          </h2>
          <select
            aria-label="Filter attempts by status"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
            onChange={(e) => setAttemptStatusFilter(e.target.value)}
            value={attemptStatusFilter}
          >
            <option value="">All statuses</option>
            <option value="SUCCESSFUL">Successful</option>
            <option value="FAILED">Failed</option>
            <option value="PENDING">Pending</option>
            <option value="PROCESSING">Processing</option>
          </select>
        </div>
        {attempts.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            No collection attempts match this filter.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3">Parent / Student</th>
                  <th className="px-4 py-3">Invoice</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {attempts.map((attempt) => (
                  <tr key={attempt.id}>
                    <td className="px-4 py-3 font-mono text-xs">
                      {attempt.attempt_reference}
                    </td>
                    <td className="px-4 py-3">
                      <span className="block font-medium">
                        {attempt.parent_name}
                      </span>
                      <span className="text-xs text-slate-500">
                        {attempt.student_name}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {attempt.invoice_number} (#{attempt.instalment_number})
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
                        "Completed"}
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
