import { FinanceReportPage } from "@/features/finance/FinanceReportPage";

export default function FinanceSettlementsPage() {
  return (
    <FinanceReportPage
      portalBase="/admin"
      reportType="school-settlement"
      title="School settlement ledger"
    />
  );
}
