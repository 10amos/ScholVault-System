import { apiRequest } from "@/services/api";

export type Wallet = {
  id: string;
  school: string;
  parent: string;
  currency: string;
  status: "ACTIVE" | "SUSPENDED" | "CLOSED";
  balance: string;
  available_balance: string;
};

export type WalletTransaction = {
  id: string;
  reference: string;
  transaction_type: string;
  amount: string;
  currency: string;
  description: string;
  status: string;
  created_at: string;
  posted_at: string | null;
};

export type Page<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type PaymentIntent = {
  id: string;
  provider: "PAYSTACK" | "FLUTTERWAVE";
  reference: string;
  amount: string;
  currency: string;
  status: "INITIALIZING" | "PENDING" | "SUCCESSFUL" | "FAILED" | "ABANDONED";
  checkout_url: string;
  failure_reason: string;
};

export function getWallets() {
  return apiRequest<Page<Wallet>>("/wallets/?limit=100");
}

export function getWalletTransactions(
  walletId: string,
  options: {
    offset?: number;
    search?: string;
    transactionType?: string;
    dateFrom?: string;
    dateTo?: string;
  } = {},
) {
  const query = new URLSearchParams({
    limit: "25",
    offset: String(options.offset ?? 0),
  });
  if (options.search?.trim()) query.set("search", options.search.trim());
  if (options.transactionType) {
    query.set("transaction_type", options.transactionType);
  }
  if (options.dateFrom) query.set("date_from", options.dateFrom);
  if (options.dateTo) query.set("date_to", options.dateTo);
  return apiRequest<Page<WalletTransaction>>(
    `/wallets/${walletId}/transactions/?${query.toString()}`,
  );
}

export function getWalletTransaction(transactionId: string) {
  return apiRequest<WalletTransaction>(
    `/wallets/transactions/${encodeURIComponent(transactionId)}/`,
  );
}

export function initializeDeposit(
  walletId: string,
  amount: string,
  idempotencyKey: string,
) {
  return apiRequest<PaymentIntent>("/payments/initialize/", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ wallet_id: walletId, amount }),
  });
}

export function verifyPayment(reference: string, transactionId?: string | null) {
  const query = new URLSearchParams();
  if (transactionId) query.set("transaction_id", transactionId);
  const suffix = query.size ? `?${query.toString()}` : "";
  return apiRequest<PaymentIntent>(
    `/payments/${encodeURIComponent(reference)}/status/${suffix}`,
  );
}
