import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

export default function FinanceRefundsPage() {
  return (
    <FinanceReportPage
      portalBase="/admin"
      reportType="refunds"
      title="Refund requests"
    />
  );
}
