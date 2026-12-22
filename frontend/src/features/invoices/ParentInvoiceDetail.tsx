"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiRequest, apiUrl } from "@/services/api";
import { getWallets, type Wallet } from "@/services/wallet";

type Invoice = {
  id: string;
  invoice_number: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  status: string;
  due_date: string;
};

type InvoiceBalance = {
  invoice_number: string;
  currency: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  status: string;
};

type InvoicePayment = {
  id: string;
  reference: string;
  amount: string;
  payment_method: string;
  paid_at: string;
};

type WalletInvoicePayment = {
  allocation_id: string;
  reference: string;
  amount: string;
};

function formatAmount(amount: string, currency = "NGN") {
  return `${currency} ${Number(amount).toLocaleString("en-NG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function ParentInvoiceDetail({ invoiceId }: { invoiceId: string }) {
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [balance, setBalance] = useState<InvoiceBalance | null>(null);
  const [payments, setPayments] = useState<InvoicePayment[]>([]);
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [amount, setAmount] = useState("");
  const [receiptId, setReceiptId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState("");

  const load = useCallback(async () => {
    const [invoiceData, balanceData, paymentsData, walletPage] =
      await Promise.all([
        apiRequest<Invoice>(`/invoices/${invoiceId}/`),
        apiRequest<InvoiceBalance>(`/invoices/${invoiceId}/balance/`),
        apiRequest<InvoicePayment[]>(`/invoices/${invoiceId}/payments/`),
        getWallets(),
      ]);
    setInvoice(invoiceData);
    setBalance(balanceData);
    setPayments(paymentsData);
    setWallet(walletPage.results[0] ?? null);
    return balanceData;
  }, [invoiceId]);

  useEffect(() => {
    let active = true;
    async function fetchInvoice() {
      try {
        const balanceData = await load();
        if (active) setAmount(balanceData.balance_due);
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load invoice and wallet details.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void fetchInvoice();
    return () => {
      active = false;
    };
  }, [load]);

  async function submitPayment(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!balance || !wallet) return;

    const paymentAmount = Number(amount);
    if (
      !Number.isFinite(paymentAmount) ||
      paymentAmount <= 0 ||
      paymentAmount > Number(balance.balance_due) ||
      paymentAmount > Number(wallet.available_balance)
    ) {
      setError(
        "Enter an amount within the invoice balance and wallet balance.",
      );
      return;
    }
    if (
      !window.confirm(
        `Pay ${formatAmount(amount)} toward invoice ${balance.invoice_number}?`,
      )
    ) {
      return;
    }

    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const key = idempotencyKey || window.crypto.randomUUID();
      setIdempotencyKey(key);
      const result = await apiRequest<WalletInvoicePayment>(
        `/invoices/${invoiceId}/pay/`,
        {
          method: "POST",
          headers: { "Idempotency-Key": key },
          body: JSON.stringify({ amount }),
        },
      );
      setReceiptId(result.allocation_id);
      setMessage(`Payment of ${formatAmount(result.amount)} was successful.`);
      setIdempotencyKey("");
      const updatedBalance = await load();
      setAmount(updatedBalance.balance_due);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to complete the wallet payment. You can safely retry.",
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <p className="text-sm text-slate-600" role="status">
        Loading invoice…
      </p>
    );
  }
  if (error && !invoice) {
    return (
      <p className="rounded-md bg-red-50 p-4 text-red-800" role="alert">
        {error}
      </p>
    );
  }
  if (!invoice || !balance) return null;

  const canPay =
    ["ISSUED", "PARTIALLY_PAID", "OVERDUE"].includes(balance.status) &&
    Number(balance.balance_due) > 0;
  const amounts: { label: string; value: string }[] = [
    { label: "Invoice total", value: balance.total_amount },
    { label: "Paid", value: balance.amount_paid },
    { label: "Outstanding", value: balance.balance_due },
  ];

  return (
    <section className="mx-auto max-w-3xl space-y-6">
      <header>
        <Link
          className="text-sm font-medium text-blue-800 hover:underline"
          href="/parent/invoices"
        >
          ← Back to invoices
        </Link>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950">
          Invoice {invoice.invoice_number}
        </h1>
        <p className="mt-2 text-slate-600">
          Due {invoice.due_date} ·{" "}
          {balance.status.replaceAll("_", " ").toLowerCase()}
        </p>
        <a
          className="mt-3 inline-block text-sm font-semibold text-blue-800 hover:underline"
          href={apiUrl(`/invoices/${invoiceId}/pdf/`)}
        >
          Download invoice PDF
        </a>
      </header>

      {error && (
        <p
          className="rounded-md bg-red-50 p-3 text-sm text-red-800"
          role="alert"
        >
          {error}
        </p>
      )}
      {message && (
        <div
          className="rounded-md bg-emerald-50 p-3 text-sm text-emerald-900"
          role="status"
        >
          <p>{message}</p>
          {receiptId && (
            <a
              className="mt-2 inline-block font-semibold underline"
              href={apiUrl(
                `/invoices/${invoiceId}/payments/${receiptId}/receipt/`,
              )}
            >
              Download payment receipt
            </a>
          )}
        </div>
      )}

      <dl className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-3">
        {amounts.map(({ label, value }) => (
          <div key={label}>
            <dt className="text-sm text-slate-500">{label}</dt>
            <dd className="mt-1 text-lg font-semibold text-slate-950">
              {formatAmount(value, balance.currency)}
            </dd>
          </div>
        ))}
      </dl>

      {canPay && (
        <form
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
          onSubmit={submitPayment}
        >
          <div>
            <h2 className="font-semibold text-slate-900">Pay from wallet</h2>
            <p className="mt-1 text-sm text-slate-600">
              Available wallet balance:{" "}
              {wallet
                ? formatAmount(wallet.available_balance, wallet.currency)
                : "unavailable"}
            </p>
          </div>
          {!wallet ? (
            <p className="text-sm text-amber-800" role="status">
              No wallet is available for this school.
            </p>
          ) : wallet.status !== "ACTIVE" ? (
            <p className="text-sm text-amber-800" role="status">
              Your wallet is {wallet.status.toLowerCase()} and cannot be used
              for payments.
            </p>
          ) : (
            <>
              <label className="grid gap-1 text-sm font-medium text-slate-700">
                Payment amount (NGN)
                <input
                  className="rounded-md border border-slate-300 px-3 py-2"
                  max={Math.min(
                    Number(balance.balance_due),
                    Number(wallet.available_balance),
                  ).toFixed(2)}
                  min="0.01"
                  onChange={(event) => {
                    setAmount(event.target.value);
                    setIdempotencyKey("");
                  }}
                  required
                  step="0.01"
                  type="number"
                  value={amount}
                />
              </label>
              <button
                className="rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60"
                disabled={
                  saving ||
                  Number(wallet.available_balance) <= 0 ||
                  Number(balance.balance_due) <= 0
                }
                type="submit"
              >
                {saving ? "Processing payment…" : "Pay invoice"}
              </button>
            </>
          )}
        </form>
      )}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 p-4 font-semibold text-slate-900">
          Payment history
        </h2>
        {payments.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">
            Payments for this invoice will appear here.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {payments.map((payment) => (
              <li
                className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between"
                key={payment.id}
              >
                <div>
                  <p className="font-medium text-slate-900">
                    {formatAmount(payment.amount, balance.currency)}
                  </p>
                  <p className="text-sm text-slate-500">
                    {payment.payment_method} ·{" "}
                    {new Date(payment.paid_at).toLocaleString()} ·{" "}
                    {payment.reference}
                  </p>
                </div>
                <a
                  className="text-sm font-semibold text-blue-800 hover:underline"
                  href={apiUrl(
                    `/invoices/${invoiceId}/payments/${payment.id}/receipt/`,
                  )}
                >
                  Receipt
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
