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

const PAGE_SIZE = 25;

export default function WalletTransactionsPage() {
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [transactions, setTransactions] = useState<WalletTransaction[]>([]);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const walletPage = await getWallets();
        const currentWallet = walletPage.results[0] ?? null;
        if (active) setWallet(currentWallet);
        if (!currentWallet) {
          if (active) setTransactions([]);
          return;
        }
        const page = await getWalletTransactions(currentWallet.id, {
          offset,
          search,
          transactionType: type,
          dateFrom: fromDate,
          dateTo: toDate,
        });
        if (active) {
          setTransactions(page.results);
          setTotal(page.count);
          setError(null);
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load wallet transactions.",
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
  }, [fromDate, offset, search, toDate, type]);

  return (
    <section className="space-y-6">
      <header>
        <Link
          className="text-sm font-medium text-blue-800 hover:underline"
          href="/parent/wallet"
        >
          ← Back to wallet
        </Link>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950">
          Wallet transactions
        </h1>
        <p className="mt-2 text-slate-600">
          Posted wallet activity for the active school.
        </p>
      </header>

      {error && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      <section className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="grid gap-1 text-sm text-slate-700">
          Search
          <input
            className="rounded-md border border-slate-300 px-3 py-2"
            onChange={(event) => {
              setLoading(true);
              setOffset(0);
              setSearch(event.target.value);
            }}
            placeholder="Reference or description"
            value={search}
          />
        </label>
        <label className="grid gap-1 text-sm text-slate-700">
          Type
          <select
            className="rounded-md border border-slate-300 px-3 py-2"
            onChange={(event) => {
              setLoading(true);
              setOffset(0);
              setType(event.target.value);
            }}
            value={type}
          >
            <option value="">All types</option>
            <option value="DEPOSIT">Deposit</option>
            <option value="FEE_PAYMENT">Fee payment</option>
            <option value="REFUND">Refund</option>
            <option value="REVERSAL">Reversal</option>
            <option value="ADJUSTMENT">Adjustment</option>
          </select>
        </label>
        <label className="grid gap-1 text-sm text-slate-700">
          From
          <input
            className="rounded-md border border-slate-300 px-3 py-2"
            onChange={(event) => {
              setLoading(true);
              setOffset(0);
              setFromDate(event.target.value);
            }}
            type="date"
            value={fromDate}
          />
        </label>
        <label className="grid gap-1 text-sm text-slate-700">
          To
          <input
            className="rounded-md border border-slate-300 px-3 py-2"
            onChange={(event) => {
              setLoading(true);
              setOffset(0);
              setToDate(event.target.value);
            }}
            type="date"
            value={toDate}
          />
        </label>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        {loading ? (
          <p className="p-6 text-sm text-slate-600" role="status">
            Loading transactions…
          </p>
        ) : !wallet || transactions.length === 0 ? (
          <p className="p-6 text-sm text-slate-600">No matching transactions.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {transactions.map((transaction) => (
              <li
                className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between"
                key={transaction.id}
              >
                <div>
                  <Link
                    className="font-medium text-blue-800 hover:underline"
                    href={`/parent/wallet/transactions/${transaction.id}`}
                  >
                    {transaction.description}
                  </Link>
                  <p className="text-sm text-slate-500">
                    {transaction.transaction_type.replaceAll("_", " ")} ·{" "}
                    {transaction.reference} ·{" "}
                    {new Date(transaction.created_at).toLocaleString()}
                  </p>
                </div>
                <p className="font-semibold text-slate-900">
                  {transaction.currency}{" "}
                  {(transaction.amount.split(".")[0] ?? "0")
                    .replace(/\B(?=(\d{3})+(?!\d))/g, ",")}
                  .{(transaction.amount.split(".")[1] ?? "00").padEnd(2, "0").slice(0, 2)}
                </p>
              </li>
            ))}
          </ul>
        )}
        {!loading && total > PAGE_SIZE && (
          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3">
            <p className="text-sm text-slate-600">
              Page {Math.floor(offset / PAGE_SIZE) + 1} of{" "}
              {Math.ceil(total / PAGE_SIZE)}
            </p>
            <div className="flex gap-2">
              <button
                className="rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50"
                disabled={offset === 0}
                onClick={() => {
                  setLoading(true);
                  setOffset(Math.max(0, offset - PAGE_SIZE));
                }}
                type="button"
              >
                Previous
              </button>
              <button
                className="rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => {
                  setLoading(true);
                  setOffset(offset + PAGE_SIZE);
                }}
                type="button"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </section>
    </section>
  );
}
