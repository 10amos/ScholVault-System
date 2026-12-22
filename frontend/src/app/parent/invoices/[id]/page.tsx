import { ParentInvoiceDetail } from "@/features/invoices/ParentInvoiceDetail";

export default async function ParentInvoicePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ParentInvoiceDetail invoiceId={id} />;
}
