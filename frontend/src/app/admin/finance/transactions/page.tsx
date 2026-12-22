import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

export default function FinanceTransactionsPage() {
  return (
    <FinanceReportPage
      portalBase="/admin"
      reportType="transactions"
      title="Financial transactions"
    />
  );
}
