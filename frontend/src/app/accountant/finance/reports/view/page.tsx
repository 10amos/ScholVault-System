import { notFound } from "next/navigation";

import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

const availableReports = new Set([
  "daily",
  "monthly",
  "deposits",
  "wallet-liabilities",
  "invoice-payments",
  "refunds",
  "outstanding-invoices",
  "reconciliation",
  "provider-fees",
  "school-settlement",
]);

export default async function AccountantFinanceReportDetailPage({
  searchParams,
}: {
  searchParams: Promise<{ type?: string }>;
}) {
  const { type } = await searchParams;
  if (!type || !availableReports.has(type)) notFound();
  return (
    <FinanceReportPage
      portalBase="/accountant"
      reportType={type}
      title={`${type.replaceAll("-", " ")} report`}
    />
  );
}
