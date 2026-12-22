import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

export default function FinanceDepositsPage() {
  return (
    <FinanceReportPage
      portalBase="/admin"
      reportType="deposits"
      title="Wallet deposits"
    />
  );
}
