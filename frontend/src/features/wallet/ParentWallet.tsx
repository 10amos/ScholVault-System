"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getWalletTransactions,
  getWallets,
  type Wallet,
  type WalletTransaction,
} from "@/services/wallet";

function formatAmount(amount: string, currency: string) {
  const [whole, fraction = "00"] = amount.split(".");
  return `${currency} ${BigInt(whole || "0").toLocaleString("en-NG")}.${fraction.padEnd(2, "0").slice(0, 2)}`;
}

export function ParentWallet() {
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [transactions, setTransactions] = useState<WalletTransaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const walletPage = await getWallets();
        const currentWallet = walletPage.results[0] ?? null;
        const recent = currentWallet
          ? await getWalletTransactions(currentWallet.id)
          : null;
        if (active) {
          setWallet(currentWallet);
          setTransactions(recent?.results ?? []);
          setError(null);
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load wallet information.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="space-y-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          ScholVault
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Wallet
        </h1>
        <p className="mt-2 text-slate-600">
          Review your available funds and verified wallet activity.
        </p>
      </header>

      {error && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p className="text-sm text-slate-600" role="status">
          Loading wallet…
        </p>
      ) : wallet ? (
        <>
          <section className="rounded-xl bg-blue-950 p-6 text-white">
            <p className="text-sm text-blue-100">Available balance</p>
            <p className="mt-2 text-3xl font-semibold">
              {formatAmount(wallet.available_balance, wallet.currency)}
            </p>
            <p className="mt-2 text-sm text-blue-100">
              Wallet status: {wallet.status.toLowerCase()}
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link
                className="rounded-md bg-white px-4 py-2 text-sm font-semibold text-blue-950 hover:bg-blue-50"
                href={`/parent/wallet/deposit?wallet=${wallet.id}`}
              >
                Add funds
              </Link>
              <Link
                className="rounded-md border border-blue-200 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-900"
                href="/parent/wallet/transactions"
              >
                View transactions
              </Link>
            </div>
          </section>

          <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <div className="flex items-center justify-between border-b border-slate-200 p-4">
              <h2 className="font-semibold text-slate-900">Recent transactions</h2>
              <Link
                className="text-sm font-medium text-blue-800 hover:underline"
                href="/parent/wallet/transactions"
              >
                View all
              </Link>
            </div>
            {transactions.length === 0 ? (
              <p className="p-5 text-sm text-slate-600">
                Verified wallet transactions will appear here.
              </p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {transactions.map((transaction) => (
                  <li
                    className="flex flex-col gap-1 p-4 sm:flex-row sm:items-center sm:justify-between"
                    key={transaction.id}
                  >
                    <div>
                      <Link
                        className="font-medium text-slate-900 hover:text-blue-800"
                        href={`/parent/wallet/transactions/${transaction.id}`}
                      >
                        {transaction.description}
                      </Link>
                      <p className="text-sm text-slate-500">
                        {new Date(transaction.created_at).toLocaleString()} ·{" "}
                        {transaction.reference}
                      </p>
                    </div>
                    <p className="font-semibold text-slate-900">
                      {formatAmount(transaction.amount, transaction.currency)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : (
        <p className="rounded-xl border border-slate-200 bg-white p-5 text-slate-600">
          A wallet is not available for this school yet. Contact your school
          administrator if you believe this is an error.
        </p>
      )}
    </section>
  );
}
