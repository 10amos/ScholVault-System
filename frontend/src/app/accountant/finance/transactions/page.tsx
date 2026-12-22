import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

export default function AccountantFinanceTransactionsPage() {
  return (
    <FinanceReportPage
      portalBase="/accountant"
      reportType="transactions"
      title="Financial transactions"
    />
  );
}
