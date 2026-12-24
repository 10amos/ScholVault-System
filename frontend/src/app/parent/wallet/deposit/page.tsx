"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getWallets,
  initializeDeposit,
  verifyPayment,
  type PaymentIntent,
  type Wallet,
} from "@/services/wallet";

export default function WalletDepositPage() {
  const [wallets, setWallets] = useState<Wallet[]>([]);
  const [walletId, setWalletId] = useState("");
  const [amount, setAmount] = useState("");
  const [payment, setPayment] = useState<PaymentIntent | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const query = new URLSearchParams(window.location.search);
        const reference = query.get("reference");
        if (reference) {
          const verified = await verifyPayment(
            reference,
            query.get("transaction_id"),
          );
          if (active) {
            setPayment(verified);
            setLoading(false);
          }
          return;
        }
        const walletPage = await getWallets();
        if (active) {
          const availableWallets = walletPage.results;
          setWallets(availableWallets);
          const requestedWallet = query.get("wallet");
          setWalletId(
            availableWallets.find((wallet) => wallet.id === requestedWallet)?.id ??
              availableWallets[0]?.id ??
              "",
          );
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load your wallet or verify this payment.",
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

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const key = idempotencyKey || window.crypto.randomUUID();
      setIdempotencyKey(key);
      const intent = await initializeDeposit(walletId, amount, key);
      if (intent.checkout_url) {
        window.location.assign(intent.checkout_url);
        return;
      }
      setPayment(intent);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to initialize the deposit. Please retry.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="mx-auto max-w-2xl space-y-6">
      <header>
        <Link
          className="text-sm font-medium text-blue-800 hover:underline"
          href="/parent/wallet"
        >
          ← Back to wallet
        </Link>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950">
          Add funds
        </h1>
        <p className="mt-2 text-slate-600">
          Deposits are credited only after ScholVault verifies the payment with
          the provider.
        </p>
      </header>

      {error && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p className="text-sm text-slate-600" role="status">
          Loading…
        </p>
      ) : payment ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="text-lg font-semibold text-slate-900">
            Payment {payment.status.toLowerCase()}
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Reference: {payment.reference}
          </p>
          <p className="mt-1 text-sm text-slate-600">
            The status shown here comes from server-side provider verification.
          </p>
          <Link
            className="mt-5 inline-block rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-900"
            href="/parent/wallet"
          >
            Return to wallet
          </Link>
        </div>
      ) : wallets.length === 0 ? (
        <p className="rounded-xl border border-slate-200 bg-white p-5 text-slate-600">
          No wallet is available in the active school.
        </p>
      ) : (
        <form
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-6"
          onSubmit={submit}
        >
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Wallet
            <select
              className="rounded-md border border-slate-300 px-3 py-2"
              onChange={(event) => {
                setWalletId(event.target.value);
                setIdempotencyKey("");
              }}
              required
              value={walletId}
            >
              {wallets.map((wallet) => (
                <option key={wallet.id} value={wallet.id}>
                  {wallet.currency} wallet · {wallet.status.toLowerCase()}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm font-medium text-slate-700">
            Amount (NGN)
            <input
              className="rounded-md border border-slate-300 px-3 py-2"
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
          <p className="text-sm text-slate-500">
            Checkout is hosted by the selected payment provider. Do not share
            your card PIN or one-time passcode with ScholVault.
          </p>
          <button
            className="rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60"
            disabled={saving}
            type="submit"
          >
            {saving ? "Connecting to checkout…" : "Continue to secure checkout"}
          </button>
        </form>
      )}
    </section>
  );
}
