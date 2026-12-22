"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getWalletTransaction,
  type WalletTransaction,
} from "@/services/wallet";

export default function WalletTransactionDetailPage() {
  const params = useParams<{ id: string }>();
  const [transaction, setTransaction] = useState<WalletTransaction | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getWalletTransaction(params.id)
      .then((result) => {
        if (active) setTransaction(result);
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load this transaction.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, [params.id]);

  return (
    <section className="mx-auto max-w-2xl space-y-6">
      <header>
        <Link
          className="text-sm font-medium text-blue-800 hover:underline"
          href="/parent/wallet/transactions"
        >
          ← Back to transactions
        </Link>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950">
          Transaction details
        </h1>
      </header>
      {error && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      {!transaction && !error ? (
        <p className="text-sm text-slate-600" role="status">
          Loading transaction…
        </p>
      ) : transaction ? (
        <dl className="grid gap-4 rounded-xl border border-slate-200 bg-white p-6 sm:grid-cols-2">
          <div>
            <dt className="text-sm text-slate-500">Type</dt>
            <dd className="mt-1 font-medium text-slate-900">
              {transaction.transaction_type.replaceAll("_", " ")}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Amount</dt>
            <dd className="mt-1 font-medium text-slate-900">
              {transaction.currency}{" "}
              {BigInt(transaction.amount.split(".")[0] || "0").toLocaleString(
                "en-NG",
              )}
              .{(transaction.amount.split(".")[1] ?? "00").padEnd(2, "0").slice(0, 2)}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Reference</dt>
            <dd className="mt-1 break-all font-medium text-slate-900">
              {transaction.reference}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-slate-500">Posted</dt>
            <dd className="mt-1 font-medium text-slate-900">
              {transaction.posted_at
                ? new Date(transaction.posted_at).toLocaleString()
                : "Not posted"}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-sm text-slate-500">Description</dt>
            <dd className="mt-1 font-medium text-slate-900">
              {transaction.description}
            </dd>
          </div>
        </dl>
      ) : null}
    </section>
  );
}
