import { RecordDetail } from "@/features/management/RecordDetail";

export default async function InvoiceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <RecordDetail
      endpoint={`/invoices/${id}/`}
      invoiceActions
      title="Invoice"
    />
  );
}
