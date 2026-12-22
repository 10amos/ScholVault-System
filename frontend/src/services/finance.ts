import { apiRequest } from "@/services/api";

export type FinanceFilters = {
  date_from?: string;
  date_to?: string;
  academic_session?: string;
  term?: string;
  school?: string;
  parent?: string;
  student?: string;
  fee_category?: string;
  transaction_type?: string;
  status?: string;
  provider?: string;
};

export type FinanceSummary = {
  school_id: string;
  total_wallet_deposits: string;
  parent_wallet_liabilities: string;
  total_invoice_payments: string;
  total_outstanding_invoices: string;
  total_refunds: string;
  pending_payments: number;
  failed_payments: number;
  unreconciled_transactions: number;
  payment_processing_charges: string;
  school_settlement_liabilities: string;
  net_collection_activity: string;
  currency: string;
};

export type FinanceReport = {
  report_type: string;
  count: number;
  results: Record<string, string | number | null>[];
};

function queryString(filters: FinanceFilters) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) query.set(key, value);
  }
  return query.toString();
}

export function getFinanceOverview(filters: FinanceFilters = {}) {
  const query = queryString(filters);
  return apiRequest<FinanceSummary>(
    `/finance/overview/${query ? `?${query}` : ""}`,
  );
}

export function getFinanceReport(
  reportType: string,
  filters: FinanceFilters = {},
) {
  const query = queryString(filters);
  return apiRequest<FinanceReport>(
    `/finance/reports/${encodeURIComponent(reportType)}/${query ? `?${query}` : ""}`,
  );
}

export function getFinanceExportUrl(
  reportType: string,
  filters: FinanceFilters = {},
) {
  const query = queryString(filters);
  return `/finance/reports/${encodeURIComponent(reportType)}/export/${query ? `?${query}` : ""}`;
}
