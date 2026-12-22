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

export default async function FinanceReportDetailPage({
  searchParams,
}: {
  searchParams: Promise<{ type?: string }>;
}) {
  const { type } = await searchParams;
  if (!type || !availableReports.has(type)) notFound();
  return (
    <FinanceReportPage
      portalBase="/admin"
      reportType={type}
      title={`${type.replaceAll("-", " ")} report`}
    />
  );
}
