import { FinanceReportPage } from "@/features/finance/FinanceReportPage";
import { ReconciliationConsole } from "@/features/finance/ReconciliationConsole";

export default function FinanceReconciliationPage() {
  return (
    <div className="space-y-6">
      <ReconciliationConsole />
      <FinanceReportPage
        portalBase="/admin"
        reportType="reconciliation"
        title="Reconciliation exceptions"
      />
    </div>
  );
}
